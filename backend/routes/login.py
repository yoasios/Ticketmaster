from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session
from backend.utility.database import get_db
from backend.schemas.login_input import UserLogin
from backend.models.user_data import User
from backend.auth.hash import verify_password
from backend.auth.auth import encode_token, set_cookie

router = APIRouter()

@router.post("/login")
def login(users: UserLogin, response: Response, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == users.email).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    if verify_password(users.hash_password, user.hash_password):
        set_cookie(response, {"user_id": user.id, "role": user.role})
        return {"message": "Login successful"}
    else:
        raise HTTPException(status_code=401, detail="Invalid credentials")


    


    