from sqlalchemy import Column, Integer, String
from backend.utility.database import Base

class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String, index=True)
    email = Column(String, unique=True, index=True)
    hash_password = Column(String)
    role = Column(String, default="user")