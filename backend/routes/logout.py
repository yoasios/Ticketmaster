from fastapi import APIRouter, Response
from backend.auth.auth import cookie_name

router = APIRouter()

@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(cookie_name)
    return {"message": "Logged out successfully"}
