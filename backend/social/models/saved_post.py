
from sqlalchemy import (
    Column,
    BigInteger,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    Index,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from backend.db import Base


class SocialSavedPost(Base):
    __tablename__ = "social_saved_posts"

    __table_args__ = (
        UniqueConstraint(
            "post_id",
            "user_id",
            name="uq_social_saved_post_user",
        ),
        Index("ix_social_saved_posts_user_id", "user_id"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)

    post_id = Column(
        BigInteger,
        ForeignKey("social_posts.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    user_id = Column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    post = relationship("SocialPost")
    user = relationship("User", foreign_keys=[user_id])
