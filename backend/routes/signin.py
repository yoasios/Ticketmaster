from fastapi import APIRouter, Depends, HTTPException, Response, Request
from sqlalchemy.orm import Session
from backend.utility.database import get_db
from backend.schemas.signin_input import UserSignIn
from backend.models.user_data import User
from backend.auth.hash import hash_password
from backend.auth.auth import encode_token, set_cookie
from backend.security.input_sanitizer import sanitizer
from backend.security.rate_limiter import rate_limit, get_client_ip

router = APIRouter()

@router.post("/signin")
@rate_limit(get_client_ip, max_requests=3, window_seconds=60)
def signin(users: UserSignIn, response: Response, request: Request, db: Session = Depends(get_db)):

    # Sanitize inputs
    try:
        email = sanitizer.sanitize_email(users.email)
        username = sanitizer.sanitize_string(users.username)
    except ValueError as e:
        raise HTTPException(400, str(e))

    # Check if email already exists
    existing_email = db.query(User).filter(User.email == email).first()
    if existing_email:
        raise HTTPException(400, "Email already exists")

    # Check if username already exists
    existing_username = db.query(User).filter(User.username == username).first()
    if existing_username:
        raise HTTPException(400, "Username already exists")

    try:
        password = hash_password(users.hash_password)

        new_users = User(
            email=email,
            username=username,
            hash_password=password
        )
        db.add(new_users)
        db.commit()
        db.refresh(new_users)
        set_cookie(response, {"user_id": new_users.id})

    except Exception as e:
        raise HTTPException(400, str(e))

    return {"message": "Signin successful"}
