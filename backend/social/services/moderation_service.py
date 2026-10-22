
import re
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from backend.social.models.post import SocialPost
from backend.social.models.comment import SocialComment
from backend.social.models.reel import SocialReel
from backend.social.models.video import SocialVideo


class ModerationService:
    def __init__(self, db: Session):
        self.db = db

    blocked_terms = {
        "spam",
        "scam",
    }

    def normalize_text(self, content: str) -> str:
        content = content.lower().strip()
        content = re.sub(r"\s+", " ", content)
        return content

    def check_text(self, content: str | None) -> dict:
        if not content or not content.strip():
            return {
                "approved": True,
                "reason": None,
                "flagged_terms": [],
            }

        normalized = self.normalize_text(content)
        flagged_terms = [
            term
            for term in self.blocked_terms
            if re.search(
                rf"\b{re.escape(term)}\b",
                normalized,
            )
        ]

        return {
            "approved": len(flagged_terms) == 0,
            "reason": (
                "Potential spam or scam content detected"
                if flagged_terms
                else None
            ),
            "flagged_terms": flagged_terms,
        }

    def moderate_post(self, post_id: int) -> dict:
        post = (
            self.db.query(SocialPost)
            .filter(SocialPost.id == post_id)
            .first()
        )

        if post is None:
            return {
                "success": False,
                "message": "Post not found",
            }

        result = self.check_text(post.content)

        if not result["approved"]:
            post.is_active = False
            self.db.commit()

        return {
            "success": True,
            "content_type": "post",
            "content_id": post_id,
            **result,
        }

    def moderate_comment(self, comment_id: int) -> dict:
        comment = (
            self.db.query(SocialComment)
            .filter(SocialComment.id == comment_id)
            .first()
        )

        if comment is None:
            return {
                "success": False,
                "message": "Comment not found",
            }

        result = self.check_text(comment.content)

        if not result["approved"]:
            self.db.delete(comment)
            self.db.commit()

        return {
            "success": True,
            "content_type": "comment",
            "content_id": comment_id,
            **result,
        }

    def moderate_reel(self, reel_id: int) -> dict:
        reel = (
            self.db.query(SocialReel)
            .filter(SocialReel.id == reel_id)
            .first()
        )

        if reel is None:
            return {
                "success": False,
                "message": "Reel not found",
            }

        result = self.check_text(reel.caption)

        if not result["approved"]:
            reel.is_active = False
            self.db.commit()

        return {
            "success": True,
            "content_type": "reel",
            "content_id": reel_id,
            **result,
        }

    def moderate_video(self, video_id: int) -> dict:
        video = (
            self.db.query(SocialVideo)
            .filter(SocialVideo.id == video_id)
            .first()
        )

        if video is None:
            return {
                "success": False,
                "message": "Video not found",
            }

        text_to_check = " ".join(
            part
            for part in [video.title, video.description or ""]
            if part
        )

        result = self.check_text(text_to_check)

        if not result["approved"]:
            video.is_active = False
            self.db.commit()

        return {
            "success": True,
            "content_type": "video",
            "content_id": video_id,
            **result,
        }

    def report_content(
        self,
        content_type: str,
        content_id: int,
        reason: str,
        reporter_id: int,
    ) -> dict:
        allowed_types = {
            "post": SocialPost,
            "comment": SocialComment,
            "reel": SocialReel,
            "video": SocialVideo,
        }

        if content_type not in allowed_types:
            return {
                "success": False,
                "message": "Unsupported content type",
            }

        if not reason or not reason.strip():
            return {
                "success": False,
                "message": "A report reason is required",
            }

        if reporter_id <= 0 or content_id <= 0:
            return {
                "success": False,
                "message": "Invalid reporter or content ID",
            }

        model = allowed_types[content_type]
        content = (
            self.db.query(model)
            .filter(model.id == content_id)
            .first()
        )

        if content is None:
            return {
                "success": False,
                "message": "Content not found",
            }

        return {
            "success": True,
            "message": "Report validated; persistent report storage is not configured",
            "content_type": content_type,
            "content_id": content_id,
            "reporter_id": reporter_id,
            "reason": reason.strip()[:1000],
            "reported_at": datetime.now(timezone.utc).isoformat(),
        }
