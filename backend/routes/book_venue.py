from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from sqlalchemy import and_
from sqlalchemy.exc import IntegrityError
from datetime import datetime, timedelta, timezone
from backend.utility.database import get_db
from backend.schemas.bookin_input import BookingInput
from backend.models.book_venue import book_venue as BookingModel
from backend.models.venues_data import venues as VenuesModel
from backend.models.user_data import User
from backend.auth.auth import get_authenticated_user
from backend.redis.redis_client import cache
from backend.security.input_sanitizer import sanitizer
from backend.security.rate_limiter import rate_limit, get_client_ip
from backend.notifications import notify_user
import logging

logger = logging.getLogger(__name__)

router = APIRouter()



@router.post("/book_venue")
@rate_limit(get_client_ip, max_requests=20, window_seconds=60)
def book_venue(
    booking_data: BookingInput,
    request: Request,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_authenticated_user)
):

    # Sanitize inputs
    try:
        name_event = sanitizer.sanitize_event_name(booking_data.name_event)
        description = sanitizer.sanitize_description(booking_data.description)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Step 1: Check if user is authorized and valid
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Step 2: Check if user's account is at least 5 days old
    # TEMPORARILY DISABLED FOR TESTING
    # Handle timezone - user.created_at may be offset-naive or offset-aware
    # if user.created_at.tzinfo is None:
    #     # Naive datetime - treat as UTC
    #     account_age = datetime.now(timezone.utc) - user.created_at.replace(tzinfo=timezone.utc)
    # else:
    #     # Aware datetime - calculate difference directly
    #     account_age = datetime.now(timezone.utc) - user.created_at
    # 
    # if account_age < timedelta(days=5):
    #     days_remaining = (timedelta(days=5) - account_age).days
    #     raise HTTPException(
    #         status_code=403,
    #         detail=f"Your account must be at least 5 days old to book venues. {days_remaining} day(s) remaining."
    #     )

    # Step 3: Check if venue exists and is active
    venue = db.query(VenuesModel).filter(VenuesModel.venue_id == booking_data.venue_id).first()
    if not venue:
        raise HTTPException(status_code=404, detail="Venue not found")

    if venue.status != "active":
        raise HTTPException(status_code=400, detail="Venue is not available for booking")

    # Step 3.5: Check if user is trying to book their own venue
    if venue.user_id == user_id:
        raise HTTPException(
            status_code=403,
            detail="You cannot book a venue that you own"
        )

    # Step 4: Calculate event end time for Redis lock TTL
    # Event end time = booking date + entry time + duration
    booking_date = datetime.fromisoformat(booking_data.date)
    entry_datetime = datetime.fromisoformat(booking_data.entry_time)
    
    # Handle timezone - booking_date may be naive or aware
    if booking_date.tzinfo is None:
        booking_date = booking_date.replace(tzinfo=timezone.utc)
    if entry_datetime.tzinfo is None:
        entry_datetime = entry_datetime.replace(tzinfo=timezone.utc)
    
    # Combine date and entry time, then add duration
    event_start = booking_date.replace(
        hour=entry_datetime.hour,
        minute=entry_datetime.minute,
        second=entry_datetime.second
    )
    event_end_time = event_start + timedelta(hours=booking_data.how_long)

    # Step 5: Atomically check and mark venue as booked (Redis-based real-time availability)
    # This prevents race conditions - venue is checked and booked in a single atomic operation
    # Now uses event_end_time for correct TTL calculation
    booking_success = cache.try_book_venue_atomic(booking_data.venue_id, event_end_time)
    if not booking_success:
        # Stale-lock recovery: if the venue has no confirmed bookings at all,
        # the Redis booking lock is orphaned (e.g. left by a cancelled booking
        # or a crash). Clear it and retry once.
        has_confirmed = db.query(BookingModel).filter(
            and_(
                BookingModel.venue_id == booking_data.venue_id,
                BookingModel.status == "confirmed"
            )
        ).first()
        if has_confirmed is None:
            logger.warning(f"Clearing stale venue lock for venue {booking_data.venue_id}")
            cache.clear_venue_booking(booking_data.venue_id)
            booking_success = cache.try_book_venue_atomic(booking_data.venue_id, event_end_time)
    if not booking_success:
        raise HTTPException(
            status_code=409,
            detail="Venue is currently booked and unavailable. Please try again later or choose a different date."
        )

    # Step 6: Check for existing confirmed bookings (with 6-day gap rule and time overlap check)
    # booking_date and entry_datetime already calculated above

    # Check for existing confirmed bookings (6-day gap rule)
    existing_bookings = db.query(BookingModel).filter(
        and_(
            BookingModel.venue_id == booking_data.venue_id,
            BookingModel.status == "confirmed"
        )
    ).all()


    for existing in existing_bookings:
        # Calculate the gap between the existing booking date and new booking date
        existing_date = existing.date.date()
        date_gap = abs((booking_date.date() - existing_date).days)

        # Rule: New booking must be at least 6 days away from existing booking
        if date_gap < 6:
            raise HTTPException(
                status_code=409,
                detail=f"Venue is already booked on {existing_date}. New booking must be at least 6 days away from existing bookings. Current gap: {date_gap} day(s)."
            )

        # Time overlap check: prevent overlapping bookings on the same date
        if booking_date.date() == existing_date:
            existing_start = existing.entry_time
            existing_end = existing.entry_time + timedelta(hours=existing.how_long)
            new_start = entry_datetime
            new_end = entry_datetime + timedelta(hours=booking_data.how_long)

            # Check for time overlap
            if (new_start < existing_end) and (new_end > existing_start):
                raise HTTPException(
                    status_code=409,
                    detail=f"Venue is already booked during this time period on {booking_date}. "
                          f"Existing booking: {existing_start.strftime('%H:%M')} - {existing_end.strftime('%H:%M')}, "
                          f"Requested: {new_start.strftime('%H:%M')} - {new_end.strftime('%H:%M')}"
                )

    # Step 6: Validate attendee limit against venue capacity
    if booking_data.how_many_people is not None:
        if booking_data.how_many_people > venue.max_capacity:
            raise HTTPException(
                status_code=400,
                detail=f"Attendee limit ({booking_data.how_many_people}) exceeds venue capacity ({venue.max_capacity})"
            )

    # Step 7: Calculate total price with validation
    # If venue has seat breakdown (>= 55 capacity) and user provides section prices, use section pricing
    # Otherwise, use standard hourly rate pricing
    if venue.max_capacity >= 55 and venue.front_seats and venue.middle_seats and venue.back_seats:
        # Venue has seat breakdown - check if user provided section prices
        if booking_data.front_seat_price and booking_data.middle_seat_price and booking_data.back_seat_price:
            # Validate section prices are reasonable
            # Section prices should be within 0.5x to 10x of base price per seat
            avg_seats = venue.max_capacity / 3
            base_price_per_seat = venue.price_per_hour / avg_seats if avg_seats > 0 else venue.price_per_hour

            min_reasonable_price = max(1, int(base_price_per_seat * 0.5))
            max_reasonable_price = int(base_price_per_seat * 10)

            for section_name, price in [
                ("front", booking_data.front_seat_price),
                ("middle", booking_data.middle_seat_price),
                ("back", booking_data.back_seat_price)
            ]:
                if price < min_reasonable_price or price > max_reasonable_price:
                    raise HTTPException(
                        status_code=400,
                        detail=f"{section_name.capitalize()} seat price (${price}) is outside reasonable range (${min_reasonable_price}-${max_reasonable_price})"
                    )

            # Calculate total using section pricing: (front_price * front_seats + middle_price * middle_seats + back_price * back_seats) * duration
            section_total = (
                (booking_data.front_seat_price * venue.front_seats) +
                (booking_data.middle_seat_price * venue.middle_seats) +
                (booking_data.back_seat_price * venue.back_seats)
            )
            total_price = section_total * booking_data.how_long

            # Validate total price is reasonable (not astronomical)
            max_reasonable_total = venue.price_per_hour * booking_data.how_long * 10
            if total_price > max_reasonable_total:
                raise HTTPException(
                    status_code=400,
                    detail=f"Total price (${total_price}) exceeds maximum reasonable limit (${max_reasonable_total})"
                )

            logger.info(f"Section pricing: Front ${booking_data.front_seat_price}x{venue.front_seats} + Middle ${booking_data.middle_seat_price}x{venue.middle_seats} + Back ${booking_data.back_seat_price}x{venue.back_seats} = ${section_total}/hour x {booking_data.how_long}h = ${total_price}")
        else:
            # Fallback to hourly rate if section prices not provided
            total_price = venue.price_per_hour * booking_data.how_long
            logger.info(f"Standard pricing (no section prices provided): Venue price ${venue.price_per_hour}/h x {booking_data.how_long}h = ${total_price}")
    else:
        # Venue doesn't have seat breakdown - use standard hourly rate
        total_price = venue.price_per_hour * booking_data.how_long

        # If user mistakenly provided section prices for a venue without seat breakdown, reject
        if any([booking_data.front_seat_price, booking_data.middle_seat_price, booking_data.back_seat_price]):
            raise HTTPException(
                status_code=400,
                detail="Section pricing is only available for venues with 55+ capacity and seat breakdown"
            )

        logger.info(f"Standard pricing (no seat breakdown): Venue price ${venue.price_per_hour}/h x {booking_data.how_long}h = ${total_price}")

    # Final validation: total price must be positive and reasonable
    if total_price <= 0:
        raise HTTPException(status_code=400, detail="Total price must be greater than 0")

    if total_price > 1000000:  # $1 million sanity check
        raise HTTPException(
            status_code=400,
            detail=f"Total price (${total_price}) exceeds maximum allowed limit"
        )

    # Step 8: Create the booking (atomic transaction)
    # A cancelled booking still occupies the unique (venue_id, user_id, date)
    # slot, so reactivate it in place instead of inserting a new row.
    try:
        existing_slot = db.query(BookingModel).filter(
            and_(
                BookingModel.venue_id == booking_data.venue_id,
                BookingModel.user_id == user_id,
                BookingModel.date == entry_datetime
            )
        ).first()

        if existing_slot is not None:
            if existing_slot.status != "cancelled":
                raise HTTPException(
                    status_code=409,
                    detail="You already have a booking for this venue on this date"
                )
            existing_slot.name_event = name_event
            existing_slot.description = description
            existing_slot.how_long = booking_data.how_long
            existing_slot.how_many_people = booking_data.how_many_people
            existing_slot.total_price = total_price
            existing_slot.entry_time = entry_datetime
            existing_slot.status = "confirmed"
            existing_slot.front_seat_price = booking_data.front_seat_price
            existing_slot.middle_seat_price = booking_data.middle_seat_price
            existing_slot.back_seat_price = booking_data.back_seat_price
            new_booking = existing_slot
        else:
            new_booking = BookingModel(
                venue_id=booking_data.venue_id,
                user_id=user_id,
                how_long=booking_data.how_long,
                how_many_people=booking_data.how_many_people,
                total_price=total_price,
                date=entry_datetime,
                name_event=name_event,
                description=description,
                entry_time=entry_datetime,
                status="confirmed",
                front_seat_price=booking_data.front_seat_price,
                middle_seat_price=booking_data.middle_seat_price,
                back_seat_price=booking_data.back_seat_price
            )
            db.add(new_booking)

        # Atomic commit - booking is saved
        db.commit()
        db.refresh(new_booking)
        logger.info(f"Booking created successfully: Booking ID {new_booking.book_id} for Venue {venue.name} by User {user.username}")

        # Invalidate booking cache
        cache.delete_booking_cache(new_booking.book_id)

        event_link = f"event-detail.html?booking_id={new_booking.book_id}"
        notify_user(
            user_id, "booking_confirmed", "Booking confirmed",
            f"{name_event} at {venue.name} on {booking_data.date}",
            link=event_link, data={"booking_id": new_booking.book_id}
        )
        if venue.user_id and venue.user_id != user_id:
            notify_user(
                venue.user_id, "venue_booking", f"New booking at {venue.name}",
                f"{user.username} booked \"{name_event}\" for {booking_data.date}",
                link=event_link, data={"booking_id": new_booking.book_id}
            )

        return {
            "message": "Venue booked successfully",
            "booking_id": new_booking.book_id,
            "venue_name": venue.name,
            "event_name": booking_data.name_event,
            "total_price": total_price,
            "booking_date": booking_data.date,
            "entry_time": booking_data.entry_time,
            "duration_hours": booking_data.how_long,
            "venue_price_per_hour": venue.price_per_hour
        }

    except IntegrityError:
        db.rollback()
        # Clear Redis key since database transaction failed
        cache.clear_venue_booking(booking_data.venue_id)
        raise HTTPException(
            status_code=409,
            detail="You already have a booking for this venue on this date"
        )
    except Exception as e:
        # Atomic rollback - booking is rolled back
        db.rollback()
        # Clear Redis key since database transaction failed
        cache.clear_venue_booking(booking_data.venue_id)
        logger.error(f"Failed to create booking: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to book venue: {str(e)}")
