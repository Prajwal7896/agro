
from sqlalchemy.orm import Session

from backend.social.models.post import SocialPost
from backend.social.models.comment import SocialComment
from backend.social.models.follow import SocialFollow
from backend.social.models.group import SocialGroup, SocialGroupMember
from backend.social.models.like import SocialLike
from backend.social.models.reel import SocialReel
from backend.social.models.saved_post import SocialSavedPost
from backend.social.models.story import SocialStory
from backend.social.models.video import SocialVideo


class SocialMediaService:
    def __init__(self, db: Session):
        self.db = db

    def get_post(self, post_id: int):
        return (
            self.db.query(SocialPost)
            .filter(
                SocialPost.id == post_id,
                SocialPost.is_active.is_(True),
            )
            .first()
        )

    def get_comment(self, comment_id: int):
        return (
            self.db.query(SocialComment)
            .filter(SocialComment.id == comment_id)
            .first()
        )

    def get_reel(self, reel_id: int):
        return (
            self.db.query(SocialReel)
            .filter(
                SocialReel.id == reel_id,
                SocialReel.is_active.is_(True),
            )
            .first()
        )

    def get_story(self, story_id: int):
        return (
            self.db.query(SocialStory)
            .filter(
                SocialStory.id == story_id,
                SocialStory.is_active.is_(True),
            )
            .first()
        )

    def get_video(self, video_id: int):
        return (
            self.db.query(SocialVideo)
            .filter(
                SocialVideo.id == video_id,
                SocialVideo.is_active.is_(True),
            )
            .first()
        )

    def get_group(self, group_id: int):
        return (
            self.db.query(SocialGroup)
            .filter(
                SocialGroup.id == group_id,
                SocialGroup.is_active.is_(True),
            )
            .first()
        )

    def get_user_posts(self, user_id: int, limit: int = 20):
        return (
            self.db.query(SocialPost)
            .filter(
                SocialPost.user_id == user_id,
                SocialPost.is_active.is_(True),
                SocialPost.visibility == "public",
            )
            .order_by(SocialPost.created_at.desc())
            .limit(max(1, min(limit, 100)))
            .all()
        )

    def get_user_reels(self, user_id: int, limit: int = 20):
        return (
            self.db.query(SocialReel)
            .filter(
                SocialReel.user_id == user_id,
                SocialReel.is_active.is_(True),
            )
            .order_by(SocialReel.created_at.desc())
            .limit(max(1, min(limit, 100)))
            .all()
        )

    def get_user_stories(self, user_id: int):
        from datetime import datetime, timezone

        now = datetime.now(timezone.utc)

        return (
            self.db.query(SocialStory)
            .filter(
                SocialStory.user_id == user_id,
                SocialStory.is_active.is_(True),
                SocialStory.expires_at > now,
            )
            .order_by(SocialStory.created_at.desc())
            .all()
        )

    def get_user_videos(self, user_id: int, limit: int = 20):
        return (
            self.db.query(SocialVideo)
            .filter(
                SocialVideo.user_id == user_id,
                SocialVideo.is_active.is_(True),
            )
            .order_by(SocialVideo.created_at.desc())
            .limit(max(1, min(limit, 100)))
            .all()
        )

    def get_user_groups(self, user_id: int):
        return (
            self.db.query(SocialGroup)
            .join(
                SocialGroupMember,
                SocialGroupMember.group_id == SocialGroup.id,
            )
            .filter(
                SocialGroupMember.user_id == user_id,
                SocialGroup.is_active.is_(True),
            )
            .order_by(SocialGroup.created_at.desc())
            .all()
        )

    def has_liked_post(self, user_id: int, post_id: int) -> bool:
        return (
            self.db.query(SocialLike.id)
            .filter(
                SocialLike.user_id == user_id,
                SocialLike.post_id == post_id,
            )
            .first()
            is not None
        )

    def has_saved_post(self, user_id: int, post_id: int) -> bool:
        return (
            self.db.query(SocialSavedPost.id)
            .filter(
                SocialSavedPost.user_id == user_id,
                SocialSavedPost.post_id == post_id,
            )
            .first()
            is not None
        )

    def is_following(self, follower_id: int, following_id: int) -> bool:
        return (
            self.db.query(SocialFollow.id)
            .filter(
                SocialFollow.follower_id == follower_id,
                SocialFollow.following_id == following_id,
            )
            .first()
            is not None
        )

    def get_post_likes_count(self, post_id: int) -> int:
        return (
            self.db.query(SocialLike)
            .filter(SocialLike.post_id == post_id)
            .count()
        )

    def get_post_comments_count(self, post_id: int) -> int:
        return (
            self.db.query(SocialComment)
            .filter(SocialComment.post_id == post_id)
            .count()
        )
