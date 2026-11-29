from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from backend.utility.database import get_db
from backend.models.book_venue import book_venue as BookingModel
from backend.models.venues_data import venues as VenuesModel
from backend.models.user_data import User
from backend.auth.auth import get_authenticated_user
import logging

logger = logging.getLogger(__name__)

router = APIRouter()

@router.get("/venue_bookings/{venue_id}")
def get_venue_bookings(
    venue_id: int,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_authenticated_user)
):
    """Get all bookings for a specific venue (venue owner only)"""
    # Verify user owns this venue
    venue = db.query(VenuesModel).filter(
        VenuesModel.venue_id == venue_id,
        VenuesModel.user_id == user_id
    ).first()

    if not venue:
        raise HTTPException(status_code=404, detail="Venue not found or you don't own it")

    bookings = db.query(BookingModel).filter(BookingModel.venue_id == venue_id).all()

    result = []
    for booking in bookings:
        user = db.query(User).filter(User.id == booking.user_id).first()
        result.append({
            "booking_id": booking.book_id,
            "booked_by": user.username if user else "Unknown",
            "event_name": booking.name_event,
            "description": booking.description,
            "total_price": booking.total_price,
            "date": booking.date.isoformat() if booking.date else None,
            "entry_time": booking.entry_time.isoformat() if booking.entry_time else None,
            "duration_hours": booking.how_long,
            "how_many_people": booking.how_many_people,
            "status": booking.status
        })

    return {"bookings": result}
