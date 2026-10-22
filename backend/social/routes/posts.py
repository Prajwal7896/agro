
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from pydantic import BaseModel, Field, ConfigDict

from backend.db import get_db
from backend.auth import get_current_user
from backend.social.models.post import SocialPost
from backend.social.models.like import SocialLike
from backend.social.models.comment import SocialComment
from backend.social.schemas.post import PostCreate

router = APIRouter(prefix="/social/posts", tags=["Social Posts"])


class PostUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: str | None = Field(default=None, max_length=5000)
    image_url: str | None = Field(default=None, max_length=500)
    video_url: str | None = Field(default=None, max_length=500)
    visibility: str | None = Field(
        default=None,
        pattern="^(public|followers|private)$"
    )


def serialize_post(post: SocialPost) -> dict:
    return {
        "id": post.id,
        "user_id": post.user_id,
        "content": post.content,
        "image_url": post.image_url,
        "video_url": post.video_url,
        "visibility": post.visibility,
        "created_at": post.created_at,
    }


def validate_post_content(content, image_url, video_url):
    if not (content or "").strip() and not image_url and not video_url:
        raise HTTPException(
            status_code=400,
            detail="A post must contain text, an image, or a video",
        )


@router.post("", status_code=201)
def create_post(
    payload: PostCreate,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    content = (payload.content or "").strip()
    image_url = payload.image_url
    video_url = payload.video_url

    validate_post_content(content, image_url, video_url)

    post = SocialPost(
        user_id=current_user.id,
        content=content,
        image_url=image_url,
        video_url=video_url,
        visibility=payload.visibility,
    )

    try:
        db.add(post)
        db.commit()
        db.refresh(post)

        return {
            "success": True,
            "message": "Post created successfully",
            "post": serialize_post(post),
        }
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to create post",
        )


@router.get("")
def list_posts(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    user_id: int | None = Query(default=None, gt=0),
    db: Session = Depends(get_db),
):
    query = db.query(SocialPost).filter(
        SocialPost.is_active.is_(True),
        SocialPost.visibility == "public",
    )

    if user_id is not None:
        query = query.filter(SocialPost.user_id == user_id)

    total = query.count()

    posts = (
        query.order_by(SocialPost.created_at.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )

    return {
        "success": True,
        "page": page,
        "limit": limit,
        "total": total,
        "posts": [serialize_post(post) for post in posts],
    }


@router.get("/{post_id}")
def get_post(
    post_id: int,
    db: Session = Depends(get_db),
):
    post = db.query(SocialPost).filter(
        SocialPost.id == post_id,
        SocialPost.is_active.is_(True),
        SocialPost.visibility == "public",
    ).first()

    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    likes_count = db.query(func.count(SocialLike.id)).filter(
        SocialLike.post_id == post_id
    ).scalar() or 0

    comments_count = db.query(func.count(SocialComment.id)).filter(
        SocialComment.post_id == post_id
    ).scalar() or 0

    return {
        "success": True,
        "post": {
            **serialize_post(post),
            "likes_count": likes_count,
            "comments_count": comments_count,
        },
    }


@router.patch("/{post_id}")
def update_post(
    post_id: int,
    payload: PostUpdate,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    post = db.query(SocialPost).filter(
        SocialPost.id == post_id,
        SocialPost.is_active.is_(True),
    ).first()

    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    if post.user_id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="You cannot edit another user's post",
        )

    updates = payload.model_dump(exclude_unset=True)

    if not updates:
        raise HTTPException(
            status_code=400,
            detail="No post changes provided",
        )

    for field in ("image_url", "video_url"):
        if field in updates and updates[field] is not None:
            updates[field] = updates[field].strip()

    if "content" in updates and updates["content"] is not None:
        updates["content"] = updates["content"].strip()

    content = updates.get("content", post.content)
    image_url = updates.get("image_url", post.image_url)
    video_url = updates.get("video_url", post.video_url)

    validate_post_content(content, image_url, video_url)

    for field, value in updates.items():
        setattr(post, field, value)

    try:
        db.commit()
        db.refresh(post)

        return {
            "success": True,
            "message": "Post updated successfully",
            "post": serialize_post(post),
        }
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to update post",
        )


@router.delete("/{post_id}")
def delete_post(
    post_id: int,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    post = db.query(SocialPost).filter(
        SocialPost.id == post_id,
        SocialPost.is_active.is_(True),
    ).first()

    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    if post.user_id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="You cannot delete another user's post",
        )

    try:
        post.is_active = False
        db.commit()
        return {"success": True, "message": "Post deleted successfully"}
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to delete post",
        )
