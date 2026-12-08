from pydantic import BaseModel, Field
from typing import Optional

class UpdateEventInput(BaseModel):
    name_event: Optional[str] = Field(None, description="Event name")
    description: Optional[str] = Field(None, description="Event description")
    how_many_people: Optional[int] = Field(None, ge=1, description="Maximum number of attendees")
