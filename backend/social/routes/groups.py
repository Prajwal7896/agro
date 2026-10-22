
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from pydantic import BaseModel, Field
import re

from backend.db import get_db, User
from backend.auth import get_current_user
from backend.social.models.group import SocialGroup, SocialGroupMember

router = APIRouter(prefix="/social/groups", tags=["Social Groups"])


class GroupCreate(BaseModel):
    name: str = Field(min_length=3, max_length=150)
    description: str | None = None
    cover_image: str | None = None
    is_private: bool = False
    

@router.get("")
def list_groups(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = db.query(SocialGroup).filter(
        SocialGroup.is_active.is_(True),
        SocialGroup.is_private.is_(False),
    )

    total = query.count()

    groups = (
        query.order_by(SocialGroup.created_at.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )

    return {
        "success": True,
        "page": page,
        "limit": limit,
        "total": total,
        "groups": [
            {
                "id": group.id,
                "name": group.name,
                "slug": group.slug,
                "description": group.description,
                "cover_image": group.cover_image,
                "created_by": group.created_by,
                "created_at": group.created_at,
                "members_count": len(group.memberships),
            }
            for group in groups
        ],
    }

@router.post("", status_code=201)
def create_group(
    payload: GroupCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    slug_base = re.sub(
        r"[^a-z0-9]+",
        "-",
        payload.name.lower()
    ).strip("-")

    if not slug_base:
        raise HTTPException(
            status_code=422,
            detail="Group name must contain letters or numbers",
        )

    slug = slug_base
    suffix = 1

    while db.query(SocialGroup.id).filter(
        SocialGroup.slug == slug
    ).first():
        suffix += 1
        slug = f"{slug_base}-{suffix}"

    group = SocialGroup(
        name=payload.name.strip(),
        slug=slug,
        description=payload.description,
        cover_image=payload.cover_image,
        created_by=current_user.id,
        is_private=payload.is_private,
    )

    try:
        db.add(group)
        db.flush()

        db.add(
            SocialGroupMember(
                group_id=group.id,
                user_id=current_user.id,
                role="admin",
            )
        )

        db.commit()
        db.refresh(group)

        return {
            "success": True,
            "message": "Group created successfully",
            "group": {
                "id": group.id,
                "name": group.name,
                "slug": group.slug,
                "description": group.description,
                "is_private": group.is_private,
                "created_by": group.created_by,
            },
        }
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to create group",
        ) from exc


@router.get("/{group_id}")
def get_group(
    group_id: int,
    db: Session = Depends(get_db),
):
    group = db.query(SocialGroup).filter(
        SocialGroup.id == group_id,
        SocialGroup.is_active.is_(True),
    ).first()

    if not group:
        raise HTTPException(status_code=404, detail="Group not found")

    if group.is_private:
        raise HTTPException(
            status_code=403,
            detail="This group is private",
        )

    return {
        "success": True,
        "group": {
            "id": group.id,
            "name": group.name,
            "slug": group.slug,
            "description": group.description,
            "cover_image": group.cover_image,
            "created_by": group.created_by,
            "created_at": group.created_at,
            "members_count": len(group.memberships),
        },
    }


@router.post("/{group_id}/join")
def join_group(
    group_id: int,
    user_id: int = Query(..., gt=0),
    db: Session = Depends(get_db),
):
    group = db.query(SocialGroup).filter(
        SocialGroup.id == group_id,
        SocialGroup.is_active.is_(True),
    ).first()

    if not group:
        raise HTTPException(status_code=404, detail="Group not found")

    if group.is_private:
        raise HTTPException(
            status_code=403,
            detail="Joining private groups requires an invitation",
        )

    existing = db.query(SocialGroupMember).filter_by(
        group_id=group_id,
        user_id=user_id,
    ).first()

    if existing:
        raise HTTPException(
            status_code=409,
            detail="Already a member of this group",
        )

    member = SocialGroupMember(
        group_id=group_id,
        user_id=user_id,
        role="member",
    )

    try:
        db.add(member)
        db.commit()
        return {"success": True, "message": "Joined group successfully"}
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to join group",
        ) from exc


@router.delete("/{group_id}/leave")
def leave_group(
    group_id: int,
    user_id: int = Query(..., gt=0),
    db: Session = Depends(get_db),
):
    member = db.query(SocialGroupMember).filter_by(
        group_id=group_id,
        user_id=user_id,
    ).first()

    if not member:
        raise HTTPException(
            status_code=404,
            detail="Group membership not found",
        )

    if member.role == "admin":
        raise HTTPException(
            status_code=400,
            detail="Group admin must transfer ownership before leaving",
        )

    db.delete(member)
    db.commit()

    return {"success": True, "message": "Left group successfully"}
