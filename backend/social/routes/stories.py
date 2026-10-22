
from datetime import datetime, timezone, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, func, text
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field

from backend.db import get_db
from backend.social.models.story import SocialStory

router = APIRouter(prefix="/social/stories", tags=["Social Stories"])


class StoryCreate(BaseModel):
    media_url: str = Field(min_length=1, max_length=500)
    media_type: str = Field(pattern="^(image|video)$")
    caption: str | None = Field(default=None, max_length=1000)


@router.post("", status_code=201)
def create_story(
    payload: StoryCreate,
    user_id: int = Query(..., gt=0),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)

    story = SocialStory(
        user_id=user_id,
        media_url=payload.media_url,
        media_type=payload.media_type,
        caption=payload.caption,
        expires_at=func.now() + text("INTERVAL '24 hours'"),
        is_active=True,
    )

    try:
        db.add(story)
        db.commit()
        db.refresh(story)

        return {
            "success": True,
            "message": "Story created successfully",
            "story": {
                "id": story.id,
                "user_id": story.user_id,
                "media_url": story.media_url,
                "media_type": story.media_type,
                "caption": story.caption,
                "created_at": story.created_at,
                "expires_at": story.expires_at,
            },
        }
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to create story",
        ) from exc


@router.get("")
def list_stories(
    user_id: int | None = Query(default=None, gt=0),
    page: int = Query(1, ge=1),
    limit: int = Query(50, ge=1, le=100),
    db: Session = Depends(get_db),
):
    now = datetime.now(timezone.utc)

    query = db.query(SocialStory).filter(
        SocialStory.is_active.is_(True),
        SocialStory.expires_at > now,
    )

    if user_id is not None:
        query = query.filter(SocialStory.user_id == user_id)

    total = query.count()

    stories = (
        query.order_by(SocialStory.created_at.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )

    return {
        "success": True,
        "page": page,
        "limit": limit,
        "total": total,
        "stories": [
            {
                "id": story.id,
                "user_id": story.user_id,
                "media_url": story.media_url,
                "media_type": story.media_type,
                "caption": story.caption,
                "created_at": story.created_at,
                "expires_at": story.expires_at,
            }
            for story in stories
        ],
    }


@router.get("/{story_id}")
def get_story(
    story_id: int,
    db: Session = Depends(get_db),
):
    story = db.query(SocialStory).filter(
        SocialStory.id == story_id,
        SocialStory.is_active.is_(True),
        SocialStory.expires_at > datetime.now(timezone.utc),
    ).first()

    if not story:
        raise HTTPException(
            status_code=404,
            detail="Story not found or expired",
        )

    return {
        "success": True,
        "story": {
            "id": story.id,
            "user_id": story.user_id,
            "media_url": story.media_url,
            "media_type": story.media_type,
            "caption": story.caption,
            "created_at": story.created_at,
            "expires_at": story.expires_at,
        },
    }


@router.delete("/{story_id}")
def delete_story(
    story_id: int,
    user_id: int = Query(..., gt=0),
    db: Session = Depends(get_db),
):
    story = db.query(SocialStory).filter(
        SocialStory.id == story_id,
        SocialStory.is_active.is_(True),
    ).first()

    if not story:
        raise HTTPException(status_code=404, detail="Story not found")

    if story.user_id != user_id:
        raise HTTPException(
            status_code=403,
            detail="You cannot delete another user's story",
        )

    try:
        story.is_active = False
        db.commit()
        return {
            "success": True,
            "message": "Story deleted successfully",
        }
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to delete story",
        ) from exc
