
from sqlalchemy import (
    Column,
    BigInteger,
    String,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from backend.db import Base


class SocialStory(Base):
    __tablename__ = "social_stories"

    id = Column(BigInteger, primary_key=True, autoincrement=True)

    user_id = Column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    media_url = Column(String(500), nullable=False)
    media_type = Column(String(20), nullable=False, default="image")
    caption = Column(String(500), nullable=True)

    expires_at = Column(
        DateTime(timezone=True),
        nullable=False,
        index=True,
    )

    is_active = Column(Boolean, nullable=False, default=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    author = relationship("User", foreign_keys=[user_id])


Index("ix_social_stories_active_expiry", SocialStory.is_active, SocialStory.expires_at)
