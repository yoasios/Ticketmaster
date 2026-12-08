from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_
from backend.utility.database import get_db
from backend.models.book_venue import book_venue as BookingModel
from backend.models.venues_data import venues as VenuesModel
from backend.models.user_data import User
from backend.auth.auth import get_authenticated_user
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)

# Fixed: Added is_upcoming field to all endpoints

router = APIRouter()

@router.get("/explore_events")
def explore_events(db: Session = Depends(get_db), user_id: int = Depends(get_authenticated_user)):
    """
    Explore events (venues booked by other users)
    - Shows confirmed bookings from other users
    - Excludes user's own bookings
    - Shows venue details, event info, and booking date
    """
    try:
        # Get all confirmed bookings from other users
        # Filter out current user's bookings
        events = db.query(BookingModel, VenuesModel, User).join(
            VenuesModel, BookingModel.venue_id == VenuesModel.venue_id
        ).join(
            User, BookingModel.user_id == User.id
        ).filter(
            and_(
                BookingModel.status == "confirmed",
                BookingModel.user_id != user_id,  # Exclude own bookings
                VenuesModel.status == "active"  # Only active venues
            )
        ).order_by(BookingModel.date.desc()).all()

        events_list = []
        for booking, venue, user in events:
            # Calculate if event is upcoming or past
            event_date = booking.date.date()
            today = datetime.now().date()
            is_upcoming = event_date >= today
            
            events_list.append({
                "event_id": booking.book_id,
                "venue_id": venue.venue_id,
                "venue_name": venue.name,
                "venue_location": venue.location,
                "venue_category": venue.category,
                "venue_capacity": venue.max_capacity,
                "venue_price_per_hour": venue.price_per_hour,
                "event_name": booking.name_event,
                "event_description": booking.description,
                "event_date": booking.date.strftime("%Y-%m-%d"),
                "entry_time": booking.entry_time.strftime("%Y-%m-%d %H:%M:%S"),
                "duration_hours": booking.how_long,
                "total_price": booking.total_price,
                "host_name": user.username,
                "host_id": user.id,
                "is_upcoming": is_upcoming,
                "status": booking.status
            })

        logger.info(f"Retrieved {len(events_list)} events for user {user_id}")
        return {
            "events": events_list,
            "total": len(events_list)
        }
    except Exception as e:
        logger.error(f"Failed to retrieve events: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to retrieve events: {str(e)}")

@router.get("/explore_events/upcoming")
def explore_upcoming_events(db: Session = Depends(get_db), user_id: int = Depends(get_authenticated_user)):
    """
    Get only upcoming events (events today or in the future)
    """
    try:
        today = datetime.now().date()

        events = db.query(BookingModel, VenuesModel, User).join(
            VenuesModel, BookingModel.venue_id == VenuesModel.venue_id
        ).join(
            User, BookingModel.user_id == User.id
        ).filter(
            and_(
                BookingModel.status == "confirmed",
                BookingModel.user_id != user_id,
                VenuesModel.status == "active",
                BookingModel.date >= today  # Only upcoming events
            )
        ).order_by(BookingModel.date.asc()).all()

        events_list = []
        for booking, venue, user in events:
            # Calculate if event is upcoming or past
            event_date = booking.date.date()
            today = datetime.now().date()
            is_upcoming = event_date >= today

            events_list.append({
                "event_id": booking.book_id,
                "venue_id": venue.venue_id,
                "venue_name": venue.name,
                "venue_location": venue.location,
                "venue_category": venue.category,
                "venue_capacity": venue.max_capacity,
                "venue_price_per_hour": venue.price_per_hour,
                "event_name": booking.name_event,
                "event_description": booking.description,
                "event_date": booking.date.strftime("%Y-%m-%d"),
                "entry_time": booking.entry_time.strftime("%Y-%m-%d %H:%M:%S"),
                "duration_hours": booking.how_long,
                "total_price": booking.total_price,
                "host_name": user.username,
                "host_id": user.id,
                "is_upcoming": is_upcoming,
                "status": booking.status
            })

        logger.info(f"Retrieved {len(events_list)} upcoming events for user {user_id}")
        return {
            "events": events_list,
            "total": len(events_list)
        }
    except Exception as e:
        logger.error(f"Failed to retrieve upcoming events: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to retrieve upcoming events: {str(e)}")

@router.get("/explore_events/past")
def explore_past_events(db: Session = Depends(get_db), user_id: int = Depends(get_authenticated_user)):
    """
    Get only past events (events that already happened)
    """
    try:
        today = datetime.now().date()

        events = db.query(BookingModel, VenuesModel, User).join(
            VenuesModel, BookingModel.venue_id == VenuesModel.venue_id
        ).join(
            User, BookingModel.user_id == User.id
        ).filter(
            and_(
                BookingModel.status == "confirmed",
                BookingModel.user_id != user_id,
                VenuesModel.status == "active",
                BookingModel.date < today  # Only past events
            )
        ).order_by(BookingModel.date.desc()).all()

        events_list = []
        for booking, venue, user in events:
            # Calculate if event is upcoming or past
            event_date = booking.date.date()
            today = datetime.now().date()
            is_upcoming = event_date >= today

            events_list.append({
                "event_id": booking.book_id,
                "venue_id": venue.venue_id,
                "venue_name": venue.name,
                "venue_location": venue.location,
                "venue_category": venue.category,
                "venue_capacity": venue.max_capacity,
                "venue_price_per_hour": venue.price_per_hour,
                "event_name": booking.name_event,
                "event_description": booking.description,
                "event_date": booking.date.strftime("%Y-%m-%d"),
                "entry_time": booking.entry_time.strftime("%Y-%m-%d %H:%M:%S"),
                "duration_hours": booking.how_long,
                "total_price": booking.total_price,
                "host_name": user.username,
                "host_id": user.id,
                "is_upcoming": is_upcoming,
                "status": booking.status
            })

        logger.info(f"Retrieved {len(events_list)} past events for user {user_id}")
        return {
            "events": events_list,
            "total": len(events_list)
        }
    except Exception as e:
        logger.error(f"Failed to retrieve past events: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Failed to retrieve past events: {str(e)}")
