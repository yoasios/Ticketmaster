from fastapi import APIRouter, Depends, HTTPException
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


@router.get("/event_seats/{book_id}")
def get_event_seats(
    book_id: int,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_authenticated_user)
):
    """
    Get all seat bookings for a specific event (booking)
    """
    # Verify booking exists
    booking = db.query(BookingModel).filter(BookingModel.book_id == book_id).first()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    # Get venue information
    venue = db.query(VenuesModel).filter(VenuesModel.venue_id == booking.venue_id).first()
    if not venue:
        raise HTTPException(status_code=404, detail="Venue not found")

    # Get all seat bookings for this event
    seat_bookings = db.query(SeatBooking).filter(SeatBooking.book_id == book_id).all()

    result = []
    for seat in seat_bookings:
        user = db.query(User).filter(User.id == seat.user_id).first()
        result.append({
            "participant_id": seat.participant_id,
            "seat_number": seat.seat_number,
            "seat_section": seat.seat_section,
            "seat_price": seat.seat_price,
            "status": seat.status,
            "booked_by": user.username if user else "Unknown",
            "booked_at": seat.booked_at.isoformat() if seat.booked_at else None,
            "expires_at": seat.expires_at.isoformat() if seat.expires_at else None
        })

    return {
        "book_id": book_id,
        "event_name": booking.name_event,
        "total_seats_booked": len([s for s in seat_bookings if s.status == "booked"]),
        "seat_bookings": result,
        "event_info": {
            "event_name": booking.name_event,
            "venue_name": venue.name,
            "venue_max_capacity": venue.max_capacity,
            "front_seats": venue.front_seats,
            "middle_seats": venue.middle_seats,
            "back_seats": venue.back_seats,
            "date": booking.date.strftime("%Y-%m-%d") if booking.date else None,
            "entry_time": booking.entry_time.strftime("%Y-%m-%d %H:%M:%S") if booking.entry_time else None,
            "duration_hours": booking.how_long,
            "front_seat_price": booking.front_seat_price,
            "middle_seat_price": booking.middle_seat_price,
            "back_seat_price": booking.back_seat_price
        }
    }