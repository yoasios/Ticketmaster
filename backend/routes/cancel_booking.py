from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from backend.utility.database import get_db
from backend.models.book_venue import book_venue as BookingModel
from backend.models.venues_data import venues as VenuesModel
from backend.auth.auth import get_authenticated_user
from backend.redis.redis_client import cache
from backend.security.rate_limiter import rate_limit, get_client_ip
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

        # Clear Redis booking status to make venue immediately available
        cache.clear_venue_booking(booking.venue_id)

        # Invalidate booking cache
        cache.delete_booking_cache(booking_id)

        # Atomic commit
        db.commit()

        return {"message": "Booking cancelled successfully"}

    except HTTPException:
        # Re-raise HTTP exceptions
        raise
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to cancel booking: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to cancel booking: {str(e)}")
