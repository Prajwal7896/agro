from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.db import get_db , User

router = APIRouter(prefix="/admin", tags=["User Management"])


@router.get("/users")
def get_users(db: Session = Depends(get_db)):
    try:
        users = db.query(User).all()

        return [
            {
                "id": user.id,
                "full_name": getattr(user, "full_name", None),
                "name": getattr(user, "name", None),
                "username": getattr(user, "username", None),
                "email": getattr(user, "email", None),
                "role": getattr(user, "role", None)
                or getattr(user, "account_type", None),
                "status": getattr(user, "status", None),
                "is_active": getattr(user, "is_active", True),
            }
            for user in users
        ]

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve user accounts",
        ) from exc
