import os
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from dotenv import load_dotenv
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from . import models
from .database import get_db

load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    raise RuntimeError("SECRET_KEY is not set. Add it to the .env file (see .env.example).")
ALGORITHM = "HS256"
TOKEN_MINUTES = 60

bearer = HTTPBearer()


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    data = password.encode()
    # bcrypt raises an error above 72 bytes; no saved password can be that long
    if len(data) > 72:
        return False
    try:
        return bcrypt.checkpw(data, hashed.encode())
    except ValueError:  # the saved text is not a bcrypt hash
        return False


# Checked when the email is unknown, so both cases take the same time
UNKNOWN_USER_HASH = hash_password("no account has this password")


def create_token(customer: models.Customer) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=TOKEN_MINUTES)
    payload = {
        "sub": str(customer.customer_id),
        "role": customer.role,
        "ver": customer.token_version,
        "exp": expire,
    }
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def get_current_customer(
    creds: HTTPAuthorizationCredentials = Depends(bearer),
    db: Session = Depends(get_db),
):
    try:
        payload = jwt.decode(creds.credentials, SECRET_KEY, algorithms=[ALGORITHM])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=401, detail="token expired")
    except jwt.InvalidTokenError:
        raise HTTPException(status_code=401, detail="invalid token")

    customer = db.query(models.Customer).filter(
        models.Customer.customer_id == int(payload["sub"])
    ).first()
    if customer is None:
        raise HTTPException(status_code=401, detail="user not found")
    if payload.get("ver", 0) != customer.token_version:
        raise HTTPException(status_code=401, detail="logged out")
    return customer


def require_admin(current: models.Customer = Depends(get_current_customer)):
    if current.role != "admin":
        raise HTTPException(status_code=403, detail="Admin only")
    return current
