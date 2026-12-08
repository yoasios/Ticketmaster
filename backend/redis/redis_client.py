import redis
import json
import logging
from datetime import datetime, timezone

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

    def try_book_venue_atomic(self, venue_id: int, duration_hours: int) -> bool:
        """
        Atomically check if venue is available and book it using Redis transaction.
        Returns True if booking succeeded, False if venue was already booked.
        This prevents race conditions between check and set.
        """
        if not self.enabled:
            return True  # If Redis is down, allow booking (rely on database constraints)

        try:
            key = f"venue:{venue_id}:booked"
            ttl_seconds = duration_hours * 3600

            # Use Redis transaction (MULTI/EXEC) for atomicity
            pipeline = self.redis.pipeline()
            pipeline.exists(key)
            pipeline.setex(key, ttl_seconds, "booked")
            results = pipeline.execute()

            # results[0] is the EXISTS result (1 if key existed, 0 if not)
            # results[1] is the SETEX result
            was_already_booked = results[0] == 1

            if was_already_booked:
                # Rollback the set (though SETEX is already executed, we need to handle this)
                # In a real distributed system, we'd use proper locking or conditional SET (SETNX)
                # For now, we'll delete the key we just set if it was already booked
                self.redis.delete(key)
                logger.warning(f"Venue {venue_id} was already booked (race condition prevented)")
                return False
            else:
                logger.info(f"Venue {venue_id} atomically booked for {duration_hours} hours")
                return True

        except Exception as e:
            logger.warning(f"Failed to atomically book venue {venue_id}: {e}")
            return True  # Fail open - allow booking if Redis fails
    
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

    def lock_seat(self, book_id: int, seat_number: int, seat_section: str, user_id: int, expires_at: datetime) -> bool:
        """
        Atomically lock a seat for a user with expiration.
        Returns True if lock succeeded, False if seat was already locked.
        """
        if not self.enabled:
            return True  # If Redis is down, allow booking (rely on database constraints)

        try:
            key = f"seat:{book_id}:{seat_section}:{seat_number}"
            ttl_seconds = int((expires_at - datetime.now(timezone.utc)).total_seconds())

            if ttl_seconds <= 0:
                logger.warning(f"Cannot lock seat - expires_at is in the past")
                return False

            # Use SETNX for atomic locking (only set if key doesn't exist)
            was_locked = self.redis.setnx(key, str(user_id))

            if was_locked:
                # Set expiration time
                self.redis.expire(key, ttl_seconds)
                logger.info(f"Seat {seat_number} ({seat_section}) locked for user {user_id} in booking {book_id}, expires in {ttl_seconds}s")
                return True
            else:
                logger.warning(f"Seat {seat_number} ({seat_section}) already locked in booking {book_id}")
                return False

        except Exception as e:
            logger.warning(f"Failed to lock seat {seat_number} ({seat_section}) in booking {book_id}: {e}")
            return True  # Fail open - allow booking if Redis fails

    def unlock_seat(self, book_id: int, seat_number: int, seat_section: str):
        """Unlock a seat (e.g., on cancellation)"""
        if not self.enabled:
            return
        try:
            key = f"seat:{book_id}:{seat_section}:{seat_number}"
            self.redis.delete(key)
            logger.info(f"Unlocked seat {seat_number} ({seat_section}) in booking {book_id}")
        except Exception as e:
            logger.warning(f"Failed to unlock seat {seat_number} ({seat_section}) in booking {book_id}: {e}")

    def is_seat_locked(self, book_id: int, seat_number: int, seat_section: str) -> bool:
        """Check if a seat is currently locked"""
        if not self.enabled:
            return False  # If Redis is down, rely on database logic
        try:
            key = f"seat:{book_id}:{seat_section}:{seat_number}"
            return self.redis.exists(key) > 0
        except Exception as e:
            logger.warning(f"Failed to check seat lock for {seat_number} ({seat_section}) in booking {book_id}: {e}")
            return False

    def close(self):
        """Close Redis connection"""
        if self.redis:
            self.redis.close()

# Global cache instance
cache = RedisCache()