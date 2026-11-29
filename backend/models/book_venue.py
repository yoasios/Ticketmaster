from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, Boolean, UniqueConstraint
from backend.utility.database import Base
from datetime import datetime, timezone

class book_venue(Base):
    __tablename__ = "book_venue"
    
    __table_args__ = (
        UniqueConstraint('venue_id', 'user_id', 'date', name='uq_venue_user_date'),
    )

    book_id = Column(Integer, primary_key=True, index=True)
    venue_id = Column(Integer, ForeignKey("venues.venue_id"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    how_long = Column(Integer, nullable=False)  # Duration in hours
    how_many_people = Column(Integer, nullable=True)  # Optional attendee limit
    total_price = Column(Integer, nullable=False)  # Calculated as venue.price_per_hour * how_long
    date = Column(DateTime, nullable=False)  # Booking date
    name_event = Column(String, nullable=False)
    description = Column(String, nullable=False)
    entry_time = Column(DateTime, nullable=False)  # Expected arrival time
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    status = Column(String, default="confirmed")  # confirmed, cancelled, completed