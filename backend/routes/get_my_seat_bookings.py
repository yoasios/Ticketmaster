from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from backend.utility.database import get_db
from backend.models.participate_in_event import SeatBooking
from backend.models.book_venue import book_venue as BookingModel
from backend.models.venues_data import venues as VenuesModel
from backend.models.user_data import User
from backend.auth.auth import get_authenticated_user
import logging

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/my_seat_bookings")
def get_my_seat_bookings(
    db: Session = Depends(get_db),
    user_id: int = Depends(get_authenticated_user)
):
    """
    Get all seat bookings for the authenticated user
    """
    seat_bookings = db.query(SeatBooking).filter(SeatBooking.user_id == user_id).all()

    result = []
    for seat in seat_bookings:
        booking = db.query(BookingModel).filter(BookingModel.book_id == seat.book_id).first()
        venue = db.query(VenuesModel).filter(VenuesModel.venue_id == seat.venue_id).first()
        user = db.query(User).filter(User.id == seat.user_id).first()
        result.append({
            "participant_id": seat.participant_id,
            "book_id": seat.book_id,
            "venue_id": seat.venue_id,
            "event_name": booking.name_event if booking else "Unknown",
            "venue_name": venue.name if venue else "Unknown",
            "seat_number": seat.seat_number,
            "seat_section": seat.seat_section,
            "seat_price": seat.seat_price,
            "status": seat.status,
            "event_date": booking.date.isoformat() if booking and booking.date else None,
            "entry_time": booking.entry_time.isoformat() if booking and booking.entry_time else None,
            "booked_at": seat.booked_at.isoformat() if seat.booked_at else None,
            "expires_at": seat.expires_at.isoformat() if seat.expires_at else None
        })

    return {"seat_bookings": result}