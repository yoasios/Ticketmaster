from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from backend.utility.database import get_db
from backend.models.book_venue import book_venue as BookingModel
from backend.models.venues_data import venues as VenuesModel
from backend.models.participate_in_event import SeatBooking
from backend.models.user_data import User
from backend.auth.auth import get_authenticated_user
from backend.redis.redis_client import cache
from backend.security.rate_limiter import rate_limit, get_client_ip
from backend.notifications import notify_user
from sqlalchemy import and_
import logging

logger = logging.getLogger(__name__)

router = APIRouter()

@router.put("/cancel_booking/{booking_id}")
@rate_limit(get_client_ip, max_requests=20, window_seconds=60)
def cancel_booking(
    booking_id: int,
    request: Request,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_authenticated_user)
):
    """Cancel a booking (by the user who booked it) - atomic transaction"""
    try:
        booking = db.query(BookingModel).filter(
            BookingModel.book_id == booking_id,
            BookingModel.user_id == user_id
        ).first()

        if not booking:
            raise HTTPException(status_code=404, detail="Booking not found")

        if booking.status != "confirmed":
            raise HTTPException(status_code=400, detail="Booking cannot be cancelled")

        # Update booking status
        booking.status = "cancelled"

        # Cascade: cancel all seat bookings for this event so they don't
        # remain "booked" forever. Redis seat locks are cleared by
        # delete_booking_cache below.
        seat_rows = db.query(SeatBooking).filter(
            and_(SeatBooking.book_id == booking_id, SeatBooking.status == "booked")
        ).all()
        for seat_row in seat_rows:
            seat_row.status = "cancelled"

        # Clear Redis booking status to make venue immediately available
        cache.clear_venue_booking(booking.venue_id)

        # Invalidate booking cache
        cache.delete_booking_cache(booking_id)

        # Atomic commit
        db.commit()

        venue = db.query(VenuesModel).filter(VenuesModel.venue_id == booking.venue_id).first()
        venue_name = venue.name if venue else "the venue"
        event_name = booking.name_event or "Untitled event"
        actor = db.query(User).filter(User.id == user_id).first()
        actor_name = actor.username if actor else "A user"

        if venue and venue.user_id and venue.user_id != user_id:
            notify_user(
                venue.user_id, "booking_cancelled", f"Booking cancelled at {venue_name}",
                f"{actor_name} cancelled \"{event_name}\"",
                link=f"venue-detail.html?venue_id={venue.venue_id}",
                data={"booking_id": booking_id}
            )

        # Notify everyone holding a seat for this event
        seat_holders = db.query(SeatBooking.user_id).filter(
            and_(SeatBooking.book_id == booking_id, SeatBooking.status == "booked")
        ).distinct().all()
        for (holder_id,) in seat_holders:
            if holder_id != user_id:
                notify_user(
                    holder_id, "event_cancelled", "Event cancelled",
                    f"\"{event_name}\" at {venue_name} was cancelled by {actor_name}",
                    link=f"event-detail.html?booking_id={booking_id}",
                    data={"booking_id": booking_id}
                )

        return {"message": "Booking cancelled successfully"}

    except HTTPException:
        # Re-raise HTTP exceptions
        raise
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to cancel booking: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to cancel booking: {str(e)}")
