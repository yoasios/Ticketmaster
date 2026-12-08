"""
Setup test user with old account for testing
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.utility.database import SessionLocal
from backend.models.user_data import User
from backend.auth.hash import hash_password
from datetime import datetime, timedelta, timezone

def setup_test_user():
    """Create or update test user with old account"""
    db = SessionLocal()
    try:
        # Check if user exists
        user = db.query(User).filter(User.email == "zx@gmail.com").first()
        
        if user:
            # Update account age to 30 days old
            user.created_at = datetime.now(timezone.utc) - timedelta(days=30)
            # Update password to properly hashed version
            user.hash_password = hash_password("test123")
            # Set username if missing
            if not user.username:
                user.username = "zx_user"
            db.commit()
            print(f"Updated zx@gmail.com account to 30 days old with proper password hash")
        else:
            # Create new user with old account and proper password hash
            new_user = User(
                email="zx@gmail.com",
                username="zx_user",
                hash_password=hash_password("test123"),
                created_at=datetime.now(timezone.utc) - timedelta(days=30)
            )
            db.add(new_user)
            db.commit()
            print(f"Created zx@gmail.com with 30 day old account and proper password hash")
        
        print("Test user setup complete!")
        print("Username: zx@gmail.com")
        print("Password: test123")
    except Exception as e:
        print(f"Error: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    setup_test_user()
