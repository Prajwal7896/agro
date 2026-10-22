
from datetime import date, datetime, time
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.db import get_db, Order, OrderItem, User
from backend.auth import get_current_user

from fastapi import APIRouter

router = APIRouter(
    prefix="/api/admin/orders",
    tags=["Admin Orders"]
)

def require_admin(current_user: User = Depends(get_current_user)):
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return current_user


def serialize(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    return value


def get_order_total(order, items):
    total = getattr(order, "total_amount", None)

    if total is None:
        total = getattr(order, "total", None)

    if total is not None:
        return float(total)

    amount = 0.0

    for item in items:
        price = getattr(item, "price", None)
        quantity = getattr(item, "quantity", 0)

        if price is not None:
            amount += float(price) * float(quantity or 0)

    return amount


@router.get("")
def list_orders(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=400,
            detail="Start date cannot be after end date",
        )

    query = db.query(Order)

    created_column = getattr(Order, "created_at", None)

    if created_column is not None:
        if start_date:
            query = query.filter(
                created_column >= datetime.combine(start_date, time.min)
            )

        if end_date:
            query = query.filter(
                created_column <= datetime.combine(end_date, time.max)
            )

        query = query.order_by(created_column.desc())

    orders = query.all()
    records = []
    total_value = 0.0
    pending_count = 0
    completed_count = 0

    for order in orders:
        order_id = getattr(order, "id", None)
        status = getattr(order, "status", "Unknown")
        status_normalized = str(status or "").lower()

        items = []

        if hasattr(Order, "items"):
            items = list(getattr(order, "items", None) or [])
        elif hasattr(OrderItem, "order_id"):
            items = (
                db.query(OrderItem)
                .filter(OrderItem.order_id == order_id)
                .all()
            )

        total = get_order_total(order, items)
        total_value += total

        if any(word in status_normalized for word in (
            "pending", "processing", "placed"
        )):
            pending_count += 1

        if any(word in status_normalized for word in (
            "completed", "delivered", "fulfilled"
        )):
            completed_count += 1

        record = {}

        for column in Order.__table__.columns:
            record[column.name] = serialize(
                getattr(order, column.name, None)
            )

        record["id"] = order_id
        record["status"] = status
        record["total_amount"] = total
        record["items_count"] = len(items)

        customer_id = getattr(order, "user_id", None)
        if customer_id is None:
            customer_id = getattr(order, "buyer_id", None)

        if customer_id is not None:
            customer = db.query(User).filter(
                User.id == customer_id
            ).first()

            record["customer_name"] = (
                customer.full_name if customer else None
            )
            record["customer_email"] = (
                customer.email if customer else None
            )

        records.append(record)

    return {
        "data": records,
        "summary": {
            "total_orders": len(records),
            "pending_orders": pending_count,
            "completed_orders": completed_count,
            "total_order_value": round(total_value, 2),
            "currency": "INR",
        },
    }


@router.get("/{order_id}")
def get_order(
    order_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    order = db.query(Order).filter(Order.id == order_id).first()

    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")

    record = {
        column.name: serialize(getattr(order, column.name, None))
        for column in Order.__table__.columns
    }

    if hasattr(Order, "items"):
        items = list(getattr(order, "items", None) or [])
    else:
        items = (
            db.query(OrderItem)
            .filter(OrderItem.order_id == order_id)
            .all()
        )

    record["items"] = [
        {
            column.name: serialize(getattr(item, column.name, None))
            for column in OrderItem.__table__.columns
        }
        for item in items
    ]

    record["total_amount"] = get_order_total(order, items)

    return record
