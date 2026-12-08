from pydantic import BaseModel, validator
from typing import Literal, Optional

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

    @validator('front_seats', 'middle_seats', 'back_seats')
    def validate_seats_required_for_large_venues(cls, v, values):
        max_capacity = values.get('max_capacity')
        if max_capacity and max_capacity >= 55:
            # For large venues, breakdown is required
            if v is None:
                raise ValueError('For venues with 55+ capacity, you must provide front, middle, and back seat breakdown')
        return v

    @validator('back_seats')
    def validate_total_capacity(cls, v, values):
        max_capacity = values.get('max_capacity')
        front_seats = values.get('front_seats')
        middle_seats = values.get('middle_seats')

        # If any breakdown is provided, all must be provided and must sum to total
        if any([front_seats is not None, middle_seats is not None, v is not None]):
            if None in [front_seats, middle_seats, v]:
                raise ValueError('If providing seat breakdown, you must specify front, middle, and back seats')

            total_breakdown = front_seats + middle_seats + v
            if total_breakdown != max_capacity:
                raise ValueError(f'Total capacity ({max_capacity}) must equal sum of front ({front_seats}) + middle ({middle_seats}) + back ({v}) seats = {total_breakdown}')

        return v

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

    @validator('front_seats', 'middle_seats', 'back_seats')
    def validate_seats_required_for_large_venues(cls, v, values):
        max_capacity = values.get('max_capacity')
        if max_capacity and max_capacity >= 55:
            # For large venues, breakdown is required
            if v is None:
                raise ValueError('For venues with 55+ capacity, you must provide front, middle, and back seat breakdown')
        return v

    @validator('back_seats')
    def validate_total_capacity(cls, v, values):
        max_capacity = values.get('max_capacity')
        front_seats = values.get('front_seats')
        middle_seats = values.get('middle_seats')

        # If any breakdown is provided, all must be provided and must sum to total
        if any([front_seats is not None, middle_seats is not None, v is not None]):
            if None in [front_seats, middle_seats, v]:
                raise ValueError('If providing seat breakdown, you must specify front, middle, and back seats')

            total_breakdown = front_seats + middle_seats + v
            if total_breakdown != max_capacity:
                raise ValueError(f'Total capacity ({max_capacity}) must equal sum of front ({front_seats}) + middle ({middle_seats}) + back ({v}) seats = {total_breakdown}')

        return v