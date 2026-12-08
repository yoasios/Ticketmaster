"""
Test Helper Functions
Utilities for manipulating test data
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import create_engine, text
from datetime import datetime, timedelta
from backend.utility.database import DATABASE_URL
import redis

def set_user_account_age(email: str, days_old: int = 10):
    """
    Set a user's account age by updating their created_at timestamp
    This allows test users to bypass the 5-day account age validation
    """
    engine = create_engine(DATABASE_URL)
    
    with engine.connect() as conn:
        # Check if user exists first
        user_check = conn.execute(
            text("SELECT id FROM user WHERE email = :email"),
            {"email": email}
        ).fetchone()
        
        if not user_check:
            # User doesn't exist, skip
            return
        
        # Calculate old timestamp with timezone awareness (UTC)
        old_timestamp = datetime.now() - timedelta(days=days_old)
        
        # Update the user's created_at - store as naive datetime (SQLite default)
        # The booking code will handle timezone conversion
        conn.execute(
            text("UPDATE user SET created_at = :old_timestamp WHERE email = :email"),
            {"old_timestamp": old_timestamp, "email": email}
        )
        conn.commit()

def check_redis_booking_key(venue_id: int) -> tuple[bool, int]:
    """
    Check if a venue booking key exists in Redis and get its TTL
    Returns (key_exists, ttl_seconds)
    If key doesn't exist, returns (False, 0)
    """
    try:
        redis_client = redis.Redis(
            host="localhost",
            port=6379,
            decode_responses=True,
            socket_connect_timeout=2,
            socket_timeout=2
        )
        key = f"venue:{venue_id}:booked"
        key_exists = redis_client.exists(key) > 0
        
        if key_exists:
            ttl = redis_client.ttl(key)
            return (True, ttl)
        else:
            return (False, 0)
    except Exception:
        # Redis not available or error
        return (False, 0)

def clear_redis_booking_key(venue_id: int) -> bool:
    """
    Manually clear a venue booking key from Redis
    Returns True if successful, False otherwise
    """
    try:
        redis_client = redis.Redis(
            host="localhost",
            port=6379,
            decode_responses=True,
            socket_connect_timeout=2,
            socket_timeout=2
        )
        key = f"venue:{venue_id}:booked"
        redis_client.delete(key)
        return True
    except Exception:
        return False
