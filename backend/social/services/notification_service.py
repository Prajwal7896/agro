
from datetime import datetime, timezone

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
)
from sqlalchemy.orm import Session

from backend.db import Base


class SocialNotification(Base):
    __tablename__ = "social_notifications"

    id = Column(BigInteger, primary_key=True, index=True)
    recipient_id = Column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    actor_id = Column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    notification_type = Column(String(50), nullable=False)
    message = Column(String(500), nullable=False)
    target_type = Column(String(50), nullable=True)
    target_id = Column(BigInteger, nullable=True)
    is_read = Column(Boolean, default=False, nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    __table_args__ = (
        Index(
            "ix_social_notifications_recipient_created",
            "recipient_id",
            "created_at",
        ),
    )


class NotificationService:
    def __init__(self, db: Session):
        self.db = db

    def create_notification(
        self,
        recipient_id: int,
        notification_type: str,
        message: str,
        actor_id: int | None = None,
        target_type: str | None = None,
        target_id: int | None = None,
    ) -> SocialNotification | None:
        if recipient_id <= 0:
            raise ValueError("Invalid recipient ID")

        if actor_id is not None and actor_id == recipient_id:
            return None

        allowed_types = {
            "follow",
            "like",
            "comment",
            "reply",
            "mention",
            "group",
            "post",
            "reel",
            "video",
            "system",
        }

        if notification_type not in allowed_types:
            raise ValueError("Unsupported notification type")

        if not message or not message.strip():
            raise ValueError("Notification message is required")

        notification = SocialNotification(
            recipient_id=recipient_id,
            actor_id=actor_id,
            notification_type=notification_type,
            message=message.strip()[:500],
            target_type=target_type,
            target_id=target_id,
        )

        try:
            self.db.add(notification)
            self.db.commit()
            self.db.refresh(notification)
            return notification
        except Exception:
            self.db.rollback()
            raise

    def get_notifications(
        self,
        user_id: int,
        page: int = 1,
        limit: int = 20,
        unread_only: bool = False,
    ) -> dict:
        page = max(1, page)
        limit = min(max(1, limit), 100)

        query = self.db.query(SocialNotification).filter(
            SocialNotification.recipient_id == user_id
        )

        if unread_only:
            query = query.filter(
                SocialNotification.is_read.is_(False)
            )

        total = query.count()

        notifications = (
            query.order_by(SocialNotification.created_at.desc())
            .offset((page - 1) * limit)
            .limit(limit)
            .all()
        )

        return {
            "success": True,
            "page": page,
            "limit": limit,
            "total": total,
            "notifications": [
                {
                    "id": item.id,
                    "recipient_id": item.recipient_id,
                    "actor_id": item.actor_id,
                    "type": item.notification_type,
                    "message": item.message,
                    "target_type": item.target_type,
                    "target_id": item.target_id,
                    "is_read": item.is_read,
                    "created_at": (
                        item.created_at.isoformat()
                        if item.created_at
                        else None
                    ),
                }
                for item in notifications
            ],
        }

    def get_unread_count(self, user_id: int) -> int:
        return (
            self.db.query(SocialNotification)
            .filter(
                SocialNotification.recipient_id == user_id,
                SocialNotification.is_read.is_(False),
            )
            .count()
        )

    def mark_as_read(
        self,
        notification_id: int,
        user_id: int,
    ) -> bool:
        notification = (
            self.db.query(SocialNotification)
            .filter(
                SocialNotification.id == notification_id,
                SocialNotification.recipient_id == user_id,
            )
            .first()
        )

        if notification is None:
            return False

        notification.is_read = True
        self.db.commit()
        return True

    def mark_all_as_read(self, user_id: int) -> int:
        updated = (
            self.db.query(SocialNotification)
            .filter(
                SocialNotification.recipient_id == user_id,
                SocialNotification.is_read.is_(False),
            )
            .update(
                {"is_read": True},
                synchronize_session=False,
            )
        )

        self.db.commit()
        return updated

    def delete_notification(
        self,
        notification_id: int,
        user_id: int,
    ) -> bool:
        notification = (
            self.db.query(SocialNotification)
            .filter(
                SocialNotification.id == notification_id,
                SocialNotification.recipient_id == user_id,
            )
            .first()
        )

        if notification is None:
            return False

        self.db.delete(notification)
        self.db.commit()
        return True
