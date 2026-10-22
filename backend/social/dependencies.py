
from fastapi import Depends, Request
from jose import jwt, JWTError
from sqlalchemy.orm import Session
import os

from backend.db import get_db, User
from backend.auth import get_current_user as auth_get_current_user

SECRET_KEY = os.getenv("SECRET_KEY", "your-secret-key")
ALGORITHM = "HS256"


def get_current_user(
    current_user: User = Depends(auth_get_current_user),
) -> User:
    return current_user


def get_optional_current_user(
    request: Request,
    db: Session = Depends(get_db),
) -> User | None:
    token = request.cookies.get("access_token")

    if not token:
        return None

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = payload.get("user_id")

        if user_id is None:
            return None

        return db.query(User).filter(User.id == user_id).first()
    except JWTError:
        return None
