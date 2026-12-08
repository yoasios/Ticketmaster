from fastapi import APIRouter, Depends, HTTPException, Response, Request
from sqlalchemy.orm import Session
from backend.utility.database import get_db
from backend.models.user_data import User
from backend.models.venues_data import venues as VenuesModel
from backend.auth.auth import get_authenticated_user
from backend.redis.redis_client import cache
from backend.schemas.venues_input import VenueUpdate
import logging

logger = logging.getLogger(__name__)

router = APIRouter()

@router.put("/update_your_venues/{venue_id}")
def update_your_venues(venue_id: int, venue_update: VenueUpdate, db: Session = Depends(get_db), user_id: int = Depends(get_authenticated_user)):
    # Get the venue
    venue = db.query(VenuesModel).filter(VenuesModel.venue_id == venue_id, VenuesModel.user_id == user_id).first()
    if not venue:
        raise HTTPException(status_code=404, detail="Venue not found")
    
    # Update only provided fields
    if venue_update.name is not None:
        venue.name = venue_update.name
    if venue_update.description is not None:
        venue.description = venue_update.description
    if venue_update.location is not None:
        venue.location = venue_update.location
    if venue_update.price_per_hour is not None:
        if venue_update.price_per_hour <= 0:
            raise HTTPException(status_code=400, detail="Price per hour must be greater than 0")
        venue.price_per_hour = venue_update.price_per_hour
    if venue_update.category is not None:
        venue.category = venue_update.category
    if venue_update.status is not None:
        # Only allow 'active' or 'inactive' - 'booked' is managed by the booking system
        if venue_update.status not in ["active", "inactive"]:
            raise HTTPException(status_code=400, detail="Status must be 'active' or 'inactive'. 'booked' status is managed automatically by the booking system.")

        # If trying to set to 'active', check if venue is currently booked in Redis
        if venue_update.status == "active" and cache.is_venue_booked(venue_id):
            raise HTTPException(
                status_code=409,
                detail="Cannot set venue to 'active' while it is currently booked. Wait for the booking to expire or cancel the booking first."
            )

        venue.status = venue_update.status
    if venue_update.max_capacity is not None:
        if venue_update.max_capacity <= 0:
            raise HTTPException(status_code=400, detail="Max capacity must be greater than 0")
        venue.max_capacity = venue_update.max_capacity
    if venue_update.front_seats is not None:
        venue.front_seats = venue_update.front_seats
    if venue_update.middle_seats is not None:
        venue.middle_seats = venue_update.middle_seats
    if venue_update.back_seats is not None:
        venue.back_seats = venue_update.back_seats
    
    db.commit()
    db.refresh(venue)
    
    # Invalidate venue cache
    cache.delete_pattern("venues:*")
    logger.info(f"Cache invalidated after venue update: {venue_id}")
    
    return {
        "venue_id": venue.venue_id,
        "name": venue.name,
        "description": venue.description,
        "location": venue.location,
        "price_per_hour": venue.price_per_hour,
        "category": venue.category,
        "status": venue.status,
        "max_capacity": venue.max_capacity,
        "front_seats": venue.front_seats,
        "middle_seats": venue.middle_seats,
        "back_seats": venue.back_seats
    }
