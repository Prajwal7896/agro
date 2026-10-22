
from sqlalchemy import (
    Column,
    BigInteger,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    CheckConstraint,
    Index,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from backend.db import Base


class SocialFollow(Base):
    __tablename__ = "social_follows"

    __table_args__ = (
        UniqueConstraint(
            "follower_id",
            "following_id",
            name="uq_social_follow_pair",
        ),
        CheckConstraint(
            "follower_id != following_id",
            name="ck_social_follow_no_self_follow",
        ),
        Index("ix_social_follows_follower_id", "follower_id"),
        Index("ix_social_follows_following_id", "following_id"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)

    follower_id = Column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    following_id = Column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    follower = relationship(
        "User",
        foreign_keys=[follower_id],
    )

    following = relationship(
        "User",
        foreign_keys=[following_id],
    )
