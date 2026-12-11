from pydantic import BaseModel, validator, model_validator
from typing import Literal, Optional
from backend.models.venues_data import (
    SEAT_SECTION_FIELDS,
    validate_seat_breakdown,
)

# Valid categories
VALID_CATEGORIES = [
    "Music & Concerts",
    "Comedy & Entertainment",
    "Knowledge & Learning",
    "Business & Networking",
    "Social & Cultural Events",
    "Others"
]

class venues(BaseModel):
    name: str
    description: str
    location: str
    price_per_hour: int
    category: Optional[Literal[
        "Music & Concerts",
        "Comedy & Entertainment",
        "Knowledge & Learning",
        "Business & Networking",
        "Social & Cultural Events",
        "Others"
    ]] = None
    status: Literal["active", "inactive"] = "active"  # Only allow active/inactive on creation
    max_capacity: int
    front_seats: Optional[int] = None
    middle_seats: Optional[int] = None
    back_seats: Optional[int] = None

    @validator('name')
    def validate_name(cls, v):
        if not v or not v.strip():
            raise ValueError('Venue name cannot be empty')
        return v.strip()

    @validator('category')
    def validate_category(cls, v):
        if v is not None and v not in VALID_CATEGORIES:
            raise ValueError(f'Categpory must be one of: {", ".join(VALID_CATEGORIES)}')
        return v

    @validator('max_capacity')
    def validate_max_capacity(cls, v):
        if v <= 0:
            raise ValueError('Max capacity must be greater than 0')
        return v

    @validator('front_seats', 'middle_seats', 'back_seats')
    def validate_seats(cls, v):
        if v is not None and v < 0:
            raise ValueError('Seat values must be non-negative')
        return v

    @model_validator(mode="after")
    def validate_seat_breakdown(self):
        validate_seat_breakdown(
            self.max_capacity,
            self.front_seats,
            self.middle_seats,
            self.back_seats,
        )
        return self

class VenueUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    location: Optional[str] = None
    price_per_hour: Optional[int] = None
    category: Optional[Literal[
        "Music & Concerts",
        "Comedy & Entertainment",
        "Knowledge & Learning",
        "Business & Networking",
        "Social & Cultural Events",
        "Others"
    ]] = None
    status: Optional[Literal["active", "inactive"]] = None  # 'booked' is managed by booking system
    max_capacity: Optional[int] = None
    front_seats: Optional[int] = None
    middle_seats: Optional[int] = None
    back_seats: Optional[int] = None

    @validator('category')
    def validate_category(cls, v):
        if v is not None and v not in VALID_CATEGORIES:
            raise ValueError(f'Category must be one of: {", ".join(VALID_CATEGORIES)}')
        return v

    @validator('status')
    def validate_status(cls, v):
        if v is not None and v not in ["active", "inactive"]:
            raise ValueError('Status must be "active" or "inactive". "booked" status is managed automatically by the booking system.')
        return v

    @validator('max_capacity')
    def validate_max_capacity(cls, v):
        if v is not None and v <= 0:
            raise ValueError('Max capacity must be greater than 0')
        return v

    @validator('front_seats', 'middle_seats', 'back_seats')
    def validate_seats(cls, v):
        if v is not None and v < 0:
            raise ValueError('Seat values must be non-negative')
        return v

    @model_validator(mode="after")
    def validate_complete_seat_breakdown(self):
        if self.max_capacity is not None and all(
            getattr(self, field) is not None for field in SEAT_SECTION_FIELDS
        ):
            validate_seat_breakdown(
                self.max_capacity,
                self.front_seats,
                self.middle_seats,
                self.back_seats,
            )
        return self