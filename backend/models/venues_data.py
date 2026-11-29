from sqlalchemy import Column, Integer, String, DateTime, ForeignKey, UniqueConstraint
from backend.utility.database import Base
from datetime import datetime, timezone

class venues(Base):
    __tablename__ = "venues"
    
    __table_args__ = (
        UniqueConstraint('user_id', 'name', name='uq_user_venue_name'),
    )

    venue_id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True)
    description = Column(String)
    location = Column(String)
    price_per_hour = Column(Integer)
    category = Column(String, nullable=True)
    status = Column(String, default="active")  # active, inactive, booked
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    max_capacity = Column(Integer, nullable=False)
    front_seats = Column(Integer, nullable=True)
    middle_seats = Column(Integer, nullable=True)
    back_seats = Column(Integer, nullable=True)