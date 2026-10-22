
from sqlalchemy.orm import Session
from sqlalchemy import func

from backend.social.models.post import SocialPost
from backend.social.models.comment import SocialComment
from backend.social.models.like import SocialLike


def get_feed(
    db: Session,
    page: int = 1,
    limit: int = 20,
    user_id: int | None = None,
):
    page = max(page, 1)
    limit = min(max(limit, 1), 100)

    query = db.query(SocialPost).filter(
        SocialPost.is_active.is_(True),
        SocialPost.visibility == "public",
    )

    if user_id is not None:
        query = query.filter(SocialPost.user_id == user_id)

    total = query.count()

    like_counts = (
        db.query(
            SocialLike.post_id.label("post_id"),
            func.count(SocialLike.id).label("likes_count"),
        )
        .group_by(SocialLike.post_id)
        .subquery()
    )

    comment_counts = (
        db.query(
            SocialComment.post_id.label("post_id"),
            func.count(SocialComment.id).label("comments_count"),
        )
        .group_by(SocialComment.post_id)
        .subquery()
    )

    results = (
        db.query(
            SocialPost,
            func.coalesce(like_counts.c.likes_count, 0).label("likes_count"),
            func.coalesce(comment_counts.c.comments_count, 0).label("comments_count"),
        )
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
    )

    if user_id is not None:
        results = results.filter(SocialPost.user_id == user_id)

    results = (
        results.order_by(SocialPost.created_at.desc())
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
            "author_name": getattr(author, "full_name", None),
            "author_image": getattr(author, "profile_image", None),
            "content": post.content,
            "image_url": post.image_url,
            "video_url": post.video_url,
            "visibility": post.visibility,
            "created_at": (
                post.created_at.isoformat()
                if post.created_at
                else None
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


def get_user_posts(
    db: Session,
    user_id: int,
    page: int = 1,
    limit: int = 20,
):
    page = max(page, 1)
    limit = min(max(limit, 1), 100)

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
                "user_id": post.user_id,
                "content": post.content,
                "image_url": post.image_url,
                "video_url": post.video_url,
                "created_at": (
                    post.created_at.isoformat()
                    if post.created_at
                    else None
                ),
            }
            for post in posts
        ],
    }
