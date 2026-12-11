from pydantic import BaseModel, validator
from typing import Optional, Literal
from enum import Enum

class SeatSection(str, Enum):
    FRONT = "front"
    MIDDLE = "middle"
    BACK = "back"
    GENERAL = "general"

class SeatBookingInput(BaseModel):
    book_id: int
    seat_number: int
    seat_section: Literal["front", "middle", "back", "general"]
    seat_price: Optional[float] = None

    @validator('seat_number')
    def validate_seat_number(cls, v):
        if v <= 0:
            raise ValueError('Seat number must be greater than 0')
        return v

    @validator('seat_section')
    def validate_seat_section(cls, v):
        valid_sections = ["front", "middle", "back", "general"]
        if v not in valid_sections:
            raise ValueError(f'Seat section must be one of: {", ".join(valid_sections)}')
        return v

    @validator('seat_price')
    def validate_seat_price(cls, v):
        if v is not None and v <= 0:
            raise ValueError('Seat price must be greater than 0')
        return v