from datetime import date, datetime, time
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.db import get_db, Payment, Order
from backend.auth import get_current_user

router = APIRouter(prefix="/payments", tags=["My Payments"])


def serialize_payment(payment, order):
    amount = payment.amount

    return {
        "id": payment.id,
        "order_id": payment.order_id,
        "order_number": order.order_number,
        "transaction_id": payment.transaction_id,
        "payment_method": payment.payment_method,
        "payment_gateway": payment.payment_gateway,
        "amount": float(amount) if amount is not None else 0.0,
        "payment_status": payment.payment_status,
        "status": payment.payment_status,
        "paid_at": payment.paid_at.isoformat() if payment.paid_at else None,
        "order_payment_status": order.payment_status,
        "order_total": float(order.total_amount)
    }


@router.get("/my")
def get_my_payments(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user)
):
    if start_date and end_date and start_date > end_date:
        raise HTTPException(
            status_code=400,
            detail="Start date cannot be after end date"
        )

    query = (
        db.query(Payment, Order)
        .join(Order, Payment.order_id == Order.id)
        .filter(Order.buyer_id == current_user.id)
    )

    if start_date:
        query = query.filter(
            Payment.paid_at >= datetime.combine(start_date, time.min)
        )

    if end_date:
        query = query.filter(
            Payment.paid_at <= datetime.combine(end_date, time.max)
        )

    results = query.order_by(Payment.id.desc()).all()

    records = [
        serialize_payment(payment, order)
        for payment, order in results
    ]

    successful = sum(
        1 for record in records
        if str(record["status"]).lower() == "success"
    )

    pending = sum(
        1 for record in records
        if str(record["status"]).lower() == "pending"
    )

    total_amount = sum(
        Decimal(str(record["amount"]))
        for record in records
    )

    return {
        "data": records,
        "summary": {
            "total_payments": len(records),
            "successful_payments": successful,
            "pending_payments": pending,
            "total_payment_amount": float(total_amount),
            "currency": "INR"
        }
    }
