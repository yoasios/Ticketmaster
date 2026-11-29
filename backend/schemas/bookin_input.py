from pydantic import BaseModel, validator
from typing import Optional
from datetime import datetime

class BookingInput(BaseModel):
    venue_id: int
    how_long: int  # Duration in hours
    how_many_people: Optional[int] = None  # Optional attendee limit
    date: str  # ISO format date string
    name_event: str
    description: str
    entry_time: str  # ISO format datetime string

    @validator('how_long')
    def validate_duration(cls, v):
        if v <= 0:
            raise ValueError('Duration must be greater than 0 hours')
        if v > 720:  # 30 days
            raise ValueError('Duration cannot exceed 720 hours (30 days)')
        return v

    @validator('how_many_people')
    def validate_attendees(cls, v):
        if v is not None and v <= 0:
            raise ValueError('Attendee limit must be greater than 0')
        return v

    @validator('date')
    def validate_date(cls, v):
        try:
            booking_date = datetime.fromisoformat(v)
            if booking_date < datetime.now():
                raise ValueError('Booking date cannot be in the past')
            return v
        except ValueError:
            raise ValueError('Invalid date format. Use ISO format (YYYY-MM-DD)')

    @validator('entry_time')
    def validate_entry_time(cls, v):
        try:
            entry_time = datetime.fromisoformat(v)
            # Only check if the date is in the past, not the time
            entry_date = entry_time.date()
            today = datetime.now().date()
            if entry_date < today:
                raise ValueError('Entry time cannot be in the past')
            return v
        except ValueError:
            raise ValueError('Invalid datetime format. Use ISO format (YYYY-MM-DD HH:MM:SS)')