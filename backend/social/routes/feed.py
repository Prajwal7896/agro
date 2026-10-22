
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.orm import Session, contains_eager
from sqlalchemy import func

from backend.db import get_db
from backend.social.models.post import SocialPost
from backend.social.models.comment import SocialComment
from backend.social.models import SocialLike

router = APIRouter(prefix="/social", tags=["Social Feed"])


@router.get("/feed")
def get_feed(
    page: int = Query(1, ge=1),
    limit: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
):
    try:
        base_query = db.query(SocialPost).filter(
            SocialPost.is_active.is_(True),
            SocialPost.visibility == "public",
        )

        total = base_query.count()

        like_counts = (
            db.query(
                SocialLike.post_id.label("post_id"),
                func.count(SocialLike.id).label("likes"),
            )
            .group_by(SocialLike.post_id)
            .subquery()
        )

        comment_counts = (
            db.query(
                SocialComment.post_id.label("post_id"),
                func.count(SocialComment.id).label("comments"),
            )
            .group_by(SocialComment.post_id)
            .subquery()
        )

        results = (
            db.query(
                SocialPost,
                func.coalesce(like_counts.c.likes, 0).label("likes_count"),
                func.coalesce(comment_counts.c.comments, 0).label("comments_count"),
            )
            .outerjoin(SocialPost.author)
            .options(contains_eager(SocialPost.author))
            .outerjoin(
                like_counts,
                like_counts.c.post_id == SocialPost.id,
            )
            .outerjoin(
                comment_counts,
                comment_counts.c.post_id == SocialPost.id,
            )
            .filter(
                SocialPost.is_active.is_(True),
                SocialPost.visibility == "public",
            )
            .order_by(
                SocialPost.created_at.desc(),
                SocialPost.id.desc(),
            )
            .offset((page - 1) * limit)
            .limit(limit)
            .all()
        )

        posts = []

        for post, likes_count, comments_count in results:
            author = post.author

            posts.append({
                "id": post.id,
                "user_id": post.user_id,
                "author_name": getattr(author, "full_name", None) if author else None,
                "author_image": getattr(author, "profile_image", None) if author else None,
                "content": post.content,
                "image_url": post.image_url,
                "video_url": post.video_url,
                "visibility": post.visibility,
                "created_at": (
                    post.created_at.isoformat()
                    if post.created_at else None
                ),
                "likes_count": likes_count,
                "comments_count": comments_count,
            })

        return {
            "success": True,
            "page": page,
            "limit": limit,
            "total": total,
            "total_pages": (total + limit - 1) // limit,
            "posts": posts,
        }

    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to load the social feed.",
        ) from exc
