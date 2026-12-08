from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from backend.utility.database import get_db
from backend.models.participate_in_event import SeatBooking
from backend.auth.auth import get_authenticated_user
from backend.redis.redis_client import cache
from backend.security.rate_limiter import rate_limit, get_client_ip
from datetime import datetime, timezone
import logging

logger = logging.getLogger(__name__)

router = APIRouter()


@router.put("/cancel_seat_booking/{participant_id}")
@rate_limit(get_client_ip, max_requests=30, window_seconds=60)
def cancel_seat_booking(
    participant_id: int,
    request: Request,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_authenticated_user)
):
    """
    Cancel a seat booking (by the user who booked it)
    """
    seat_booking = db.query(SeatBooking).filter(
        SeatBooking.participant_id == participant_id,
        SeatBooking.user_id == user_id
    ).first()

    if not seat_booking:
        raise HTTPException(status_code=404, detail="Seat booking not found")

    if seat_booking.status != "booked":
        raise HTTPException(
            status_code=400,
            detail=f"Seat booking cannot be cancelled (current status: {seat_booking.status})"
        )

    try:
        seat_booking.status = "cancelled"
        seat_booking.cancelled_at = datetime.now(timezone.utc)

        db.commit()

        # Unlock seat in Redis with ownership verification
        cache.unlock_seat(
            seat_booking.book_id, 
            seat_booking.seat_number, 
            seat_booking.seat_section,
            user_id=user_id  # Verify ownership during unlock
        )

        logger.info(f"Seat booking cancelled: Participant ID {participant_id} by User {user_id}")

        return {"message": "Seat booking cancelled successfully"}

    except Exception as e:
        db.rollback()
        logger.error(f"Failed to cancel seat booking: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to cancel seat booking: {str(e)}")