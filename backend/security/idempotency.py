from fastapi import HTTPException, Request, Header
from typing import Optional
from backend.redis.redis_client import cache
import hashlib
import json
import logging

logger = logging.getLogger(__name__)


def get_idempotency_key(request: Request, idempotency_key: Optional[str] = Header(None)) -> str:
    """
    Extract and validate idempotency key from request headers.
    
    Args:
        request: The FastAPI request object
        idempotency_key: The Idempotency-Key header value
        
    Returns:
        The validated idempotency key
        
    Raises:
        HTTPException: If key is missing for POST/PUT/DELETE requests
    """
    # Only require idempotency key for mutating operations
    if request.method in ["POST", "PUT", "DELETE"]:
        if not idempotency_key:
            raise HTTPException(
                status_code=400,
                detail="Idempotency-Key header is required for POST, PUT, and DELETE requests"
            )
        return idempotency_key
    return None


def check_idempotency(request: Request, idempotency_key: str, ttl: int = 3600) -> Optional[dict]:
    """
    Check if this request has already been processed.
    
    Args:
        request: The FastAPI request object
        idempotency_key: The idempotency key
        ttl: Time to live for cached responses (default 1 hour)
        
    Returns:
        The cached response if this request was already processed, None otherwise
    """
    if not cache.enabled:
        return None
    
    try:
        # Create a unique key for this request
        # Include method, path, and body hash to ensure uniqueness
        body = request._body if hasattr(request, '_body') else b''
        body_hash = hashlib.sha256(body).hexdigest()
        
        cache_key = f"idempotency:{request.method}:{request.url.path}:{idempotency_key}:{body_hash}"
        
        # Check if this request was already processed
        cached_response = cache.get(cache_key)
        
        if cached_response:
            logger.info(f"Idempotent request detected: {cache_key}")
            return json.loads(cached_response)
        
        return None
        
    except Exception as e:
        logger.warning(f"Failed to check idempotency: {e}")
        return None


def store_idempotency_response(request: Request, idempotency_key: str, response_data: dict, ttl: int = 3600):
    """
    Store the response for an idempotent request.
    
    Args:
        request: The FastAPI request object
        idempotency_key: The idempotency key
        response_data: The response data to cache
        ttl: Time to live for cached responses (default 1 hour)
    """
    if not cache.enabled:
        return
    
    try:
        # Create the same unique key
        body = request._body if hasattr(request, '_body') else b''
        body_hash = hashlib.sha256(body).hexdigest()
        
        cache_key = f"idempotency:{request.method}:{request.url.path}:{idempotency_key}:{body_hash}"
        
        # Store the response
        cache.set(cache_key, json.dumps(response_data), ttl)
        logger.info(f"Stored idempotent response: {cache_key}")
        
    except Exception as e:
        logger.warning(f"Failed to store idempotency response: {e}")
