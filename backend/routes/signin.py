from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session
from backend.utility.database import get_db
from backend.schemas.signin_input import UserSignIn
from backend.models.user_data import User
from backend.auth.hash import hash_password
from backend.auth.auth import encode_token, set_cookie

router = APIRouter()

@router.post("/signin")
def signin(users: UserSignIn, response: Response, db: Session = Depends(get_db)):
    # Check if email already exists
    existing_email = db.query(User).filter(User.email == users.email).first()
    if existing_email:
        raise HTTPException(status_code=400, detail="Email already exists")

    # Check if username already exists
    existing_username = db.query(User).filter(User.username == users.username).first()
    if existing_username:
        raise HTTPException(status_code=400, detail="Username already exists")
    try:
        password = hash_password(users.hash_password)

        new_users = User(
            email=users.email,
            username=users.username,
            hash_password=password,
            role= "user"
        )
        db.add(new_users)
        db.commit()
        db.refresh(new_users)
        set_cookie(response, {"user_id": new_users.id , "role": new_users.role})

    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    return {"message": "Signin successful"}