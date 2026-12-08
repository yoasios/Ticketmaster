from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from backend.utility.database import get_db
from backend.models.book_venue import book_venue as BookingModel
from backend.models.participate_in_event import SeatBooking
from backend.auth.auth import get_authenticated_user
from backend.schemas.update_event_input import UpdateEventInput
from backend.security.input_sanitizer import sanitizer
from datetime import datetime, timezone
import logging

logger = logging.getLogger(__name__)

router = APIRouter()


@router.put("/update_event/{booking_id}")
def update_event(
    booking_id: int,
    event_data: UpdateEventInput,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_authenticated_user)
):
    """
    Update event details (name, description, attendees)
    Only the event host (user who booked the venue) can update.
    This does NOT affect seat bookings - they remain valid.
    """
    booking = db.query(BookingModel).filter(
        BookingModel.book_id == booking_id,
        BookingModel.user_id == user_id
    ).first()

    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found or you don't own it")

    if booking.status != "confirmed":
        raise HTTPException(
            status_code=400,
            detail=f"Cannot update event with status '{booking.status}'. Only confirmed events can be updated."
        )

    # Sanitize inputs
    try:
        if event_data.name_event is not None:
            name_event = sanitizer.sanitize_event_name(event_data.name_event)
        if event_data.description is not None:
            description = sanitizer.sanitize_description(event_data.description)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Only allow updating specific fields
    # Event date/time cannot be changed once booked (to avoid concurrency issues)
    if event_data.name_event is not None:
        booking.name_event = name_event
    if event_data.description is not None:
        booking.description = description
    if event_data.how_many_people is not None:
        # If reducing attendee limit, check current seat bookings
        current_seats = db.query(SeatBooking).filter(
            SeatBooking.book_id == booking_id,
            SeatBooking.status == "booked"
        ).count()
        new_limit = event_data.how_many_people
        if new_limit < current_seats:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot reduce attendee limit to {new_limit}. {current_seats} seats are already booked."
            )
        booking.how_many_people = new_limit

    try:
        db.commit()
        logger.info(f"Event {booking_id} updated by user {user_id}")
        return {"message": "Event updated successfully"}
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to update event {booking_id}: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to update event: {str(e)}")
