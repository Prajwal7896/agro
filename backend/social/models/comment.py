
from sqlalchemy import Column, BigInteger, Text, DateTime, ForeignKey, Index
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from backend.db import Base


class SocialComment(Base):
    __tablename__ = "social_comments"

    id = Column(BigInteger, primary_key=True, autoincrement=True)

    post_id = Column(
        BigInteger,
        ForeignKey("social_posts.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    user_id = Column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    content = Column(Text, nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )

    post = relationship("SocialPost", back_populates="comments")
    author = relationship("User", foreign_keys=[user_id])


Index("ix_social_comments_created_at", SocialComment.created_at.desc())
