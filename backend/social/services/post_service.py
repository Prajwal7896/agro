
from sqlalchemy.orm import Session
from sqlalchemy import func

from backend.social.models.post import SocialPost
from backend.social.models.comment import SocialComment
from backend.social.models.like import SocialLike
from backend.social.models.saved_post import SocialSavedPost
from backend.db import User


class PostService:
    def __init__(self, db: Session):
        self.db = db

    def create_post(
        self,
        user_id: int,
        content: str = "",
        image_url: str | None = None,
        video_url: str | None = None,
        visibility: str = "public",
    ):
        if not content.strip() and not image_url and not video_url:
            raise ValueError("A post must contain text, an image, or a video")

        if visibility not in {"public", "followers", "private"}:
            raise ValueError("Invalid post visibility")

        user = self.db.query(User).filter(User.id == user_id).first()
        if user is None:
            raise ValueError("User not found")

        post = SocialPost(
            user_id=user_id,
            content=content.strip(),
            image_url=image_url,
            video_url=video_url,
            visibility=visibility,
            is_active=True,
        )

        try:
            self.db.add(post)
            self.db.commit()
            self.db.refresh(post)
            return post
        except Exception:
            self.db.rollback()
            raise

    def get_post(self, post_id: int):
        return (
            self.db.query(SocialPost)
            .filter(
                SocialPost.id == post_id,
                SocialPost.is_active.is_(True),
            )
            .first()
        )

    def get_posts(
        self,
        page: int = 1,
        limit: int = 20,
        visibility: str = "public",
    ):
        page = max(1, page)
        limit = min(max(1, limit), 100)

        query = self.db.query(SocialPost).filter(
            SocialPost.is_active.is_(True),
            SocialPost.visibility == visibility,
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
            "total_pages": (total + limit - 1) // limit,
            "posts": posts,
        }

    def get_user_posts(
        self,
        user_id: int,
        page: int = 1,
        limit: int = 20,
    ):
        page = max(1, page)
        limit = min(max(1, limit), 100)

        query = self.db.query(SocialPost).filter(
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
            "page": page,
            "limit": limit,
            "total": total,
            "posts": posts,
        }

    def update_post(
        self,
        post_id: int,
        user_id: int,
        updates: dict,
    ):
        post = (
            self.db.query(SocialPost)
            .filter(
                SocialPost.id == post_id,
                SocialPost.user_id == user_id,
                SocialPost.is_active.is_(True),
            )
            .first()
        )

        if post is None:
            return None

        allowed_fields = {
            "content",
            "image_url",
            "video_url",
            "visibility",
        }

        for field, value in updates.items():
            if field not in allowed_fields:
                continue

            if field == "visibility" and value not in {
                "public",
                "followers",
                "private",
            }:
                raise ValueError("Invalid post visibility")

            if field == "content" and value is not None:
                value = value.strip()

            setattr(post, field, value)

        if (
            not (post.content or "").strip()
            and not post.image_url
            and not post.video_url
        ):
            raise ValueError("A post must contain text, an image, or a video")

        try:
            self.db.commit()
            self.db.refresh(post)
            return post
        except Exception:
            self.db.rollback()
            raise

    def delete_post(self, post_id: int, user_id: int) -> bool:
        post = (
            self.db.query(SocialPost)
            .filter(
                SocialPost.id == post_id,
                SocialPost.user_id == user_id,
                SocialPost.is_active.is_(True),
            )
            .first()
        )

        if post is None:
            return False

        post.is_active = False

        try:
            self.db.commit()
            return True
        except Exception:
            self.db.rollback()
            raise

    def like_post(self, post_id: int, user_id: int) -> bool:
        post = self.get_post(post_id)
        if post is None:
            return False

        existing = (
            self.db.query(SocialLike)
            .filter(
                SocialLike.post_id == post_id,
                SocialLike.user_id == user_id,
            )
            .first()
        )

        if existing:
            return False

        like = SocialLike(post_id=post_id, user_id=user_id)

        try:
            self.db.add(like)
            self.db.commit()
            return True
        except Exception:
            self.db.rollback()
            raise

    def unlike_post(self, post_id: int, user_id: int) -> bool:
        like = (
            self.db.query(SocialLike)
            .filter(
                SocialLike.post_id == post_id,
                SocialLike.user_id == user_id,
            )
            .first()
        )

        if like is None:
            return False

        try:
            self.db.delete(like)
            self.db.commit()
            return True
        except Exception:
            self.db.rollback()
            raise

    def save_post(self, post_id: int, user_id: int) -> bool:
        post = self.get_post(post_id)
        if post is None:
            return False

        existing = (
            self.db.query(SocialSavedPost)
            .filter(
                SocialSavedPost.post_id == post_id,
                SocialSavedPost.user_id == user_id,
            )
            .first()
        )

        if existing:
            return False

        saved = SocialSavedPost(post_id=post_id, user_id=user_id)

        try:
            self.db.add(saved)
            self.db.commit()
            return True
        except Exception:
            self.db.rollback()
            raise

    def unsave_post(self, post_id: int, user_id: int) -> bool:
        saved = (
            self.db.query(SocialSavedPost)
            .filter(
                SocialSavedPost.post_id == post_id,
                SocialSavedPost.user_id == user_id,
            )
            .first()
        )

        if saved is None:
            return False

        try:
            self.db.delete(saved)
            self.db.commit()
            return True
        except Exception:
            self.db.rollback()
            raise

    def get_post_stats(self, post_id: int) -> dict | None:
        post = self.get_post(post_id)
        if post is None:
            return None

        likes_count = (
            self.db.query(func.count(SocialLike.id))
            .filter(SocialLike.post_id == post_id)
            .scalar()
        )

        comments_count = (
            self.db.query(func.count(SocialComment.id))
            .filter(SocialComment.post_id == post_id)
            .scalar()
        )

        return {
            "post_id": post_id,
            "likes_count": likes_count or 0,
            "comments_count": comments_count or 0,
        }
