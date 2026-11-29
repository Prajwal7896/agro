from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, EmailStr
from sqlalchemy.orm import Session

from backend.db import get_db, Feedback, User
from backend.auth import get_current_user

router = APIRouter(prefix="/admin", tags=["Reviews & Support"])


class FeedbackCreate(BaseModel):
    customer: str = Field(min_length=1, max_length=150)
    email: EmailStr
    subject: str = Field(min_length=1, max_length=200)
    message: str = Field(min_length=1)
    type: str
    rating: int | None = Field(default=None, ge=1, le=5)


class FeedbackStatusUpdate(BaseModel):
    status: str


def require_admin(
    current_user: User = Depends(get_current_user)
):
    role = getattr(current_user.role, "value", current_user.role)

    if str(role).strip().lower() != "admin":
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


def serialize_feedback(item):
    return {
        "id": item.id,
        "customer": item.customer,
        "email": item.email,
        "subject": item.subject,
        "message": item.message,
        "type": item.type,
        "rating": item.rating,
        "date": item.created_at.isoformat() if item.created_at else None,
        "status": item.status
    }


@router.get("/reviews")
def get_reviews(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    records = (
        db.query(Feedback)
        .order_by(Feedback.created_at.desc())
        .all()
    )
    return [serialize_feedback(item) for item in records]


@router.get("/reviews/stats")
def get_review_stats(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    total = db.query(Feedback).count()
    open_count = db.query(Feedback).filter(
        Feedback.status == "Open"
    ).count()
    progress_count = db.query(Feedback).filter(
        Feedback.status == "In Progress"
    ).count()
    resolved_count = db.query(Feedback).filter(
        Feedback.status == "Resolved"
    ).count()

    return {
        "total": total,
        "open": open_count,
        "in_progress": progress_count,
        "resolved": resolved_count
    }


@router.post("/reviews", status_code=201)
def create_review(
    data: FeedbackCreate,
    db: Session = Depends(get_db)
):
    if data.type not in {"Review", "Complaint", "Support"}:
        raise HTTPException(
            status_code=400,
            detail="Type must be Review, Complaint, or Support"
        )

    item = Feedback(
        customer=data.customer.strip(),
        email=str(data.email).strip().lower(),
        subject=data.subject.strip(),
        message=data.message.strip(),
        type=data.type,
        rating=data.rating,
        status="Open"
    )

    db.add(item)

    try:
        db.commit()
        db.refresh(item)
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to save feedback"
        )

    return serialize_feedback(item)


@router.patch("/reviews/{feedback_id}/status")
def update_review_status(
    feedback_id: int,
    data: FeedbackStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    allowed_statuses = {"Open", "In Progress", "Resolved"}

    if data.status not in allowed_statuses:
        raise HTTPException(
            status_code=400,
            detail="Invalid feedback status"
        )

    item = db.query(Feedback).filter(
        Feedback.id == feedback_id
    ).first()

    if not item:
        raise HTTPException(
            status_code=404,
            detail="Feedback not found"
        )

    item.status = data.status

    try:
        db.commit()
        db.refresh(item)
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to update feedback status"
        )

    return serialize_feedback(item)


@router.delete("/reviews/{feedback_id}")
def delete_review(
    feedback_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    item = db.query(Feedback).filter(
        Feedback.id == feedback_id
    ).first()

    if not item:
        raise HTTPException(
            status_code=404,
            detail="Feedback not found"
        )

    try:
        db.delete(item)
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to delete feedback"
        )

    return {"message": "Feedback deleted successfully"}