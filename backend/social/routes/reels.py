
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field

from backend.db import get_db
from backend.social.models.reel import SocialReel

router = APIRouter(prefix="/social/reels", tags=["Social Reels"])


class ReelCreate(BaseModel):
    caption: str | None = Field(default=None, max_length=3000)
    video_url: str = Field(min_length=1, max_length=500)
    thumbnail_url: str | None = Field(default=None, max_length=500)
    duration_seconds: int | None = Field(default=None, ge=1, le=600)
    allow_comments: bool = True


@router.post("", status_code=201)
def create_reel(
    payload: ReelCreate,
    user_id: int = Query(..., gt=0),
    db: Session = Depends(get_db),
):
    reel = SocialReel(
        user_id=user_id,
        caption=payload.caption,
        video_url=payload.video_url,
        thumbnail_url=payload.thumbnail_url,
        duration_seconds=payload.duration_seconds,
        allow_comments=payload.allow_comments,
    )

    try:
        db.add(reel)
        db.commit()
        db.refresh(reel)

        return {
            "success": True,
            "message": "Reel created successfully",
            "reel": {
                "id": reel.id,
                "user_id": reel.user_id,
                "caption": reel.caption,
                "video_url": reel.video_url,
                "thumbnail_url": reel.thumbnail_url,
                "duration_seconds": reel.duration_seconds,
                "allow_comments": reel.allow_comments,
                "created_at": reel.created_at,
            },
        }
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to create reel",
        ) from exc


@router.get("")
def list_reels(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    user_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
):
    query = db.query(SocialReel).filter(
        SocialReel.is_active.is_(True)
    )

    if user_id is not None:
        query = query.filter(SocialReel.user_id == user_id)

    total = query.count()

    reels = (
        query.order_by(SocialReel.created_at.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )

    return {
        "success": True,
        "page": page,
        "limit": limit,
        "total": total,
        "reels": [
            {
                "id": reel.id,
                "user_id": reel.user_id,
                "caption": reel.caption,
                "video_url": reel.video_url,
                "thumbnail_url": reel.thumbnail_url,
                "duration_seconds": reel.duration_seconds,
                "allow_comments": reel.allow_comments,
                "created_at": reel.created_at,
            }
            for reel in reels
        ],
    }


@router.get("/{reel_id}")
def get_reel(
    reel_id: int,
    db: Session = Depends(get_db),
):
    reel = db.query(SocialReel).filter(
        SocialReel.id == reel_id,
        SocialReel.is_active.is_(True),
    ).first()

    if not reel:
        raise HTTPException(status_code=404, detail="Reel not found")

    return {
        "success": True,
        "reel": {
            "id": reel.id,
            "user_id": reel.user_id,
            "caption": reel.caption,
            "video_url": reel.video_url,
            "thumbnail_url": reel.thumbnail_url,
            "duration_seconds": reel.duration_seconds,
            "allow_comments": reel.allow_comments,
            "created_at": reel.created_at,
        },
    }


@router.delete("/{reel_id}")
def delete_reel(
    reel_id: int,
    user_id: int = Query(..., gt=0),
    db: Session = Depends(get_db),
):
    reel = db.query(SocialReel).filter(
        SocialReel.id == reel_id,
        SocialReel.is_active.is_(True),
    ).first()

    if not reel:
        raise HTTPException(status_code=404, detail="Reel not found")

    if reel.user_id != user_id:
        raise HTTPException(
            status_code=403,
            detail="You cannot delete another user's reel",
        )

    try:
        reel.is_active = False
        db.commit()
        return {
            "success": True,
            "message": "Reel deleted successfully",
        }
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to delete reel",
        ) from exc
