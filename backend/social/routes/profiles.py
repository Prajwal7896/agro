
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field

from backend.db import get_db, User
from backend.social.models.post import SocialPost
from backend.auth import get_current_user

router = APIRouter(prefix="/social/profiles", tags=["Social Profiles"])


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=150)
    profile_image: str | None = Field(default=None, max_length=500)


def profile_data(user: User, db: Session):
    posts_count = (
        db.query(SocialPost)
        .filter(
            SocialPost.user_id == user.id,
            SocialPost.is_active.is_(True),
        )
        .count()
    )

    return {
        "id": user.id,
        "full_name": user.full_name,
        "profile_image": user.profile_image,
        "posts_count": posts_count,
    }


def apply_profile_update(user: User, payload: ProfileUpdate, db: Session):
    updates = payload.model_dump(exclude_unset=True)

    for field, value in updates.items():
        if not hasattr(user, field):
            raise HTTPException(
                status_code=400,
                detail=f"User model does not support the {field} field",
            )

        if field == "full_name" and value is not None:
            value = value.strip()
            if not value:
                raise HTTPException(
                    status_code=400,
                    detail="Name cannot be empty",
                )

        setattr(user, field, value)

    try:
        db.commit()
        db.refresh(user)
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to update profile",
        ) from exc

    return {
        "success": True,
        "message": "Profile updated successfully",
        "profile": {
            "id": user.id,
            "full_name": user.full_name,
            "profile_image": user.profile_image,
        },
    }


@router.get("/me")
def get_my_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return {
        "success": True,
        "profile": profile_data(current_user, db),
    }


@router.patch("/me")
def update_my_profile(
    payload: ProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return apply_profile_update(current_user, payload, db)


@router.get("/{user_id}")
def get_profile(
    user_id: int,
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    return {
        "success": True,
        "profile": profile_data(user, db),
    }


@router.patch("/{user_id}")
def update_profile(
    user_id: int,
    payload: ProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if current_user.id != user_id:
        raise HTTPException(
            status_code=403,
            detail="You can only update your own profile",
        )

    return apply_profile_update(current_user, payload, db)


@router.get("/{user_id}/posts")
def get_user_posts(
    user_id: int,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    user = db.query(User).filter(User.id == user_id).first()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    query = db.query(SocialPost).filter(
        SocialPost.user_id == user_id,
        SocialPost.is_active.is_(True),
        SocialPost.visibility == "public",
    )

    total = query.count()

    posts = (
        query.order_by(SocialPost.created_at.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )

    return {
        "success": True,
        "user_id": user_id,
        "page": page,
        "limit": limit,
        "total": total,
        "posts": [
            {
                "id": post.id,
                "content": post.content,
                "image_url": post.image_url,
                "video_url": post.video_url,
                "created_at": (
                    post.created_at.isoformat()
                    if post.created_at else None
                ),
            }
            for post in posts
        ],
    }
