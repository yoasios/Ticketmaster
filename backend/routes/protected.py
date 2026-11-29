from fastapi import APIRouter, Depends
from backend.auth.auth import get_authenticated_user

router = APIRouter()

@router.get("/protected")
def protected_route(user_id: int = Depends(get_authenticated_user)):
    return {"user_id": user_id, "message": "Access granted"}
