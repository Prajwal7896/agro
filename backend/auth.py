from datetime import datetime, timedelta, timezone
import os
from fastapi import APIRouter, Depends, HTTPException, Response, Request, status
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session
from fastapi import UploadFile, File
import shutil
from sqlalchemy import func
import uuid
from jose import jwt, JWTError
from passlib.context import CryptContext
from backend.db import get_db, User
from fastapi.responses import RedirectResponse 
import logging
import smtplib
import ssl
from email.message import EmailMessage

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["Authentication"])
import random
SECRET_KEY = os.getenv("JWT_SECRET_KEY")

if not SECRET_KEY or len(SECRET_KEY) < 32:
    raise RuntimeError(
        "JWT_SECRET_KEY must be configured with a strong secret."
    )

ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_DAYS = 7
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

class RegisterRequest(BaseModel):
    full_name: str
    email: EmailStr
    phone: str
    role: str
    password: str

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class UpdateProfileRequest(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    phone: str

class ForgotPasswordRequest(BaseModel):
    email: EmailStr

class ResetPasswordRequest(BaseModel):
    token: str
    new_password: str = Field(..., min_length=8, max_length=72)

def create_password_reset_token(user: User):
    payload = {
        "user_id": str(user.id),
        "type": "password_reset",
        "token_version": user.token_version,
        "exp": datetime.now(timezone.utc) + timedelta(minutes=15)
    }

    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)


def send_password_reset_email(email: str, reset_token: str):
    smtp_host = os.getenv("SMTP_HOST")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_user = os.getenv("SMTP_USER")
    smtp_password = os.getenv("SMTP_PASSWORD")
    smtp_from = os.getenv("SMTP_FROM")
    frontend_url = os.getenv(
        "FRONTEND_BASE_URL",
        "http://127.0.0.1:8000"
    ).rstrip("/")

    if not all([smtp_host, smtp_user, smtp_password, smtp_from]):
        raise RuntimeError("SMTP configuration is incomplete")

    reset_link = (
        f"{frontend_url}/reset-password.html"
        f"?token={reset_token}"
    )

    message = EmailMessage()
    message["Subject"] = "AgroSage Password Reset"
    message["From"] = smtp_from
    message["To"] = email

    message.set_content(
        f"""Hello,

We received a request to reset your AgroSage password.

Use this link to reset your password:

{reset_link}

This link expires in 15 minutes and can only be used once.

If you did not request this, you can ignore this email.

AgroSage Team
"""
    )

    context = ssl.create_default_context()

    with smtplib.SMTP(smtp_host, smtp_port, timeout=15) as server:
        server.ehlo()
        server.starttls(context=context)
        server.ehlo()
        server.login(smtp_user, smtp_password)
        server.send_message(message)

def create_access_token(data: dict):
    payload = data.copy()
    payload["exp"] = (
        datetime.now(timezone.utc)
        + timedelta(days=ACCESS_TOKEN_EXPIRE_DAYS)
    )
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

def get_current_user(request: Request, db: Session = Depends(get_db)):
    token = request.cookies.get("access_token")

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated"
        )

    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )
        user_id = payload.get("user_id")
        token_version = payload.get("token_version")

        if user_id is None or token_version is None:
            raise HTTPException(
                status_code=401,
                detail="Invalid token"
            )

    except JWTError:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token"
        )

    user = db.query(User).filter(User.id == user_id).first()

    if not user or not user.is_active:
        raise HTTPException(
            status_code=401,
            detail="Invalid or inactive account"
        )

    if user.token_version != token_version:
        raise HTTPException(
            status_code=401,
            detail="Session expired"
        )

    return user

@router.get("/check-user")
def check_user(
    email: EmailStr,
    phone: str,
    db: Session = Depends(get_db)
):
    email = str(email).strip().lower()
    phone = phone.strip()

    email_exists = db.query(User.id).filter(
        func.lower(User.email) == email
    ).first() is not None

    phone_exists = db.query(User.id).filter(
        User.phone == phone
    ).first() is not None

    return {
        "exists": email_exists or phone_exists,
        "email_exists": email_exists,
        "phone_exists": phone_exists
    }


@router.post("/register", status_code=201)
def register(data: RegisterRequest, db: Session = Depends(get_db)):
    email = str(data.email).strip().lower()
    phone = data.phone.strip()

    if data.role not in ("buyer", "farmer"):
        raise HTTPException(status_code=400, detail="Invalid account type.")

    existing = db.query(User).filter(
        (func.lower(User.email) == email) |
        (User.phone == phone)
    ).first()

    if existing:
        raise HTTPException(
            status_code=400,
            detail="Email or phone already registered."
        )

    try:
        password_hash = hash_password(data.password)

        user = User(
            full_name=data.full_name.strip(),
            email=email,
            phone=phone,
            password_hash=password_hash,
            role=data.role,
            is_email_verified=False,
            is_phone_verified=False,
            is_active=True,
            email_otp=str(random.randint(100000, 999999)),
            phone_otp=str(random.randint(100000, 999999))
        )

        db.add(user)
        db.commit()
        db.refresh(user)

        return {
            "message": "Registration successful.",
            "user_id": user.id
        }

    except Exception:
        db.rollback()
        logger.exception("Registration failed")
        raise HTTPException(
            status_code=500,
            detail="Registration failed. Check server logs."
        )




