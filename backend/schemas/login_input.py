from pydantic import BaseModel

class UserLogin(BaseModel):
    email: str
    hash_password: str
