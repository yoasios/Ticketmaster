from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from backend.utility.database import get_db
from backend.models.venues_data import venues as VenuesModel
from backend.auth.auth import get_authenticated_user
import logging

logger = logging.getLogger(__name__)

router = APIRouter()

@router.get("/venue/{venue_id}")
def get_venue(
    venue_id: int,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_authenticated_user)
):
    """Get a single venue by ID"""
    venue = db.query(VenuesModel).filter(VenuesModel.venue_id == venue_id).first()
    
    if not venue:
        raise HTTPException(status_code=404, detail="Venue not found")
    
    return {
        "venue_id": venue.venue_id,
        "name": venue.name,
        "description": venue.description,
        "location": venue.location,
        "price_per_hour": venue.price_per_hour,
        "category": venue.category,
        "status": venue.status,
        "user_id": venue.user_id,
        "created_at": venue.created_at.isoformat() if venue.created_at else None,
        "max_capacity": venue.max_capacity,
        "front_seats": venue.front_seats,
        "middle_seats": venue.middle_seats,
        "back_seats": venue.back_seats
    }
