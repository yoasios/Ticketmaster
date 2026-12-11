from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, UniqueConstraint, CheckConstraint
from backend.utility.database import Base
from datetime import datetime, timezone

SEAT_SECTION_MIN_CAPACITY = 55
SEAT_SECTION_FIELDS = ("front_seats", "middle_seats", "back_seats")


def validate_seat_breakdown(max_capacity, front_seats, middle_seats, back_seats):
    counts = (front_seats, middle_seats, back_seats)

    if max_capacity >= SEAT_SECTION_MIN_CAPACITY:
        if any(count is None for count in counts):
            raise ValueError(
                "Venues with 55+ capacity must specify front, middle, and back seat counts"
            )
        if sum(counts) != max_capacity:
            raise ValueError(
                f"Seat counts must sum to max capacity ({max_capacity})"
            )
    elif any(count is not None for count in counts):
        raise ValueError("Seat sections are only available for venues with 55+ capacity")


def venue_has_seat_sections(venue):
    return venue.max_capacity >= SEAT_SECTION_MIN_CAPACITY and all(
        getattr(venue, field) is not None for field in SEAT_SECTION_FIELDS
    )


class venues(Base):
    __tablename__ = "venues"
    
    __table_args__ = (
        UniqueConstraint('user_id', 'name', name='uq_user_venue_name'),
        # Note: CHECK constraints are supported in PostgreSQL but have limited support in SQLite
        # For production with PostgreSQL, uncomment the following constraint:
        # CheckConstraint('max_capacity >= 55 OR (front_seats IS NULL AND middle_seats IS NULL AND back_seats IS NULL)', name='check_seat_breakdown'),
    )

    venue_id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    description = Column(String)
    location = Column(String)
    price_per_hour = Column(Integer)
    category = Column(String, nullable=True)
    status = Column(String, default="active")  # active, inactive, booked
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    user_id = Column(Integer, ForeignKey("user.id"), nullable=False)
    max_capacity = Column(Integer, nullable=False)
    front_seats = Column(Integer, nullable=True)
    middle_seats = Column(Integer, nullable=True)
    back_seats = Column(Integer, nullable=True)
    version = Column(Integer, default=1, nullable=False)  # Optimistic locking version