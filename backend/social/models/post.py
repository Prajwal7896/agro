from sqlalchemy import (
    Column, BigInteger, String, Text, Boolean, DateTime, ForeignKey, Index
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from backend.db import Base


class SocialPost(Base):
    __tablename__ = "social_posts"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    group_id = Column(
        BigInteger,
        ForeignKey("social_groups.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    content = Column(Text, nullable=False, default="")
    image_url = Column(String(500))
    video_url = Column(String(500))
    visibility = Column(String(20), nullable=False, default="public")
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
    )

    comments = relationship(
        "SocialComment",
        back_populates="post",
        cascade="all, delete-orphan",
    )
    author = relationship("User", foreign_keys=[user_id])


Index("ix_social_posts_created_at", SocialPost.created_at.desc())