from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_
from backend.utility.database import get_db
from backend.models.venues_data import venues as VenuesModel
from backend.auth.auth import get_authenticated_user
from backend.redis.redis_client import cache
from backend.security.input_sanitizer import sanitizer
import json
import logging

logger = logging.getLogger(__name__)

router = APIRouter()

@router.get("/search_venues")
def search_venues(
    db: Session = Depends(get_db),
    user_id: int = Depends(get_authenticated_user),
    q: str = Query(..., min_length=1, description="Search query"),
    category: str = Query(None, description="Filter by category"),
    min_price: int = Query(None, ge=0, description="Minimum price per hour"),
    max_price: int = Query(None, ge=0, description="Maximum price per hour"),
    skip: int = Query(0, ge=0, description="Number of venues to skip"),
    limit: int = Query(20, ge=1, le=100, description="Number of venues to return")
):
    """
    Search venues with caching
    - Uses Redis cache for search results (2 min TTL for searches)
    - Falls back to database if cache fails
    """
    # Sanitize search query
    try:
        q = sanitizer.sanitize_string(q)
        if category:
            category = sanitizer.sanitize_string(category)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    
    # Create cache key from search parameters
    cache_key_parts = ["venues", "search", q.lower()]
    if category:
        cache_key_parts.append(f"category:{category}")
    if min_price is not None:
        cache_key_parts.append(f"min_price:{min_price}")
    if max_price is not None:
        cache_key_parts.append(f"max_price:{max_price}")
    cache_key_parts.append(f"skip:{skip}")
    cache_key_parts.append(f"limit:{limit}")
    cache_key = ":".join(cache_key_parts)
    
    # Try to get from cache
    cached_data = cache.get(cache_key)
    if cached_data:
        logger.info(f"Cache HIT for search_venues: {cache_key}")
        return json.loads(cached_data)
    
    logger.info(f"Cache MISS for search_venues: {cache_key}")
    
    # Cache miss - query database
    query = db.query(VenuesModel).filter(VenuesModel.status == "active")
    
    # Apply search filter
    search_term = f"%{q}%"
    query = query.filter(
        or_(
            VenuesModel.name.ilike(search_term),
            VenuesModel.location.ilike(search_term),
            VenuesModel.description.ilike(search_term)
        )
    )
    
    # Apply category filter
    if category:
        query = query.filter(VenuesModel.category == category)
    
    # Apply price filters
    if min_price is not None:
        query = query.filter(VenuesModel.price_per_hour >= min_price)
    
    if max_price is not None:
        query = query.filter(VenuesModel.price_per_hour <= max_price)
    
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
    
    # Cache the result (2 minutes TTL for searches)
    cache.set(cache_key, json.dumps(result), ttl=120)
    
    return result
