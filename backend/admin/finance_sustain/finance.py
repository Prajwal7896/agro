
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.db import get_db, Payment, Order, User
from backend.auth import get_current_user


router = APIRouter(
    prefix="/api/admin/finance",
    tags=["Admin Finance"]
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


def get_columns(model):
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


def serialize_record(record, columns):
    return {
        name: serialize_value(getattr(record, name, None))
        for name in columns
    }


def get_field_value(record, candidates):
    for field in candidates:
        value = getattr(record, field, None)

        if value is not None:
            return value

    return None


def normalize_status(value):
    value = getattr(value, "value", value)
    return str(value or "").strip().lower().replace("_", " ").replace("-", " ")


def get_amount(record):
    value = get_field_value(
        record,
        [
            "amount",
            "total_amount",
            "payment_amount",
            "paid_amount",
            "grand_total",
            "total_price"
        ]
    )

    try:
        return Decimal(str(value)) if value is not None else Decimal("0")
    except Exception:
        return Decimal("0")


def get_status(record):
    return normalize_status(
        get_field_value(
            record,
            [
                "payment_status",
                "transaction_status",
                "status",
                "state"
            ]
        )
    )


def get_payment_category(status):
    if status in {
        "paid",
        "success",
        "successful",
        "completed",
        "complete",
        "captured"
    }:
        return "successful"

    if status in {
        "pending",
        "processing",
        "initiated",
        "awaiting payment"
    }:
        return "pending"

    if status in {
        "failed",
        "failure",
        "cancelled",
        "canceled",
        "declined"
    }:
        return "failed"

    if status in {"refunded", "refund"}:
        return "refunded"

    return "other"


def get_date_column(columns):
    for field in (
        "created_at",
        "payment_date",
        "transaction_date",
        "paid_at",
        "updated_at"
    ):
        if field in columns:
            return columns[field]

    return None


@router.get("")
def get_finance_dashboard(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    payment_columns = get_columns(Payment)
    payments_query = db.query(Payment)

    date_column = get_date_column(payment_columns)

    if date_column is not None:
        payments_query = payments_query.order_by(date_column.desc())

    payments = payments_query.all()

    total_payments = len(payments)
    successful_payments = 0
    pending_payments = 0
    failed_payments = 0
    refunded_payments = 0

    total_revenue = Decimal("0")
    total_refunds = Decimal("0")

    transactions = []

    for payment in payments:
        record = serialize_record(payment, payment_columns)
        status = get_status(payment)
        category = get_payment_category(status)
        amount = get_amount(payment)

        record["status"] = status or "unknown"
        record["category"] = category
        record["amount"] = float(amount)

        if category == "successful":
            successful_payments += 1
            total_revenue += amount

        elif category == "pending":
            pending_payments += 1

        elif category == "failed":
            failed_payments += 1

        elif category == "refunded":
            refunded_payments += 1
            total_refunds += amount

        transactions.append(record)

    order_columns = get_columns(Order)
    orders = db.query(Order).all()

    order_total_field = next(
        (
            field
            for field in (
                "total_amount",
                "grand_total",
                "total_price",
                "amount"
            )
            if field in order_columns
        ),
        None
    )

    total_order_value = Decimal("0")

    if order_total_field:
        for order in orders:
            value = getattr(order, order_total_field, None)

            if value is not None:
                try:
                    total_order_value += Decimal(str(value))
                except Exception:
                    pass

    return {
        "summary": {
            "total_revenue": float(total_revenue),
            "total_payments": total_payments,
            "successful_payments": successful_payments,
            "pending_payments": pending_payments,
            "failed_payments": failed_payments,
            "refunded_payments": refunded_payments,
            "total_refunds": float(total_refunds),
            "net_revenue": float(total_revenue - total_refunds),
            "total_orders": len(orders),
            "total_order_value": float(total_order_value),
            "currency": "INR"
        },
        "transactions": transactions
    }


@router.get("/transactions")
def get_finance_transactions(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    columns = get_columns(Payment)
    query = db.query(Payment)

    date_column = get_date_column(columns)

    if date_column is not None:
        query = query.order_by(date_column.desc())

    payments = query.all()

    return {
        "transactions": [
            {
                **serialize_record(payment, columns),
                "status": get_status(payment) or "unknown",
                "category": get_payment_category(get_status(payment)),
                "amount": float(get_amount(payment))
            }
            for payment in payments
        ]
    }


@router.get("/transactions/{payment_id}")
def get_finance_transaction(
    payment_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    columns = get_columns(Payment)

    if "id" not in columns:
        raise HTTPException(
            status_code=500,
            detail="Payment model has no id column"
        )

    payment = (
        db.query(Payment)
        .filter(columns["id"] == payment_id)
        .first()
    )

    if payment is None:
        raise HTTPException(
            status_code=404,
            detail="Transaction not found"
        )

    return {
        **serialize_record(payment, columns),
        "status": get_status(payment) or "unknown",
        "category": get_payment_category(get_status(payment)),
        "amount": float(get_amount(payment))
    }
