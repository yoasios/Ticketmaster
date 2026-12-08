import time
from collections import defaultdict
from fastapi import HTTPException, Request
from functools import wraps
from backend.redis.redis_client import cache
import logging

logger = logging.getLogger(__name__)

class RateLimiter:
    """Redis-based rate limiter for distributed protection"""

    def __init__(self):
        self.max_requests = 100  # Max requests per window
        self.window_seconds = 60  # Time window in seconds

    def is_allowed(self, key: str) -> bool:
        """Check if request is allowed for given key using Redis"""
        if not cache.enabled:
            # If Redis is down, use in-memory fallback
            return self._is_allowed_in_memory(key)

        try:
            redis_key = f"rate_limit:{key}"
            current_count = cache.redis.get(redis_key)

            if current_count is None:
                # First request in window
                cache.redis.setex(redis_key, self.window_seconds, 1)
                return True

            count = int(current_count)
            if count >= self.max_requests:
                logger.warning(f"Rate limit exceeded for key: {key}")
                return False

            # Increment counter
            cache.redis.incr(redis_key)
            return True

        except Exception as e:
            logger.warning(f"Redis rate limit check failed, using in-memory fallback: {e}")
            return self._is_allowed_in_memory(key)

    def _is_allowed_in_memory(self, key: str) -> bool:
        """In-memory fallback when Redis is unavailable"""
        if not hasattr(self, '_memory_requests'):
            self._memory_requests = defaultdict(list)

        now = time.time()
        # Remove old requests outside the window
        self._memory_requests[key] = [req_time for req_time in self._memory_requests[key] if now - req_time < self.window_seconds]

        if len(self._memory_requests[key]) >= self.max_requests:
            return False

        self._memory_requests[key].append(now)
        return True

    def cleanup(self):
        """Clean up old in-memory entries to prevent memory leaks"""
        if not hasattr(self, '_memory_requests'):
            return

        now = time.time()
        for key in list(self._memory_requests.keys()):
            self._memory_requests[key] = [req_time for req_time in self._memory_requests[key] if now - req_time < self.window_seconds]
            if not self._memory_requests[key]:
                del self._memory_requests[key]

rate_limiter = RateLimiter()

def rate_limit(key_func, max_requests=None, window_seconds=None):
    """Decorator to apply rate limiting to routes"""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Temporarily override settings if provided
            original_max = rate_limiter.max_requests
            original_window = rate_limiter.window_seconds

            if max_requests is not None:
                rate_limiter.max_requests = max_requests
            if window_seconds is not None:
                rate_limiter.window_seconds = window_seconds

            try:
                # Extract request from kwargs
                request = kwargs.get('request')
                if not request:
                    return func(*args, **kwargs)

                # Get key from request (e.g., IP address)
                key = key_func(request)

                if not rate_limiter.is_allowed(key):
                    raise HTTPException(
                        status_code=429,
                        detail=f"Too many requests. Maximum {rate_limiter.max_requests} requests per {rate_limiter.window_seconds} seconds."
                    )

                return func(*args, **kwargs)
            finally:
                # Restore original settings
                rate_limiter.max_requests = original_max
                rate_limiter.window_seconds = original_window
        return wrapper
    return decorator

def get_client_ip(request: Request) -> str:
    """Get client IP address from request"""
    # Check for forwarded headers (reverse proxy)
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()

    # Fall back to direct connection
    return request.client.host if request.client else "unknown"

def get_user_id(request: Request) -> str:
    """Get user ID from request for user-based rate limiting"""
    from backend.auth.auth import get_authenticated_user
    try:
        user_id = get_authenticated_user(request)
        return f"user:{user_id}"
    except:
        # Fall back to IP if not authenticated
        return f"ip:{get_client_ip(request)}"
