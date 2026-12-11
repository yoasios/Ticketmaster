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
    # Section pricing (optional, for venues with seat breakdown)
    front_seat_price: Optional[int] = None
    middle_seat_price: Optional[int] = None
    back_seat_price: Optional[int] = None
    # Flat per-seat price (optional, for venues WITHOUT seat sections)
    seat_price: Optional[float] = None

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
        except (ValueError, TypeError):
            raise ValueError('Invalid date format. Use ISO format (YYYY-MM-DD)')
        # Compare like-with-like: aware inputs need an aware "now"
        now = datetime.now(booking_date.tzinfo) if booking_date.tzinfo else datetime.now()
        if booking_date < now:
            raise ValueError('Booking date cannot be in the past')
        return v

    @validator('entry_time')
    def validate_entry_time(cls, v, values):
        try:
            entry_time = datetime.fromisoformat(v)
            entry_date = entry_time.date()
            today = datetime.now().date()

            if entry_date < today:
                raise ValueError('Entry time cannot be in the past')

            # Validate that entry_time date matches booking_date
            if 'date' in values:
                booking_date = datetime.fromisoformat(values['date']).date()
                if entry_date != booking_date:
                    raise ValueError(f'Entry time date ({entry_date}) must match booking date ({booking_date})')

            return v
        except ValueError as e:
            if 'date' in str(e):
                raise
            raise ValueError('Invalid datetime format. Use ISO format (YYYY-MM-DD HH:MM:SS)')

    @validator('front_seat_price', 'middle_seat_price', 'back_seat_price')
    def validate_section_prices(cls, v):
        if v is not None and v <= 0:
            raise ValueError('Section prices must be greater than 0')
        return v

    @validator('seat_price')
    def validate_seat_price(cls, v):
        if v is not None and v <= 0:
            raise ValueError('Seat price must be greater than 0')
        return v