def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    try:
        return pwd_context.verify(password, hashed)
    except Exception:
        return False


@router.post("/login")
def login(
    data: LoginRequest,
    response: Response,
    request: Request,
    db: Session = Depends(get_db)
):
    email = str(data.email).strip().lower()

    user = db.query(User).filter(
        func.lower(User.email) == email
    ).first()

    if not user or not verify_password(data.password, user.password_hash):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password."
        )

    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is disabled.")

    token = create_access_token({
        "user_id": user.id,
        "token_version": user.token_version
    })

    is_production = os.getenv("APP_ENV", "development").lower() == "production"

    response.set_cookie(
        key="access_token",
        value=token,
        httponly=True,
        secure=is_production,
        samesite="lax",
        max_age=604800,
        path="/"
    )
    request.session["user_id"] = user.id

    return {
        "message": "Login successful",
        "user_id": user.id,
        "name": user.full_name,
        "role": user.role
    }




@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db)
):
    token = request.cookies.get("access_token")

    if token:
        try:
            payload = jwt.decode(
                token,
                SECRET_KEY,
                algorithms=[ALGORITHM]
            )
            user_id = payload.get("user_id")

            if user_id is not None:
                user = db.query(User).filter(
                    User.id == user_id
                ).with_for_update().first()

                if user:
                    user.token_version += 1
                    db.commit()

        except JWTError:
            pass
        except Exception:
            db.rollback()
            raise HTTPException(
                status_code=500,
                detail="Logout failed"
            )

    request.session.clear()

    response.delete_cookie(
        key="access_token",
        path="/",
        secure=os.getenv("APP_ENV", "development").lower() == "production",
        httponly=True,
        samesite="lax"
    )

    return {"message": "Logout successful"}

@router.get("/profile")
def get_profile(current_user: User = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "full_name": current_user.full_name,
        "email": current_user.email,
        "phone": current_user.phone,
        "role": current_user.role,
        "profile_image": current_user.profile_image,
        "created_at": current_user.created_at
    }

UPLOAD_DIR = "backend/uploads/profile"

os.makedirs(UPLOAD_DIR, exist_ok=True)

@router.post("/profile/upload-image")
def upload_profile_image(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    extension = file.filename.split(".")[-1]

    filename = f"{uuid.uuid4()}.{extension}"

    filepath = os.path.join(UPLOAD_DIR, filename)

    with open(filepath, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    current_user.profile_image = f"/uploads/profile/{filename}"

    db.commit()
    db.refresh(current_user)

    return {
        "message": "Image uploaded successfully",
        "profile_image": current_user.profile_image
    }

@router.put("/profile")
def update_profile(
    data: UpdateProfileRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    current_user.full_name = data.full_name
    current_user.phone = data.phone

    try:
        db.commit()
        db.refresh(current_user)
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Profile update failed"
        )

    return {
        "message": "Profile updated successfully",
        "user": {
            "id": current_user.id,
            "full_name": current_user.full_name,
            "email": current_user.email,
            "phone": current_user.phone,
            "role": current_user.role,
            "profile_image": current_user.profile_image,
            "created_at": current_user.created_at,
            "is_email_verified": current_user.is_email_verified,
            "is_phone_verified": current_user.is_phone_verified,
            "is_active": current_user.is_active
        }
    }
@router.post("/forgot-password")
def forgot_password(
    data: ForgotPasswordRequest,
    db: Session = Depends(get_db)
):
    email = str(data.email).strip().lower()

    user = db.query(User).filter(
        func.lower(User.email) == email
    ).first()

    response_message = (
        "If an account exists for this email, "
        "a password reset link will be sent."
    )

    if not user or not user.is_active:
        print("PASSWORD RESET: Account not found or inactive", flush=True)
        return {"message": response_message}

    try:
        token = create_password_reset_token(user)

        print("PASSWORD RESET: Sending email...", flush=True)

        send_password_reset_email(user.email, token)

        print("PASSWORD RESET: Email accepted by SMTP server", flush=True)

    except Exception as exc:
        print("PASSWORD RESET EMAIL FAILED:", repr(exc), flush=True)
        logger.exception("Password reset email could not be sent")

    return {"message": response_message}

@router.post("/reset-password")
def reset_password(
    data: ResetPasswordRequest,
    db: Session = Depends(get_db)
):
    try:
        payload = jwt.decode(
            data.token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        if payload.get("type") != "password_reset":
            raise HTTPException(
                status_code=400,
                detail="Invalid or expired reset link."
            )

        user_id = int(payload.get("user_id"))
        token_version = payload.get("token_version")

    except (JWTError, ValueError, TypeError):
        raise HTTPException(
            status_code=400,
            detail="Invalid or expired reset link."
        )

    user = db.query(User).filter(User.id == user_id).first()

    if (
        not user
        or not user.is_active
        or user.token_version != token_version
    ):
        raise HTTPException(
            status_code=400,
            detail="Invalid or expired reset link."
        )

    user.password_hash = hash_password(data.new_password)
    user.token_version += 1

    try:
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("Password reset database update failed")
        raise HTTPException(
            status_code=500,
            detail="Password reset failed. Please try again."
        )

    return {
        "message": "Password reset successful. Please log in."
    }
