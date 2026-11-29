from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import and_
from sqlalchemy.exc import IntegrityError
from datetime import datetime, timedelta
from backend.utility.database import get_db
from backend.schemas.bookin_input import BookingInput
from backend.models.book_venue import book_venue as BookingModel
from backend.models.venues_data import venues as VenuesModel
from backend.models.user_data import User
from backend.auth.auth import get_authenticated_user
from backend.redis.redis_client import cache
import logging

logger = logging.getLogger(__name__)

router = APIRouter()

@router.post("/book_venue")
def book_venue(
    booking_data: BookingInput,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_authenticated_user)
):
    """
    Book a venue with simplified pricing logic
    - Validates venue availability
    - Checks user account age (must be 5+ days old)
    - Calculates pricing based on venue.price_per_hour * duration
    - Enforces 6-day gap rule for rebooking
    """

    # Step 1: Check if user is authorized and valid
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Step 2: Check if user's account is at least 5 days old
    account_age = datetime.now() - user.created_at
    if account_age < timedelta(days=5):
        days_remaining = (timedelta(days=5) - account_age).days
        raise HTTPException(
            status_code=403,
            detail=f"Your account must be at least 5 days old to book venues. {days_remaining} day(s) remaining."
        )

    # Step 3: Check if venue exists and is active
    venue = db.query(VenuesModel).filter(VenuesModel.venue_id == booking_data.venue_id).first()
    if not venue:
        raise HTTPException(status_code=404, detail="Venue not found")

    if venue.status != "active":
        raise HTTPException(status_code=400, detail="Venue is not available for booking")

    # Step 4: Check if venue is currently booked (Redis-based real-time availability)
    # This prevents overlapping bookings during the active rental period
    if cache.is_venue_booked(booking_data.venue_id):
        raise HTTPException(
            status_code=409,
            detail="Venue is currently booked and unavailable. Please try again later or choose a different date."
        )

    # Step 5: Check for existing confirmed bookings (with 6-day gap rule)
    booking_date = datetime.fromisoformat(booking_data.date).date()
    booking_datetime = datetime.fromisoformat(booking_data.date)
    entry_datetime = datetime.fromisoformat(booking_data.entry_time)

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
        date_gap = abs((booking_date - existing_date).days)

        # Rule: New booking must be at least 6 days away from existing booking
        if date_gap < 6:
            raise HTTPException(
                status_code=409,
                detail=f"Venue is already booked on {existing_date}. New booking must be at least 6 days away from existing bookings. Current gap: {date_gap} day(s)."
            )

    # Step 6: Validate attendee limit against venue capacity
    if booking_data.how_many_people is not None:
        if booking_data.how_many_people > venue.max_capacity:
            raise HTTPException(
                status_code=400,
                detail=f"Attendee limit ({booking_data.how_many_people}) exceeds venue capacity ({venue.max_capacity})"
            )

    # Step 7: Calculate total price based on venue.price_per_hour * duration
    total_price = venue.price_per_hour * booking_data.how_long
    logger.info(f"Total price calculation: Venue price ${venue.price_per_hour}/h x {booking_data.how_long}h = ${total_price}")

    # Step 8: Create the booking (atomic transaction)
    try:
        new_booking = BookingModel(
            venue_id=booking_data.venue_id,
            user_id=user_id,
            how_long=booking_data.how_long,
            how_many_people=booking_data.how_many_people,
            total_price=total_price,
            date=booking_datetime,
            name_event=booking_data.name_event,
            description=booking_data.description,
            entry_time=entry_datetime,
            status="confirmed"
        )

        # Add booking to session
        db.add(new_booking)

        # Atomic commit - booking is saved
        db.commit()
        db.refresh(new_booking)
        logger.info(f"Booking created successfully: Booking ID {new_booking.book_id} for Venue {venue.name} by User {user.username}")

        # Set Redis-based booking expiry (automatically marks venue as available after duration)
        # The key expires automatically after the rental duration, no background process needed
        cache.set_venue_booked(booking_data.venue_id, booking_data.how_long)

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
        raise HTTPException(
            status_code=409,
            detail="You already have a booking for this venue on this date"
        )
    except Exception as e:
        # Atomic rollback - booking is rolled back
        db.rollback()
        logger.error(f"Failed to create booking: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to book venue: {str(e)}")
