from fastapi import APIRouter, Depends, HTTPException, Response, Request
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from backend.utility.database import get_db
from backend.schemas.venues_input import venues as VenuesSchema
from backend.models.user_data import User
from backend.models.venues_data import venues as VenuesModel
from backend.auth.auth import get_authenticated_user, set_cookie
from backend.redis.redis_client import cache
import logging

logger = logging.getLogger(__name__)

router = APIRouter()

@router.post("/add_venues")
def add_venues(event_data: VenuesSchema, request: Request, response: Response, db: Session = Depends(get_db), user_id: int = Depends(get_authenticated_user)):
    # Get user for role info
    user = db.query(User).filter(User.id == user_id).first()

    # Validate status field
    if event_data.status not in ["active", "inactive", "booked"]:
        raise HTTPException(status_code=400, detail="Status must be 'active', 'inactive', or 'booked'")

    # Validate price
    if event_data.price_per_hour <= 0:
        raise HTTPException(status_code=400, detail="Price per hour must be greater than 0")

    # Validate capacity
    if event_data.max_capacity <= 0:
        raise HTTPException(status_code=400, detail="Max capacity must be greater than 0")

    # Create new venue
    try:
        new_venue = VenuesModel(
            name=event_data.name,
            description=event_data.description,
            location=event_data.location,
            price_per_hour=event_data.price_per_hour,
            category=event_data.category,
            status=event_data.status,
            user_id=user_id,
            max_capacity=event_data.max_capacity,
            front_seats=event_data.front_seats,
            middle_seats=event_data.middle_seats,
            back_seats=event_data.back_seats
        )

        # Update user role to venue_owner if not already
        if user.role != "venue_owner":
            user.role = "venue_owner"

        db.add(new_venue)
        db.commit()
        db.refresh(new_venue)

        # Invalidate venue cache (delete all venue-related cache keys)
        cache.delete_pattern("venues:*")
        logger.info(f"Cache invalidated after venue creation: {new_venue.venue_id}")

        # Update JWT/cookie with new role and venue_id
        set_cookie(response, {
            "user_id": user_id,
            "role": user.role,
            "venue_id": new_venue.venue_id
        })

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