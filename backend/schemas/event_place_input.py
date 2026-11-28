from pydantic import BaseModel

class EventInput(BaseModel):
    name: str
    description: str
    location: str
    price: int
    category: str = None
    status: str = "active"