import redis
import json
import logging

logger = logging.getLogger(__name__)

class RedisCache:
    """Redis cache with graceful fallback to database"""
    
    def __init__(self):
        self.redis = None
        self.enabled = False
    
    def connect(self):
        """Connect to Redis, mark as disabled if connection fails"""
        try:
            self.redis = redis.Redis(
                host="localhost",
                port=6379,
                decode_responses=True,
                socket_connect_timeout=2,  # Fast timeout
                socket_timeout=2,
                retry_on_timeout=False
            )
            # Test connection
            self.redis.ping()
            self.enabled = True
            logger.info("Redis cache connected successfully")
        except Exception as e:
            self.enabled = False
            logger.warning(f"Redis connection failed, caching disabled: {e}")
    
    def get(self, key: str):
        """Get value from cache, return None if Redis is down or key doesn't exist"""
        if not self.enabled:
            return None
        try:
            return self.redis.get(key)
        except Exception as e:
            logger.warning(f"Redis get failed for key {key}: {e}")
            return None
    
    def set(self, key: str, value: str, ttl: int = 300):
        """Set value in cache with TTL, ignore errors"""
        if not self.enabled:
            return
        try:
            self.redis.setex(key, ttl, value)
        except Exception as e:
            logger.warning(f"Redis set failed for key {key}: {e}")
    
    def delete(self, key: str):
        """Delete key from cache, ignore errors"""
        if not self.enabled:
            return
        try:
            self.redis.delete(key)
        except Exception as e:
            logger.warning(f"Redis delete failed for key {key}: {e}")
    
    def delete_pattern(self, pattern: str):
        """Delete keys matching pattern, ignore errors"""
        if not self.enabled:
            return
        try:
            keys = self.redis.keys(pattern)
            if keys:
                self.redis.delete(*keys)
        except Exception as e:
            logger.warning(f"Redis delete_pattern failed for {pattern}: {e}")
    
    def set_venue_booked(self, venue_id: int, duration_hours: int):
        """Mark venue as booked with expiry time (TTL = duration in seconds)"""
        if not self.enabled:
            return
        try:
            key = f"venue:{venue_id}:booked"
            ttl_seconds = duration_hours * 3600  # Convert hours to seconds
            self.redis.setex(key, ttl_seconds, "booked")
            logger.info(f"Venue {venue_id} marked as booked for {duration_hours} hours (expires in {ttl_seconds}s)")
        except Exception as e:
            logger.warning(f"Failed to set venue {venue_id} as booked: {e}")
    
    def is_venue_booked(self, venue_id: int) -> bool:
        """Check if venue is currently booked (Redis key exists)"""
        if not self.enabled:
            return False  # If Redis is down, rely on database logic
        try:
            key = f"venue:{venue_id}:booked"
            return self.redis.exists(key) > 0
        except Exception as e:
            logger.warning(f"Failed to check venue {venue_id} booking status: {e}")
            return False
    
    def clear_venue_booking(self, venue_id: int):
        """Manually clear venue booking status (e.g., on cancellation)"""
        if not self.enabled:
            return
        try:
            key = f"venue:{venue_id}:booked"
            self.redis.delete(key)
            logger.info(f"Cleared booking status for venue {venue_id}")
        except Exception as e:
            logger.warning(f"Failed to clear venue {venue_id} booking status: {e}")
    
    def close(self):
        """Close Redis connection"""
        if self.redis:
            self.redis.close()

# Global cache instance
cache = RedisCache()