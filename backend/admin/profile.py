
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session
from sqlalchemy import func

from backend.db import get_db, User
from backend.auth import (
    get_current_user,
    hash_password,
    verify_password,
)

router = APIRouter(
    prefix="/api/admin/profile",
    tags=["Admin Profile"]
)


def require_admin(
    current_user: User = Depends(get_current_user)
):
    role = getattr(current_user.role, "value", current_user.role)

    if str(role).lower() != "admin":
        raise HTTPException(
            status_code=403,
            detail="Admin access required"
        )

    if not current_user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Account is disabled"
        )

    return current_user


class ProfileUpdate(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    phone: str = Field(min_length=1, max_length=15)


class PasswordUpdate(BaseModel):
    current_password: str = Field(min_length=1)
    new_password: str = Field(min_length=8, max_length=72)


def serialize_profile(user: User):
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "phone": user.phone,
        "role": getattr(user.role, "value", user.role),
        "profile_image": user.profile_image,
        "is_active": user.is_active,
        "is_email_verified": user.is_email_verified,
        "is_phone_verified": user.is_phone_verified,
        "created_at": (
            user.created_at.isoformat()
            if user.created_at else None
        )
    }


@router.get("")
def get_profile(
    admin: User = Depends(require_admin)
):
    return {"profile": serialize_profile(admin)}


@router.patch("")
def update_profile(
    data: ProfileUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    full_name = data.full_name.strip()
    email = str(data.email).strip().lower()
    phone = data.phone.strip()

    if not full_name or not email or not phone:
        raise HTTPException(
            status_code=422,
            detail="All profile fields are required"
        )

    duplicate_email = db.query(User.id).filter(
        func.lower(User.email) == email,
        User.id != admin.id
    ).first()

    if duplicate_email:
        raise HTTPException(
            status_code=409,
            detail="Email is already registered"
        )

    duplicate_phone = db.query(User.id).filter(
        User.phone == phone,
        User.id != admin.id
    ).first()

    if duplicate_phone:
        raise HTTPException(
            status_code=409,
            detail="Phone number is already registered"
        )

    admin.full_name = full_name
    admin.email = email
    admin.phone = phone

    try:
        db.commit()
        db.refresh(admin)
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Profile update failed"
        )

    return {
        "message": "Profile updated successfully",
        "profile": serialize_profile(admin)
    }


@router.post("/password")
def change_password(
    data: PasswordUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    if not verify_password(
        data.current_password,
        admin.password_hash
    ):
        raise HTTPException(
            status_code=400,
            detail="Current password is incorrect"
        )

    if data.current_password == data.new_password:
        raise HTTPException(
            status_code=400,
            detail="New password must differ from current password"
        )

    admin.password_hash = hash_password(data.new_password)

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Password update failed"
        )

    return {"message": "Password updated successfully"}
