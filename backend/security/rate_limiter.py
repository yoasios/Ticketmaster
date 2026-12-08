import time
from collections import defaultdict
from fastapi import HTTPException, Request
from functools import wraps

class RateLimiter:
    """Simple in-memory rate limiter for brute force protection"""

    def __init__(self):
        self.requests = defaultdict(list)
        self.max_requests = 10  # Max requests per window
        self.window_seconds = 60  # Time window in seconds

    def is_allowed(self, key: str) -> bool:
        """Check if request is allowed for given key"""
        now = time.time()
        # Remove old requests outside the window
        self.requests[key] = [req_time for req_time in self.requests[key] if now - req_time < self.window_seconds]

        if len(self.requests[key]) >= self.max_requests:
            return False

        self.requests[key].append(now)
        return True

    def cleanup(self):
        """Clean up old entries to prevent memory leaks"""
        now = time.time()
        for key in list(self.requests.keys()):
            self.requests[key] = [req_time for req_time in self.requests[key] if now - req_time < self.window_seconds]
            if not self.requests[key]:
                del self.requests[key]

rate_limiter = RateLimiter()

def rate_limit(key_func):
    """Decorator to apply rate limiting to routes"""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # Extract request from kwargs
            request = kwargs.get('request')
            if not request:
                return await func(*args, **kwargs)

            # Get key from request (e.g., IP address)
            key = key_func(request)

            if not rate_limiter.is_allowed(key):
                raise HTTPException(status_code=429, detail="Too many requests. Please try again later.")

            return await func(*args, **kwargs)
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
