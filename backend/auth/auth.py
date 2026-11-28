import jwt
from fastapi import Response, Request, HTTPException
import os
from dotenv import load_dotenv
import time

load_dotenv()

exp = 3600
secret_key = os.getenv("SECRET_KEY", "your-secret-key")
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
    secure=False,  # Set to False for HTTP (development), True for HTTPS (production)
    samesite="lax",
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
