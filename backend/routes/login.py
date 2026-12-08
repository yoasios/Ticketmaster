from fastapi import APIRouter, Depends, HTTPException, Response, Request
from sqlalchemy.orm import Session
from backend.utility.database import get_db
from backend.schemas.login_input import UserLogin
from backend.models.user_data import User
from backend.auth.hash import verify_password
from backend.auth.auth import encode_token, set_cookie
from backend.security.rate_limiter import rate_limiter, get_client_ip

router = APIRouter()

@router.post("/login")
def login(users: UserLogin, response: Response, request: Request, db: Session = Depends(get_db)):
    # Rate limiting by IP
    client_ip = get_client_ip(request)
    if not rate_limiter.is_allowed(f"login:{client_ip}"):
        raise HTTPException(status_code=429, detail="Too many login attempts. Please try again later.")

    user = db.query(User).filter(User.email == users.email).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if verify_password(users.hash_password, user.hash_password):
        set_cookie(response, {"user_id": user.id})
        return {"message": "Login successful"}
    else:
        raise HTTPException(status_code=401, detail="Invalid credentials")


    


    