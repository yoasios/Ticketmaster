from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, UniqueConstraint, Enum as SQLEnum
from sqlalchemy.orm import relationship
from backend.utility.database import Base
from datetime import datetime, timezone
import enum

class SeatSection(str, enum.Enum):
    FRONT = "front"
    MIDDLE = "middle"
    BACK = "back"
    GENERAL = "general"  # single-section seating for venues under 55 capacity

class SeatBookingStatus(str, enum.Enum):
    BOOKED = "booked"
    CANCELLED = "cancelled"

class SeatBooking(Base):
    __tablename__ = "seat_bookings"
    __table_args__ = (
        UniqueConstraint('book_id', 'seat_number', 'seat_section', name='unique_seat_per_booking'),
    )

    participant_id = Column(Integer, primary_key=True, index=True)
    book_id = Column(Integer, ForeignKey("book_venue.book_id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("user.id"), nullable=False)
    venue_id = Column(Integer, ForeignKey("venues.venue_id"), nullable=False)
    seat_number = Column(Integer, nullable=False)
    seat_section = Column(SQLEnum(SeatSection), nullable=False)
    seat_price = Column(Float, nullable=True)
    status = Column(String, default="booked")
    booked_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    expires_at = Column(DateTime, nullable=True)