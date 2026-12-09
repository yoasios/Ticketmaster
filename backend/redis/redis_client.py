import redis
import json
import logging
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


def _seat_section_value(seat_section) -> str:
    """Normalize seat_section to its string value.

    Callers may pass the SeatSection enum (whose str() is 'SeatSection.MIDDLE')
    or a plain string ('middle'). Using the raw object in an f-string key
    produces a different Redis key and silently breaks lock/unlock matching.
    """
    return getattr(seat_section, "value", seat_section)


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
        """Delete keys matching pattern using SCAN (production-friendly)"""
        if not self.enabled:
            return
        try:
            # Use SCAN instead of KEYS to avoid blocking Redis
            cursor = '0'
            keys_to_delete = []
            
            while cursor != 0:
                cursor, keys = self.redis.scan(cursor=cursor, match=pattern, count=100)
                if keys:
                    keys_to_delete.extend(keys)
            
            if keys_to_delete:
                self.redis.delete(*keys_to_delete)
                logger.info(f"Deleted {len(keys_to_delete)} keys matching pattern: {pattern}")
                
        except Exception as e:
            logger.warning(f"Redis delete_pattern failed for {pattern}: {e}")

    def delete_venue_cache(self, venue_id: int):
        """Delete cache entries for a specific venue only (granular invalidation)"""
        if not self.enabled:
            return
        try:
            # Delete venue-specific cache keys using SCAN
            patterns = [
                f"venue:{venue_id}:*",
                f"venues:*venue_id:{venue_id}*"
            ]
            for pattern in patterns:
                cursor = '0'
                keys_to_delete = []
                
                while cursor != 0:
                    cursor, keys = self.redis.scan(cursor=cursor, match=pattern, count=100)
                    if keys:
                        keys_to_delete.extend(keys)
                
                if keys_to_delete:
                    self.redis.delete(*keys_to_delete)
            
            logger.info(f"Invalidated cache for venue {venue_id}")
        except Exception as e:
            logger.warning(f"Failed to invalidate cache for venue {venue_id}: {e}")

    def delete_booking_cache(self, booking_id: int):
        """Delete cache entries for a specific booking"""
        if not self.enabled:
            return
        try:
            patterns = [
                f"seat:{booking_id}:*",
                f"booking:{booking_id}:*"
            ]
            for pattern in patterns:
                cursor = '0'
                keys_to_delete = []
                
                while cursor != 0:
                    cursor, keys = self.redis.scan(cursor=cursor, match=pattern, count=100)
                    if keys:
                        keys_to_delete.extend(keys)
                
                if keys_to_delete:
                    self.redis.delete(*keys_to_delete)
            
            logger.info(f"Invalidated cache for booking {booking_id}")
        except Exception as e:
            logger.warning(f"Failed to invalidate cache for booking {booking_id}: {e}")
    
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

    def is_seat_lock_stale(self, book_id: int, seat_number: int, seat_section: str, max_age_seconds: int = 120) -> bool:
        """
        Check whether a seat lock is stale: it exists but was created longer ago
        than any booking transaction could take. Locks without a timestamp
        (legacy format) are treated as stale. Returns False if no lock exists.
        """
        if not self.enabled:
            return False
        try:
            key = f"seat:{book_id}:{_seat_section_value(seat_section)}:{seat_number}"
            value = self.redis.get(key)
            if value is None:
                return False
            try:
                ts = int(str(value).rsplit(":", 1)[1])
                age = datetime.now(timezone.utc).timestamp() - ts
                return age > max_age_seconds
            except (ValueError, IndexError):
                return True  # legacy/unparseable lock value -> treat as stale
        except Exception as e:
            logger.warning(f"Failed to check seat lock staleness: {e}")
            return False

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

    def try_book_venue_atomic(self, venue_id: int, event_end_time: datetime) -> bool:
        """
        Atomically check if venue is available and book it using Redis SET with EX option.
        Returns True if booking succeeded, False if venue was already booked.
        This prevents race conditions between check and set.
        
        Args:
            venue_id: The venue ID to book
            event_end_time: The calculated event end time (date + entry_time + duration)
                          Used to set correct TTL so lock expires when event actually ends
        """
        if not self.enabled:
            return False  # FAIL CLOSED - reject booking if Redis is down

        try:
            key = f"venue:{venue_id}:booked"
            ttl_seconds = int((event_end_time - datetime.now(timezone.utc)).total_seconds())

            if ttl_seconds <= 0:
                logger.warning(f"Cannot book venue - event_end_time is in the past")
                return False

            # Use SET with EX option for true atomicity (set+expire in one operation)
            # This is atomic and prevents the race condition between SETNX and EXPIRE
            was_locked = self.redis.set(key, "booked", ex=ttl_seconds, nx=True)

            if was_locked:
                logger.info(f"Venue {venue_id} atomically booked, expires in {ttl_seconds}s (at {event_end_time.isoformat()})")
                return True
            else:
                logger.warning(f"Venue {venue_id} was already booked")
                return False

        except Exception as e:
            logger.error(f"Failed to atomically book venue {venue_id}: {e}")
            return False  # FAIL CLOSED - reject booking if Redis fails
    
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
        
        Args:
            book_id: The booking ID
            seat_number: The seat number
            seat_section: The seat section (front/middle/back)
            user_id: The user ID who owns the lock (stored as value for ownership verification)
            expires_at: The event end time for TTL calculation
        """
        if not self.enabled:
            return False  # FAIL CLOSED - reject booking if Redis is down

        try:
            key = f"seat:{book_id}:{_seat_section_value(seat_section)}:{seat_number}"
            ttl_seconds = int((expires_at - datetime.now(timezone.utc)).total_seconds())

            if ttl_seconds <= 0:
                logger.warning(f"Cannot lock seat - expires_at is in the past")
                return False

            # Use SET with EX option for true atomicity (set+expire in one operation)
            # Store "user_id:unix_ts" so stale locks can be identified by age
            lock_value = f"{user_id}:{int(datetime.now(timezone.utc).timestamp())}"
            was_locked = self.redis.set(key, lock_value, ex=ttl_seconds, nx=True)

            if was_locked:
                logger.info(f"Seat {seat_number} ({seat_section}) locked for user {user_id} in booking {book_id}, expires in {ttl_seconds}s")
                return True
            else:
                logger.warning(f"Seat {seat_number} ({seat_section}) already locked in booking {book_id}")
                return False

        except Exception as e:
            logger.error(f"Failed to lock seat {seat_number} ({seat_section}) in booking {book_id}: {e}")
            return False  # FAIL CLOSED - reject booking if Redis fails

    def unlock_seat(self, book_id: int, seat_number: int, seat_section: str, user_id: int = None, retry_count: int = 3) -> bool:
        """
        Unlock a seat (e.g., on cancellation) with ownership verification and retry logic.
        
        Args:
            book_id: The booking ID
            seat_number: The seat number
            seat_section: The seat section
            user_id: The user ID who owns the lock (optional verification)
            retry_count: Number of retry attempts on failure
            
        Returns:
            True if unlock succeeded, False if failed
        """
        if not self.enabled:
            return True  # If Redis is down, consider it unlocked (database is source of truth)

        key = f"seat:{book_id}:{_seat_section_value(seat_section)}:{seat_number}"
        
        for attempt in range(retry_count):
            try:
                # Verify ownership if user_id provided
                # Lock value format is "user_id:unix_ts" (legacy values are plain user_id)
                if user_id is not None:
                    current_owner = self.redis.get(key)
                    if current_owner:
                        owner_id = str(current_owner).split(":", 1)[0]
                        if owner_id != str(user_id):
                            logger.warning(
                                f"Unlock failed: seat {seat_number} ({seat_section}) owned by user {owner_id}, "
                                f"not by requesting user {user_id}"
                            )
                            return False
                
                result = self.redis.delete(key)
                if result > 0:
                    logger.info(f"Unlocked seat {seat_number} ({seat_section}) in booking {book_id}")
                    return True
                else:
                    logger.warning(f"Seat {seat_number} ({seat_section}) was not locked (attempt {attempt + 1}/{retry_count})")
                    return True  # Key didn't exist, consider it unlocked
                    
            except Exception as e:
                if attempt < retry_count - 1:
                    logger.warning(f"Failed to unlock seat {seat_number} ({seat_section}) (attempt {attempt + 1}/{retry_count}): {e}")
                    import time
                    time.sleep(0.1 * (attempt + 1))  # Exponential backoff
                else:
                    logger.error(f"Failed to unlock seat {seat_number} ({seat_section}) after {retry_count} attempts: {e}")
                    return False
        
        return False

    def is_seat_locked(self, book_id: int, seat_number: int, seat_section: str) -> bool:
        """Check if a seat is currently locked"""
        if not self.enabled:
            return False  # If Redis is down, rely on database logic
        try:
            key = f"seat:{book_id}:{_seat_section_value(seat_section)}:{seat_number}"
            return self.redis.exists(key) > 0
        except Exception as e:
            logger.warning(f"Failed to check seat lock for {seat_number} ({seat_section}) in booking {book_id}: {e}")
            return False

    def check_and_cleanup_stale_locks(self, book_id: int, seat_numbers: list, seat_section: str):
        """
        Check for stale locks that don't correspond to actual database bookings.
        This is called when Redis locks may be out of sync with database state.
        """
        if not self.enabled:
            return False

        try:
            cleaned = 0
            for seat_number in seat_numbers:
                key = f"seat:{book_id}:{_seat_section_value(seat_section)}:{seat_number}"
                if self.redis.exists(key) > 0:
                    # Check if this lock is valid by verifying the booking
                    # This is a heuristic - in production, you'd want a more robust check
                    # For now, we'll just log it and let TTL handle expiration
                    logger.warning(f"Potential stale lock detected: seat {seat_number} ({seat_section}) in booking {book_id}")
            return cleaned > 0
        except Exception as e:
            logger.warning(f"Failed to check for stale locks: {e}")
            return False

    def force_unlock_seat(self, book_id: int, seat_number: int, seat_section: str):
        """
        Force unlock a seat (used for stale lock cleanup).
        This should only be called when you're certain the lock is stale.
        """
        if not self.enabled:
            return
        try:
            key = f"seat:{book_id}:{_seat_section_value(seat_section)}:{seat_number}"
            self.redis.delete(key)
            logger.warning(f"Force unlocked seat {seat_number} ({seat_section}) in booking {book_id}")
        except Exception as e:
            logger.warning(f"Failed to force unlock seat {seat_number} ({seat_section}) in booking {book_id}: {e}")

    def close(self):
        """Close Redis connection"""
        if self.redis:
            self.redis.close()

# Global cache instance
cache = RedisCache()