from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from backend.utility.database import get_db
from backend.models.participate_in_event import SeatBooking
from backend.models.book_venue import book_venue as BookingModel
from backend.models.venues_data import venue_has_seat_sections, venues as VenuesModel
from backend.models.user_data import User
from backend.auth.auth import get_authenticated_user
from datetime import datetime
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

    host = db.query(User).filter(User.id == booking.user_id).first()
    today = datetime.now().date()
    event_date = booking.date.date() if booking.date else None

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
            "event_id": booking.book_id,
            "event_name": booking.name_event,
            "event_description": booking.description,
            "status": booking.status,
            "how_many_people": booking.how_many_people,
            "total_price": booking.total_price,
            "venue_id": venue.venue_id,
            "venue_name": venue.name,
            "venue_location": venue.location,
            "venue_category": venue.category,
            "venue_status": venue.status,
            "venue_max_capacity": venue.max_capacity,
            "venue_price_per_hour": venue.price_per_hour,
            "front_seats": venue.front_seats,
            "middle_seats": venue.middle_seats,
            "back_seats": venue.back_seats,
            "host_id": host.id if host else None,
            "host_name": host.username if host else "Unknown",
            "is_upcoming": event_date is not None and event_date >= today,
            "date": booking.date.strftime("%Y-%m-%d") if booking.date else None,
            "entry_time": booking.entry_time.strftime("%Y-%m-%d %H:%M:%S") if booking.entry_time else None,
            "duration_hours": booking.how_long,
            "front_seat_price": booking.front_seat_price,
            "middle_seat_price": booking.middle_seat_price,
            "back_seat_price": booking.back_seat_price,
            # Single-section seating for venues without a seat breakdown
            "general_seats": None if venue_has_seat_sections(venue) else venue.max_capacity,
            "seat_price": booking.seat_price,
            "general_seat_price": booking.seat_price
        }
    }