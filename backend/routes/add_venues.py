from fastapi import APIRouter, Depends, HTTPException, Response, Request
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from backend.utility.database import get_db
from backend.schemas.venues_input import venues as VenuesSchema
from backend.models.venues_data import venues as VenuesModel
from backend.auth.auth import get_authenticated_user
from backend.redis.redis_client import cache
from backend.security.input_sanitizer import sanitizer
from backend.security.rate_limiter import rate_limit, get_client_ip
import logging

logger = logging.getLogger(__name__)

router = APIRouter()



@router.post("/add_venues")
@rate_limit(get_client_ip, max_requests=10, window_seconds=60)
def add_venues(event_data: VenuesSchema, request: Request, response: Response, db: Session = Depends(get_db), user_id: int = Depends(get_authenticated_user)):
    # Sanitize inputs
    try:
        name = sanitizer.sanitize_venue_name(event_data.name)
        description = sanitizer.sanitize_description(event_data.description)
        location = sanitizer.sanitize_string(event_data.location)
        category = sanitizer.sanitize_string(event_data.category)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    # Validate status field - only allow 'active' or 'inactive' on creation
    # 'booked' status is managed automatically by the booking system
    if event_data.status not in ["active", "inactive"]:
        raise HTTPException(status_code=400, detail="Status must be 'active' or 'inactive'. 'booked' status is managed automatically by the booking system.")

    # Validate price
    if event_data.price_per_hour <= 0:
        raise HTTPException(status_code=400, detail="Price per hour must be greater than 0")

    # Validate capacity
    if event_data.max_capacity <= 0:
        raise HTTPException(status_code=400, detail="Max capacity must be greater than 0")

    # Create new venue
    try:
        new_venue = VenuesModel(
            name=name,
            description=description,
            location=location,
            price_per_hour=event_data.price_per_hour,
            category=category,
            status=event_data.status,
            user_id=user_id,
            max_capacity=event_data.max_capacity,
            front_seats=event_data.front_seats,
            middle_seats=event_data.middle_seats,
            back_seats=event_data.back_seats
        )

        db.add(new_venue)
        db.commit()
        db.refresh(new_venue)

        # Invalidate venue cache (only this venue)
        cache.delete_venue_cache(new_venue.venue_id)
        logger.info(f"Cache invalidated after venue creation: {new_venue.venue_id}")

        return {
            "message": "Venue added successfully",
            "venue_id": new_venue.venue_id,
            "name": new_venue.name,
            "location": new_venue.location
        }
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="You already have a venue with this name")
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to add venue: {str(e)}")