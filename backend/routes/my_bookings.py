from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from backend.utility.database import get_db
from backend.models.book_venue import book_venue as BookingModel
from backend.models.venues_data import venue_has_seat_sections, venues as VenuesModel
from backend.auth.auth import get_authenticated_user
import logging

logger = logging.getLogger(__name__)

router = APIRouter()

@router.get("/my_bookings")
def get_my_bookings(
    db: Session = Depends(get_db),
    user_id: int = Depends(get_authenticated_user)
):
    """Get all bookings for the authenticated user"""
    bookings = db.query(BookingModel).filter(BookingModel.user_id == user_id).all()

    result = []
    for booking in bookings:
        venue = db.query(VenuesModel).filter(VenuesModel.venue_id == booking.venue_id).first()
        result.append({
            "booking_id": booking.book_id,
            "venue_name": venue.name if venue else "Unknown",
            "venue_location": venue.location if venue else "Unknown",
            "event_name": booking.name_event,
            "description": booking.description,
            "total_price": booking.total_price,
            "date": booking.date.isoformat() if booking.date else None,
            "entry_time": booking.entry_time.isoformat() if booking.entry_time else None,
            "duration_hours": booking.how_long,
            "how_many_people": booking.how_many_people,
            "status": booking.status,
            "venue_id": venue.venue_id if venue else None,
            "venue_max_capacity": venue.max_capacity if venue else None,
            "venue_price_per_hour": venue.price_per_hour if venue else None,
            "venue_has_seat_sections": venue_has_seat_sections(venue) if venue else False,
            "seat_price": booking.seat_price
        })

    return {"bookings": result}
