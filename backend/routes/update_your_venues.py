from fastapi import APIRouter, Depends, HTTPException, Response, Request
from sqlalchemy.orm import Session
from backend.utility.database import get_db
from backend.models.user_data import User
from backend.models.venues_data import (
    SEAT_SECTION_FIELDS,
    SEAT_SECTION_MIN_CAPACITY,
    validate_seat_breakdown,
    venues as VenuesModel,
)
from backend.models.book_venue import book_venue as BookingModel
from backend.models.participate_in_event import SeatBooking
from backend.auth.auth import get_authenticated_user
from backend.redis.redis_client import cache
from backend.schemas.venues_input import VenueUpdate
from backend.security.rate_limiter import rate_limit, get_client_ip
import logging

logger = logging.getLogger(__name__)

router = APIRouter()

@router.put("/update_your_venues/{venue_id}")
@rate_limit(get_client_ip, max_requests=30, window_seconds=60)
def update_your_venues(venue_id: int, venue_update: VenueUpdate, request: Request, db: Session = Depends(get_db), user_id: int = Depends(get_authenticated_user)):
    # Get the venue with row lock for optimistic locking
    venue = db.query(VenuesModel).filter(
        VenuesModel.venue_id == venue_id, 
        VenuesModel.user_id == user_id
    ).with_for_update().first()
    
    if not venue:
        raise HTTPException(status_code=404, detail="Venue not found")
    
    # Store current version for optimistic locking
    current_version = venue.version
    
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

    provided_seat_fields = {
        field for field in SEAT_SECTION_FIELDS
        if field in venue_update.model_fields_set
    }
    candidate_capacity = (
        venue_update.max_capacity
        if venue_update.max_capacity is not None
        else venue.max_capacity
    )
    candidate_seats = {
        field: (
            getattr(venue_update, field)
            if field in venue_update.model_fields_set
            else getattr(venue, field)
        )
        for field in SEAT_SECTION_FIELDS
    }

    if candidate_capacity < SEAT_SECTION_MIN_CAPACITY:
        if any(candidate_seats[field] is not None for field in provided_seat_fields):
            raise HTTPException(
                status_code=400,
                detail="Seat sections are only available for venues with 55+ capacity"
            )
    else:
        try:
            validate_seat_breakdown(
                candidate_capacity,
                candidate_seats["front_seats"],
                candidate_seats["middle_seats"],
                candidate_seats["back_seats"],
            )
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

    if venue_update.max_capacity is not None:
        if venue_update.max_capacity <= 0:
            raise HTTPException(status_code=400, detail="Max capacity must be greater than 0")

        # Check existing seat bookings before reducing capacity
        if venue_update.max_capacity < venue.max_capacity:
            # Get all confirmed bookings for this venue
            bookings = db.query(BookingModel).filter(
                BookingModel.venue_id == venue_id,
                BookingModel.status == "confirmed"
            ).all()

            for booking in bookings:
                booked_seats = db.query(SeatBooking).filter(
                    SeatBooking.book_id == booking.book_id,
                    SeatBooking.status == "booked"
                ).count()

                if booked_seats > venue_update.max_capacity:
                    raise HTTPException(
                        status_code=400,
                        detail=f"Cannot reduce capacity to {venue_update.max_capacity}. "
                              f"Booking '{booking.name_event}' has {booked_seats} confirmed seats."
                    )

        venue.max_capacity = venue_update.max_capacity
    if candidate_capacity < SEAT_SECTION_MIN_CAPACITY:
        for field in SEAT_SECTION_FIELDS:
            setattr(venue, field, None)
    else:
        for field in SEAT_SECTION_FIELDS:
            if field in venue_update.model_fields_set:
                setattr(venue, field, getattr(venue_update, field))
    
    # Increment version for optimistic locking
    venue.version = current_version + 1
    
    try:
        db.commit()
        db.refresh(venue)
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="This venue was modified by another request. Please refresh and try again."
        )
    
    # Invalidate venue cache (only this venue)
    cache.delete_venue_cache(venue_id)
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
