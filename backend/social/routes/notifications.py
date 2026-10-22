from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.db import get_db, User
from backend.auth import get_current_user
from backend.social.services.notification_service import SocialNotification

router = APIRouter(prefix="/social", tags=["Social Notifications"])


@router.get("/notifications")
def get_notifications(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        query = db.query(SocialNotification).filter(
            SocialNotification.recipient_id == current_user.id
        )

        total = query.count()

        items = (
            query.order_by(
                SocialNotification.created_at.desc(),
                SocialNotification.id.desc(),
            )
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
                for item in items
            ],
        }
    except Exception as exc:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Failed to load notifications.",
        ) from exc