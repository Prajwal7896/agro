
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.db import get_db, User
from backend.social.models.post import SocialPost
from backend.social.models.group import SocialGroup
from backend.social.models.reel import SocialReel

router = APIRouter(prefix="/social/search", tags=["Social Search"])


@router.get("")
def search_social(
    q: str = Query(..., min_length=2, max_length=100),
    category: str = Query(
        "all",
        pattern="^(all|users|posts|groups|reels)$",
    ),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=50),
    db: Session = Depends(get_db),
):
    term = q.strip()

    if len(term) < 2:
        raise HTTPException(
            status_code=400,
            detail="Search query must contain at least 2 characters",
        )

    pattern = f"%{term}%"
    results = {}

    if category in ("all", "users"):
        users = db.query(User).filter(
            User.full_name.ilike(pattern)
        ).order_by(User.full_name.asc()).offset(
            (page - 1) * limit
        ).limit(limit).all()

        results["users"] = [
            {
                "id": user.id,
                "name": getattr(user, "full_name", None),
                "profile_image": getattr(user, "profile_image", None),
            }
            for user in users
        ]

    if category in ("all", "posts"):
        posts = db.query(SocialPost).filter(
            SocialPost.is_active.is_(True),
            SocialPost.visibility == "public",
            SocialPost.content.ilike(pattern),
        ).order_by(
            SocialPost.created_at.desc()
        ).offset(
            (page - 1) * limit
        ).limit(limit).all()

        results["posts"] = [
            {
                "id": post.id,
                "user_id": post.user_id,
                "content": post.content,
                "image_url": post.image_url,
                "video_url": post.video_url,
                "created_at": post.created_at,
            }
            for post in posts
        ]

    if category in ("all", "groups"):
        groups = db.query(SocialGroup).filter(
            SocialGroup.is_active.is_(True),
            SocialGroup.is_private.is_(False),
            SocialGroup.name.ilike(pattern),
        ).order_by(
            SocialGroup.name.asc()
        ).offset(
            (page - 1) * limit
        ).limit(limit).all()

        results["groups"] = [
            {
                "id": group.id,
                "name": group.name,
                "slug": group.slug,
                "description": group.description,
                "cover_image": group.cover_image,
            }
            for group in groups
        ]

    if category in ("all", "reels"):
        reels = db.query(SocialReel).filter(
            SocialReel.is_active.is_(True),
            SocialReel.caption.ilike(pattern),
        ).order_by(
            SocialReel.created_at.desc()
        ).offset(
            (page - 1) * limit
        ).limit(limit).all()

        results["reels"] = [
            {
                "id": reel.id,
                "user_id": reel.user_id,
                "caption": reel.caption,
                "video_url": reel.video_url,
                "thumbnail_url": reel.thumbnail_url,
                "created_at": reel.created_at,
            }
            for reel in reels
        ]

    return {
        "success": True,
        "query": term,
        "category": category,
        "page": page,
        "limit": limit,
        "results": results,
    }
