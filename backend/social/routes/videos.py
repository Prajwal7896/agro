
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field

from backend.db import get_db
from backend.social.models.video import SocialVideo

router = APIRouter(prefix="/social/videos", tags=["Social Videos"])


class VideoCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    video_url: str = Field(min_length=1, max_length=500)
    thumbnail_url: str | None = Field(default=None, max_length=500)
    duration_seconds: int | None = Field(default=None, ge=1, le=7200)
    category: str | None = Field(default=None, max_length=100)
    allow_comments: bool = True


class VideoUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    thumbnail_url: str | None = Field(default=None, max_length=500)
    category: str | None = Field(default=None, max_length=100)
    allow_comments: bool | None = None


def video_data(video):
    return {
        "id": video.id,
        "user_id": video.user_id,
        "title": video.title,
        "description": video.description,
        "video_url": video.video_url,
        "thumbnail_url": video.thumbnail_url,
        "duration_seconds": video.duration_seconds,
        "category": video.category,
        "allow_comments": video.allow_comments,
        "created_at": video.created_at,
    }


@router.post("", status_code=201)
def create_video(
    payload: VideoCreate,
    user_id: int = Query(..., gt=0),
    db: Session = Depends(get_db),
):
    video = SocialVideo(
        user_id=user_id,
        title=payload.title.strip(),
        description=payload.description,
        video_url=payload.video_url,
        thumbnail_url=payload.thumbnail_url,
        duration_seconds=payload.duration_seconds,
        category=payload.category,
        allow_comments=payload.allow_comments,
    )

    try:
        db.add(video)
        db.commit()
        db.refresh(video)

        return {
            "success": True,
            "message": "Video created successfully",
            "video": video_data(video),
        }
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to create video",
        ) from exc


@router.get("")
def list_videos(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    user_id: int | None = Query(default=None, gt=0),
    category: str | None = Query(default=None, max_length=100),
    db: Session = Depends(get_db),
):
    query = db.query(SocialVideo).filter(
        SocialVideo.is_active.is_(True)
    )

    if user_id is not None:
        query = query.filter(SocialVideo.user_id == user_id)

    if category:
        query = query.filter(SocialVideo.category == category)

    total = query.count()

    videos = (
        query.order_by(SocialVideo.created_at.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )

    return {
        "success": True,
        "page": page,
        "limit": limit,
        "total": total,
        "videos": [video_data(video) for video in videos],
    }


@router.get("/{video_id}")
def get_video(
    video_id: int,
    db: Session = Depends(get_db),
):
    video = db.query(SocialVideo).filter(
        SocialVideo.id == video_id,
        SocialVideo.is_active.is_(True),
    ).first()

    if not video:
        raise HTTPException(status_code=404, detail="Video not found")

    return {
        "success": True,
        "video": video_data(video),
    }


@router.patch("/{video_id}")
def update_video(
    video_id: int,
    payload: VideoUpdate,
    user_id: int = Query(..., gt=0),
    db: Session = Depends(get_db),
):
    video = db.query(SocialVideo).filter(
        SocialVideo.id == video_id,
        SocialVideo.is_active.is_(True),
    ).first()

    if not video:
        raise HTTPException(status_code=404, detail="Video not found")

    if video.user_id != user_id:
        raise HTTPException(
            status_code=403,
            detail="You cannot edit another user's video",
        )

    updates = payload.model_dump(exclude_unset=True)

    for field, value in updates.items():
        if field == "title" and value is not None:
            value = value.strip()
            if not value:
                raise HTTPException(
                    status_code=400,
                    detail="Title cannot be empty",
                )
        setattr(video, field, value)

    try:
        db.commit()
        db.refresh(video)

        return {
            "success": True,
            "message": "Video updated successfully",
            "video": video_data(video),
        }
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to update video",
        ) from exc


@router.delete("/{video_id}")
def delete_video(
    video_id: int,
    user_id: int = Query(..., gt=0),
    db: Session = Depends(get_db),
):
    video = db.query(SocialVideo).filter(
        SocialVideo.id == video_id,
        SocialVideo.is_active.is_(True),
    ).first()

    if not video:
        raise HTTPException(status_code=404, detail="Video not found")

    if video.user_id != user_id:
        raise HTTPException(
            status_code=403,
            detail="You cannot delete another user's video",
        )

    try:
        video.is_active = False
        db.commit()

        return {
            "success": True,
            "message": "Video deleted successfully",
        }
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to delete video",
        ) from exc
