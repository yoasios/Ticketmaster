from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import relationship
from backend.utility.database import Base
from datetime import datetime, timezone

class book_venue(Base):
    __tablename__ = "book_venue"
    __table_args__ = (
        UniqueConstraint('venue_id', 'user_id', 'date', name='unique_booking_per_user_venue_date'),
    )

    book_id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("user.id"), nullable=False)
    venue_id = Column(Integer, ForeignKey("venues.venue_id"), nullable=False)
    name_event = Column(String, nullable=False)
    description = Column(String, nullable=True)
    date = Column(DateTime, nullable=False)
    entry_time = Column(DateTime, nullable=False)
    how_long = Column(Integer, nullable=False)  # duration in hours
    how_many_people = Column(Integer, nullable=True)
    total_price = Column(Float, nullable=False)
    status = Column(String, default="confirmed")  # confirmed, cancelled, completed
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    
    # Section pricing fields (optional, for 55+ capacity venues)
    front_seat_price = Column(Float, nullable=True)
    middle_seat_price = Column(Float, nullable=True)
    back_seat_price = Column(Float, nullable=True)
    # Flat per-seat price (optional, for venues without seat sections)
    seat_price = Column(Float, nullable=True)
