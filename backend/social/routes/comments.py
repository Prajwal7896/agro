
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func

from backend.db import get_db
from backend.social.models.post import SocialPost
from backend.social.models.comment import SocialComment
from backend.social.schemas.comment import CommentCreate, CommentResponse

router = APIRouter(prefix="/social/posts", tags=["Social Comments"])


@router.get("/{post_id}/comments", response_model=list[CommentResponse])
def get_comments(
    post_id: int,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    post = db.query(SocialPost).filter(
        SocialPost.id == post_id,
        SocialPost.is_active.is_(True),
    ).first()

    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    return (
        db.query(SocialComment)
        .filter(SocialComment.post_id == post_id)
        .order_by(SocialComment.created_at.asc(), SocialComment.id.asc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )


@router.post(
    "/{post_id}/comments",
    response_model=CommentResponse,
    status_code=201,
)
def create_comment(
    post_id: int,
    payload: CommentCreate,
    db: Session = Depends(get_db),
):
    post = db.query(SocialPost).filter(
        SocialPost.id == post_id,
        SocialPost.is_active.is_(True),
    ).first()

    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    raise HTTPException(
        status_code=401,
        detail="Authentication is required before posting comments",
    )
