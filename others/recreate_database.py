"""
Recreate database with booking unique constraint
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.utility.database import Base, engine
from backend.models.user_data import User
from backend.models.venues_data import venues
from backend.models.book_venue import book_venue
from backend.models.participate_in_event import SeatBooking

def recreate_database():
    """Recreate all tables with unique constraint"""
    print("Recreating database with unique constraint...")
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    print("Database recreated successfully with unique constraint!")

if __name__ == "__main__":
    recreate_database()
