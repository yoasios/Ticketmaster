from fastapi import APIRouter, Depends, HTTPException, Response, Request
from sqlalchemy.orm import Session
from backend.utility.database import get_db
from backend.schemas.event_place_input import EventInput
from backend.models.user_data import User
from backend.models.events import Event
from backend.auth.auth import decode_token, encode_token, set_cookie, cookie_name

router = APIRouter()

@router.post("/add_event")
def add_event(event_data: EventInput, request: Request, response: Response, db: Session = Depends(get_db)):
    # Verify JWT token
    try:
        token_data = decode_token(request)
        user_id = token_data.get("user_id")
        if not user_id:
            raise HTTPException(status_code=401, detail="Invalid token")
    except HTTPException:
        raise

    # Check if user exists
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    # Check if location already exists
    existing_location = db.query(Event).filter(Event.location == event_data.location).first()
    if existing_location:
        # If location exists, check if it's owned by the same user
        if existing_location.user_id == user_id:
            raise HTTPException(status_code=400, detail="You already own an event at this location")
        else:
            raise HTTPException(status_code=400, detail="This location is already owned by another user")

    # Create new event
    try:
        new_event = Event(
            name=event_data.name,
            description=event_data.description,
            location=event_data.location,
            price=event_data.price,
            category=event_data.category,
            status=event_data.status,
            user_id=user_id
        )
        db.add(new_event)
        db.commit()
        db.refresh(new_event)

        # Create JWT/cookie containing the event location the user owns
        set_cookie(response, {
            "user_id": user_id,
            "role": user.role,
            "event_location": new_event.location
        })

        return {
            "message": "Event added successfully",
            "event_id": new_event.event_id,
            "location": new_event.location
        }
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=500, detail="Failed to add event")