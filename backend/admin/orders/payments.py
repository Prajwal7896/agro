
from datetime import date, datetime, time
from decimal import Decimal
from enum import Enum

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from backend.db import get_db, Payment, User
from backend.auth import get_current_user

router = APIRouter(
    prefix="/api/admin/payments",
    tags=["Admin Payments"]
)


def require_admin(current_user: User = Depends(get_current_user)):
    if str(getattr(current_user, "role", "")).lower() != "admin":
        raise HTTPException(
            status_code=403,
            detail="Admin access required"
        )
    return current_user


def serialize(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, Enum):
        return value.value
    return value


def model_columns(model):
    return {column.name for column in model.__table__.columns}


def get_field(record, names, default=None):
    for name in names:
        value = getattr(record, name, None)
        if value is not None:
            return value
    return default


def get_status(payment):
    return str(
        get_field(
            payment,
            ["status", "payment_status", "transaction_status", "state"],
            "Unknown"
        )
    )


def get_amount(payment):
    value = get_field(
        payment,
        ["amount", "total_amount", "payment_amount", "paid_amount"]
    )

    if value is None:
        return 0.0

    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def status_category(status):
    value = str(status or "").strip().lower()

    if any(word in value for word in (
        "success", "paid", "completed", "settled", "captured"
    )):
        return "successful"

    if any(word in value for word in (
        "pending", "processing", "initiated", "awaiting", "authorized"
    )):
        return "pending"

    return "other"


def payment_date_column():
    available = model_columns(Payment)

    for name in (
        "created_at",
        "payment_date",
        "transaction_date",
        "date",
        "timestamp"
    ):
        if name in available:
            return getattr(Payment, name)

    return None


def serialize_payment(payment):
    record = {
        column.name: serialize(getattr(payment, column.name, None))
        for column in Payment.__table__.columns
    }

    record["status"] = get_status(payment)
    record["amount"] = get_amount(payment)

    return record


@router.get("")
def list_payments(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=400,
            detail="Start date cannot be after end date"
        )

    query = db.query(Payment)
    date_column = payment_date_column()

    if date_column is not None:
        if start_date:
            query = query.filter(
                date_column >= datetime.combine(start_date, time.min)
            )

        if end_date:
            query = query.filter(
                date_column <= datetime.combine(end_date, time.max)
            )

        query = query.order_by(date_column.desc())

    payments = query.all()

    records = []
    total_amount = 0.0
    successful_count = 0
    pending_count = 0

    for payment in payments:
        status = get_status(payment)
        amount = get_amount(payment)
        category = status_category(status)

        total_amount += amount

        if category == "successful":
            successful_count += 1
        elif category == "pending":
            pending_count += 1

        records.append(serialize_payment(payment))

    return {
        "data": records,
        "summary": {
            "total_payments": len(records),
            "successful_payments": successful_count,
            "pending_payments": pending_count,
            "total_payment_amount": round(total_amount, 2),
            "currency": "INR"
        }
    }


@router.get("/{payment_id}")
def get_payment(
    payment_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    if "id" not in model_columns(Payment):
        raise HTTPException(
            status_code=500,
            detail="Payment model has no id column"
        )

    payment = (
        db.query(Payment)
        .filter(Payment.id == payment_id)
        .first()
    )

    if payment is None:
        raise HTTPException(
            status_code=404,
            detail="Payment not found"
        )

    return serialize_payment(payment)
