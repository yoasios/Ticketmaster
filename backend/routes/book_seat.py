from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from sqlalchemy import and_
from sqlalchemy.exc import IntegrityError
from datetime import datetime, timedelta, timezone
from backend.utility.database import get_db
from backend.schemas.seat_booking_input import SeatBookingInput
from backend.models.participate_in_event import SeatBooking
from backend.models.book_venue import book_venue as BookingModel
from backend.models.venues_data import venue_has_seat_sections, venues as VenuesModel
from backend.models.user_data import User
from backend.auth.auth import get_authenticated_user
from backend.redis.redis_client import cache
from backend.security.rate_limiter import rate_limit, get_client_ip
from backend.notifications import notify_user
import logging

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/book_seat")
@rate_limit(get_client_ip, max_requests=50, window_seconds=60)
def book_seat(
    seat_data: SeatBookingInput,
    request: Request,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_authenticated_user)
):
    """
    Book a specific seat for an event
    - Validates user account age (must be 5+ days old)
    - Validates booking exists and is confirmed
    - Validates event is not in the past
    - Validates venue has seat breakdown (55+ capacity)
    - Validates seat is within section capacity
    - Validates seat is not already booked (Redis + DB)
    - Validates attendee limit not exceeded
    - Locks seat in Redis with expiration at event end
    - Follows existing business rules
    """
    # Step 1: Verify user exists
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if user.created_at.tzinfo is None:
        # Naive datetime - treat as UTC
        account_age = datetime.now(timezone.utc) - user.created_at.replace(tzinfo=timezone.utc)
    else:
        # Aware datetime - calculate difference directly
        account_age = datetime.now(timezone.utc) - user.created_at

    if account_age < timedelta(days=5):
        days_remaining = (timedelta(days=5) - account_age).days
        raise HTTPException(
            status_code=403,
            detail=f"Your account must be at least 5 days old to book seats. {days_remaining} day(s) remaining."
        )

    # Step 3: Verify booking exists and is confirmed
    booking = db.query(BookingModel).filter(BookingModel.book_id == seat_data.book_id).first()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    if booking.status != "confirmed":
        raise HTTPException(
            status_code=400,
            detail=f"Cannot book seat for a booking with status '{booking.status}'. Only confirmed bookings allow seat bookings."
        )

    # Step 4: Validate event is not in the past
    # Handle timezone - booking.date may be naive or aware
    if booking.date.tzinfo is None:
        # Naive datetime - treat as UTC
        event_end_time = booking.date.replace(tzinfo=timezone.utc) + timedelta(hours=booking.how_long)
    else:
        # Aware datetime - use directly
        event_end_time = booking.date + timedelta(hours=booking.how_long)
    
    current_time = datetime.now(timezone.utc)

    if event_end_time < current_time:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot book seat for a past event. Event ended on {event_end_time.isoformat()}"
        )

    # Step 5: Verify venue exists and has seat breakdown
    venue = db.query(VenuesModel).filter(VenuesModel.venue_id == booking.venue_id).first()
    if not venue:
        raise HTTPException(status_code=404, detail="Venue not found")

    # Step 6/7: Resolve seat section capacity.
    # - Sectioned venues (55+): seats live in front/middle/back sections.
    # - Normal venues (<55): a single 'general' section of max_capacity seats,
    #   available only when the booking has a flat seat_price.
    has_sections = venue_has_seat_sections(venue)
    section_seat_count = None

    if has_sections:
        if seat_data.seat_section == "front":
            section_seat_count = venue.front_seats
        elif seat_data.seat_section == "middle":
            section_seat_count = venue.middle_seats
        elif seat_data.seat_section == "back":
            section_seat_count = venue.back_seats
        # "general" is not valid for sectioned venues -> count stays None
    else:
        if seat_data.seat_section != "general":
            raise HTTPException(
                status_code=400,
                detail="This venue has no seat sections; book seats in the 'general' section"
            )
        if booking.seat_price is None:
            raise HTTPException(
                status_code=400,
                detail="This event does not offer seat booking (no seat price was set when the venue was booked)"
            )
        section_seat_count = venue.max_capacity

    if section_seat_count is None:
        raise HTTPException(
            status_code=400,
            detail=f"Venue does not have {seat_data.seat_section} seat section configured"
        )

    # Step 8: Validate seat number is within section capacity
    if seat_data.seat_number > section_seat_count:
        raise HTTPException(
            status_code=400,
            detail=f"Seat number {seat_data.seat_number} exceeds {seat_data.seat_section} section capacity ({section_seat_count} seats)"
        )

    # Step 9: Check seat slot - a cancelled row still occupies the unique
    # (book_id, seat_number, seat_section) slot, so it must be reactivated
    # rather than inserted again.
    existing_row = db.query(SeatBooking).filter(
        and_(
            SeatBooking.book_id == seat_data.book_id,
            SeatBooking.seat_number == seat_data.seat_number,
            SeatBooking.seat_section == seat_data.seat_section
        )
    ).with_for_update().first()

    if existing_row and existing_row.status == "booked":
        raise HTTPException(
            status_code=409,
            detail=f"Seat {seat_data.seat_number} in {seat_data.seat_section} section is already booked for this event"
        )

    # Step 10: Check attendee limit (if set)
    if booking.how_many_people is not None:
        current_booked_seats = db.query(SeatBooking).filter(
            and_(
                SeatBooking.book_id == seat_data.book_id,
                SeatBooking.status == "booked"
            )
        ).count()

        if current_booked_seats >= booking.how_many_people:
            raise HTTPException(
                status_code=400,
                detail=f"This event has reached its attendee limit ({booking.how_many_people} people)"
            )

    # Step 11: Atomically lock seat in Redis to prevent race conditions
    seat_locked = cache.lock_seat(
        book_id=seat_data.book_id,
        seat_number=seat_data.seat_number,
        seat_section=seat_data.seat_section,
        user_id=user_id,
        expires_at=event_end_time
    )

    if not seat_locked:
        # Stale-lock recovery: the DB shows this seat is free, so a lock older
        # than any booking transaction is orphaned (e.g. left behind by a
        # cancelled booking or a crash). Clear it and retry once. The DB
        # unique constraint still guards against true concurrent bookings.
        if cache.is_seat_lock_stale(seat_data.book_id, seat_data.seat_number, seat_data.seat_section):
            logger.warning(
                f"Clearing stale seat lock: {seat_data.seat_section} {seat_data.seat_number} "
                f"in booking {seat_data.book_id}"
            )
            cache.force_unlock_seat(seat_data.book_id, seat_data.seat_number, seat_data.seat_section)
            seat_locked = cache.lock_seat(
                book_id=seat_data.book_id,
                seat_number=seat_data.seat_number,
                seat_section=seat_data.seat_section,
                user_id=user_id,
                expires_at=event_end_time
            )

    if not seat_locked:
        raise HTTPException(
            status_code=409,
            detail=f"Seat {seat_data.seat_number} in {seat_data.seat_section} section is currently being booked by another user. Please try again."
        )

    # Step 12: Determine seat price if not provided
    seat_price = seat_data.seat_price
    if seat_price is None:
        if seat_data.seat_section == "front" and booking.front_seat_price:
            seat_price = booking.front_seat_price
        elif seat_data.seat_section == "middle" and booking.middle_seat_price:
            seat_price = booking.middle_seat_price
        elif seat_data.seat_section == "back" and booking.back_seat_price:
            seat_price = booking.back_seat_price
        elif seat_data.seat_section == "general" and booking.seat_price:
            seat_price = booking.seat_price
        else:
            seat_price = 0.0

    # Step 13: Create or reactivate the seat booking (atomic transaction)
    try:
        if existing_row is not None:
            # Reactivate a previously cancelled seat booking in place
            existing_row.user_id = user_id
            existing_row.venue_id = booking.venue_id
            existing_row.seat_price = seat_price
            existing_row.status = "booked"
            existing_row.booked_at = datetime.now(timezone.utc)
            existing_row.expires_at = event_end_time
            new_seat_booking = existing_row
        else:
            new_seat_booking = SeatBooking(
                book_id=seat_data.book_id,
                user_id=user_id,
                venue_id=booking.venue_id,
                seat_number=seat_data.seat_number,
                seat_section=seat_data.seat_section,
                seat_price=seat_price,
                status="booked",
                expires_at=event_end_time
            )
            db.add(new_seat_booking)

        db.commit()
        db.refresh(new_seat_booking)

        logger.info(
            f"Seat booked successfully: Seat {seat_data.seat_number} ({seat_data.seat_section}) "
            f"for Booking {seat_data.book_id} by User {user.username}, expires at {event_end_time.isoformat()}"
        )

        seat_desc = f"Seat {seat_data.seat_number} ({seat_data.seat_section}) for \"{booking.name_event or 'Untitled event'}\""
        notify_user(
            user_id, "seat_booked", "Seat booked",
            seat_desc,
            link=f"event-seats.html?booking_id={seat_data.book_id}",
            data={"booking_id": seat_data.book_id, "seat_number": seat_data.seat_number}
        )
        if booking.user_id and booking.user_id != user_id:
            notify_user(
                booking.user_id, "seat_booked", f"{user.username} booked a seat at your event",
                f"{seat_desc} at {venue.name}",
                link=f"event-detail.html?booking_id={seat_data.book_id}",
                data={"booking_id": seat_data.book_id, "seat_number": seat_data.seat_number}
            )

        return {
            "message": "Seat booked successfully",
            "participant_id": new_seat_booking.participant_id,
            "book_id": new_seat_booking.book_id,
            "seat_number": new_seat_booking.seat_number,
            "seat_section": new_seat_booking.seat_section,
            "seat_price": new_seat_booking.seat_price,
            "expires_at": new_seat_booking.expires_at.isoformat() if new_seat_booking.expires_at else None,
            "booked_at": new_seat_booking.booked_at.isoformat() if new_seat_booking.booked_at else None
        }

    except IntegrityError:
        db.rollback()
        # Clear Redis lock since database transaction failed
        cache.unlock_seat(seat_data.book_id, seat_data.seat_number, seat_data.seat_section)
        raise HTTPException(
            status_code=409,
            detail="This seat is already booked for this event"
        )
    except Exception as e:
        db.rollback()
        # Clear Redis lock since database transaction failed
        cache.unlock_seat(seat_data.book_id, seat_data.seat_number, seat_data.seat_section)
        logger.error(f"Failed to book seat: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to book seat: {str(e)}")