from fastapi import APIRouter, Request, HTTPException
from backend.auth.auth import decode_token

router = APIRouter()

@router.get("/protected")
def protected_route(request: Request):
    try:
        user_id = decode_token(request)
        return {"user_id": user_id, "message": "Access granted"}
    except HTTPException:
        raise
