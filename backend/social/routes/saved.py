
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.db import get_db, User
from backend.auth import get_current_user
from backend.social.models.post import SocialPost
from backend.social.models.saved_post import SocialSavedPost

router = APIRouter(prefix="/social", tags=["Social Saved Posts"])


@router.get("/saved")
def get_saved_posts(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    query = (
        db.query(SocialPost)
        .join(
            SocialSavedPost,
            SocialSavedPost.post_id == SocialPost.id,
        )
        .filter(
            SocialSavedPost.user_id == current_user.id,
            SocialPost.is_active.is_(True),
        )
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
        "page": page,
        "limit": limit,
        "total": total,
        "posts": [
            {
                "id": post.id,
                "user_id": post.user_id,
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
