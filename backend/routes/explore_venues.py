from fastapi import APIRouter, Depends, HTTPException, Response, Request, Query
from sqlalchemy.orm import Session
from backend.utility.database import get_db
from backend.schemas.venues_input import venues as VenuesSchema
from backend.models.user_data import User
from backend.models.venues_data import venues as VenuesModel
from backend.auth.auth import get_authenticated_user, set_cookie
from backend.redis.redis_client import cache
import json
import hashlib
import logging

logger = logging.getLogger(__name__)

router = APIRouter()

@router.get("/explore_venues")
def explore_venues(
    db: Session = Depends(get_db), 
    user_id: int = Depends(get_authenticated_user),
    search: str = Query(None, description="Search by name, location, or description"),
    category: str = Query(None, description="Filter by category"),
    skip: int = Query(0, ge=0, description="Number of venues to skip"),
    limit: int = Query(50, ge=1, le=100, description="Number of venues to return")
):
    """
    Get venues with caching
    - Uses Redis cache for venue listings (5 min TTL)
    - Falls back to database if cache fails
    - Invalidates cache on venue changes
    """
    
    # Create cache key from query parameters
    cache_key_parts = ["venues", "explore"]
    if search:
        cache_key_parts.append(f"search:{search.lower()}")
    if category:
        cache_key_parts.append(f"category:{category}")
    cache_key_parts.append(f"skip:{skip}")
    cache_key_parts.append(f"limit:{limit}")
    cache_key = ":".join(cache_key_parts)
    
    # Try to get from cache
    cached_data = cache.get(cache_key)
    if cached_data:
        logger.info(f"Cache HIT for explore_venues: {cache_key}")
        return json.loads(cached_data)
    
    logger.info(f"Cache MISS for explore_venues: {cache_key}")
    
    # Cache miss - query database
    query = db.query(VenuesModel).filter(VenuesModel.status == "active")
    
    # Apply search filter
    if search:
        search_term = f"%{search}%"
        query = query.filter(
            (VenuesModel.name.ilike(search_term)) |
            (VenuesModel.location.ilike(search_term)) |
            (VenuesModel.description.ilike(search_term))
        )
    
    # Apply category filter
    if category:
        query = query.filter(VenuesModel.category == category)
    
    # Get total count
    total = query.count()
    
    # Apply pagination
    venues = query.offset(skip).limit(limit).all()

    # Format response
    result = {
        "venues": [{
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
        } for venue in venues],
        "total": total,
        "skip": skip,
        "limit": limit,
        "has_more": skip + limit < total
    }
    
    # Cache the result (5 minutes TTL)
    cache.set(cache_key, json.dumps(result), ttl=300)
    
    return result
