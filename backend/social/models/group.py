
from sqlalchemy import (
    Column,
    BigInteger,
    String,
    Text,
    Boolean,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    Index,
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from backend.db import Base


class SocialGroup(Base):
    __tablename__ = "social_groups"

    id = Column(BigInteger, primary_key=True, autoincrement=True)

    name = Column(String(150), nullable=False, index=True)
    slug = Column(String(180), unique=True, nullable=False, index=True)
    description = Column(Text)
    cover_image = Column(String(500))

    created_by = Column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    is_private = Column(Boolean, nullable=False, default=False)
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
        nullable=False,
    )

    creator = relationship("User", foreign_keys=[created_by])

    memberships = relationship(
        "SocialGroupMember",
        back_populates="group",
        cascade="all, delete-orphan",
    )


class SocialGroupMember(Base):
    __tablename__ = "social_group_members"

    __table_args__ = (
        UniqueConstraint(
            "group_id",
            "user_id",
            name="uq_social_group_member",
        ),
        Index("ix_social_group_members_user_id", "user_id"),
    )

    id = Column(BigInteger, primary_key=True, autoincrement=True)

    group_id = Column(
        BigInteger,
        ForeignKey("social_groups.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    user_id = Column(
        BigInteger,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )

    role = Column(String(20), nullable=False, default="member")
    joined_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    group = relationship("SocialGroup", back_populates="memberships")
    user = relationship("User", foreign_keys=[user_id])
