from fastapi import APIRouter, Depends, HTTPException, Response, Request
from sqlalchemy.orm import Session
from backend.utility.database import get_db
from backend.models.user_data import User
from backend.models.venues_data import venues as VenuesModel
from backend.auth.auth import get_authenticated_user, set_cookie

router = APIRouter()

@router.get("/view_your_venues")
def view_your_venues(db: Session = Depends(get_db), user_id: int = Depends(get_authenticated_user)):
    # Get all venues for this user
    venues = db.query(VenuesModel).filter(VenuesModel.user_id == user_id).all()

    # Return clean venue data without SQLAlchemy internals
    return [{
        "venue_id": venue.venue_id,
        "name": venue.name,
        "description": venue.description,
        "location": venue.location,
        "price_per_hour": venue.price_per_hour,
        "category": venue.category,
        "status": venue.status,
        "created_at": venue.created_at.isoformat() if venue.created_at else None,
        "max_capacity": venue.max_capacity,
        "front_seats": venue.front_seats,
        "middle_seats": venue.middle_seats,
        "back_seats": venue.back_seats
    } for venue in venues]
