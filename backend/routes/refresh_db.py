from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from backend.utility.database import get_db
from backend.models.user_data import User
from backend.models.venues_data import venues
from backend.models.book_venue import book_venue
import logging

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/refresh_db")
def refresh_all_tables(db: Session = Depends(get_db)):
    """
    Refresh all records in all database tables from the database.
    This is useful for ensuring all ORM instances have up-to-date data.
    """
    try:
        # Refresh all user records
        users = db.query(User).all()
        for user in users:
            db.refresh(user)
        user_count = len(users)

        # Refresh all venue records
        venues_list = db.query(venues).all()
        for venue in venues_list:
            db.refresh(venue)
        venue_count = len(venues_list)

        # Refresh all booking records
        bookings = db.query(book_venue).all()
        for booking in bookings:
            db.refresh(booking)
        booking_count = len(bookings)

        logger.info(f"Database refresh completed: {user_count} users, {venue_count} venues, {booking_count} bookings")

        return {
            "message": "Database refresh completed successfully",
            "refreshed": {
                "users": user_count,
                "venues": venue_count,
                "bookings": booking_count,
                "total": user_count + venue_count + booking_count
            }
        }
    except Exception as e:
        logger.error(f"Failed to refresh database: {str(e)}")
        raise Exception(f"Failed to refresh database: {str(e)}")
