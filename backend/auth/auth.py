import jwt
from fastapi import Response, Request, HTTPException, Depends
from sqlalchemy.orm import Session
import os
import secrets
import time
from backend.utility.database import get_db
from backend.models.user_data import User

exp = 3600
# Use environment variable or generate a secure random key
secret_key = os.getenv("SECRET_KEY") or secrets.token_urlsafe(32)
cookie_name = os.getenv("COOKIE_NAME", "auth_token")

def encode_token(payload: dict):
    payload["exp"] = int(time.time()) + exp
    return jwt.encode(payload, secret_key, algorithm="HS256")

def set_cookie(response: Response, payload: dict):
    response.set_cookie(
    key=cookie_name,
    value=encode_token(payload),
    max_age=exp,
    httponly=True,
    secure=True,  # Always use secure cookies (HTTPS only)
    samesite="strict",  # Strict same-site to prevent CSRF
)

def decode_token(request: Request):
    token = request.cookies.get(cookie_name)
    if not token:
        raise HTTPException(status_code=401, detail="Unauthorized")
    try:
        final_token = jwt.decode(token, secret_key, algorithms=["HS256"])
        return final_token
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="Token has expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="Invalid token")


def get_current_user(request: Request):
    return decode_token(request)

def get_authenticated_user(request: Request, db: Session = Depends(get_db)):
    """
    Dependency that verifies JWT token and checks if user exists in database.
    Returns the user_id if valid.
    Raises HTTPException if token is invalid or user doesn't exist.
    """
    token_data = decode_token(request)
    user_id = token_data.get("user_id")

    if not user_id:
        raise HTTPException(status_code=401, detail="Invalid token")

    # Check if user exists in database
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")

    return user_id
