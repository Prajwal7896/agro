
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.db import get_db, Order, User
from backend.auth import get_current_user


router = APIRouter(
    prefix="/api/admin/logistics",
    tags=["Admin Logistics"]
)


def require_admin(current_user: User = Depends(get_current_user)):
    role = getattr(current_user, "role", "")
    role = getattr(role, "value", role)

    if str(role).strip().lower() != "admin":
        raise HTTPException(
            status_code=403,
            detail="Admin access required"
        )

    return current_user


def get_model_columns(model):
    return {
        column.name: getattr(model, column.name)
        for column in model.__table__.columns
    }


def serialize_value(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()

    if isinstance(value, Decimal):
        return float(value)

    if isinstance(value, Enum):
        return value.value

    if isinstance(value, UUID):
        return str(value)

    return value


def get_record_status(record, columns):
    status_candidates = [
        "shipment_status",
        "delivery_status",
        "status",
        "order_status"
    ]

    for field in status_candidates:
        if field in columns:
            value = getattr(record, field, None)

            if value is not None:
                return str(
                    getattr(value, "value", value)
                )

    return "Unknown"


def normalize_status(status):
    value = str(status or "").strip().lower()
    value = value.replace("_", " ").replace("-", " ")

    if value in {
        "delivered", "complete", "completed", "received"
    }:
        return "delivered"

    if value in {
        "in transit", "transit", "shipped",
        "dispatched", "out for delivery"
    }:
        return "transit"

    if value in {
        "pending", "processing", "awaiting pickup",
        "confirmed"
    }:
        return "pending"

    if value in {
        "cancelled", "canceled", "failed", "returned"
    }:
        return "cancelled"

    return "unknown"


def serialize_order(order, columns):
    record = {
        name: serialize_value(getattr(order, name, None))
        for name in columns
    }

    record["status"] = get_record_status(order, columns)

    return record


@router.get("")
def get_shipments(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    columns = get_model_columns(Order)

    query = db.query(Order)

    date_field = next(
        (
            columns[name]
            for name in (
                "created_at",
                "order_date",
                "updated_at"
            )
            if name in columns
        ),
        None
    )

    if date_field is not None:
        query = query.order_by(date_field.desc())

    orders = query.all()

    shipments = [
        serialize_order(order, columns)
        for order in orders
    ]

    in_transit = 0
    delivered = 0
    pending = 0

    for shipment in shipments:
        status = normalize_status(shipment.get("status"))

        if status == "transit":
            in_transit += 1
        elif status == "delivered":
            delivered += 1
        elif status == "pending":
            pending += 1

    return {
        "shipments": shipments,
        "summary": {
            "total_shipments": len(shipments),
            "in_transit": in_transit,
            "delivered": delivered,
            "pending": pending
        }
    }


@router.get("/{order_id}")
def get_shipment(
    order_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    columns = get_model_columns(Order)

    if "id" not in columns:
        raise HTTPException(
            status_code=500,
            detail="Order model has no id column"
        )

    order = db.query(Order).filter(
        columns["id"] == order_id
    ).first()

    if order is None:
        raise HTTPException(
            status_code=404,
            detail="Shipment/order not found"
        )

    return serialize_order(order, columns)
