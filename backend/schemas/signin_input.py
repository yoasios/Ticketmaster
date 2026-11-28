from pydantic import BaseModel

class UserSignIn(BaseModel):
    username: str
    email: str
    hash_password: str
