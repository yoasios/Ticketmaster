from sqlalchemy import Column, Integer, String, DateTime
from backend.utility.database import Base
from datetime import datetime, timezone
    
class User(Base):
    __tablename__ = "user"
    
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, index=True)
    email = Column(String, unique=True, index=True)
    hash_password = Column(String)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))