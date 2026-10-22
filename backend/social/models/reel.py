
from sqlalchemy import (
    Column,
    BigInteger,
    String,
    Text,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from backend.db import Base


class SocialReel(Base):
    __tablename__ = "social_reels"

    id = Column(BigInteger, primary_key=True, autoincrement=True)

    user_id = Column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    caption = Column(Text, nullable=False, default="")
    video_url = Column(String(500), nullable=False)
    thumbnail_url = Column(String(500))
    duration_seconds = Column(BigInteger, nullable=True)

    is_active = Column(Boolean, nullable=False, default=True)
    allow_comments = Column(Boolean, nullable=False, default=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    author = relationship("User", foreign_keys=[user_id])


Index("ix_social_reels_created_at", SocialReel.created_at.desc())
