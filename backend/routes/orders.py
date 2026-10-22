
from fastapi import APIRouter, Depends, Request, HTTPException
from sqlalchemy.orm import Session
from jose import jwt, JWTError
from sqlalchemy import desc
import os

from backend.db import get_db, Order, OrderItem, Product

router = APIRouter(prefix="/orders", tags=["Orders"])

SECRET_KEY = os.getenv("SECRET_KEY", "your-secret-key")
ALGORITHM = "HS256"


def get_current_user_id(request: Request):
    token = request.cookies.get("access_token")

    if not token:
        raise HTTPException(401, "Please log in.")

    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )
        user_id = payload.get("user_id")

        if user_id is None:
            raise HTTPException(401, "Invalid token.")

        return int(user_id)

    except (JWTError, ValueError, TypeError):
        raise HTTPException(401, "Invalid or expired token.")


@router.get("/my")
def get_my_orders(
    request: Request,
    db: Session = Depends(get_db)
):
    buyer_id = get_current_user_id(request)

    orders = (
        db.query(Order)
        .filter(Order.buyer_id == buyer_id)
        .order_by(desc(Order.ordered_at))
        .all()
    )

    result = []

    for order in orders:
        items = (
            db.query(OrderItem, Product)
            .join(Product, OrderItem.product_id == Product.id)
            .filter(OrderItem.order_id == order.id)
            .all()
        )

        result.append({
            "id": order.id,
            "order_number": order.order_number,
            "total_amount": float(order.total_amount),
            "ordered_at": (
                order.ordered_at.isoformat()
                if order.ordered_at else None
            ),
            "order_status": order.order_status,
            "payment_status": order.payment_status,
            "items": [
                {
                    "product_name": product.name,
                    "quantity": float(item.quantity),
                    "unit_price": float(item.unit_price),
                    "subtotal": float(item.subtotal)
                }
                for item, product in items
            ]
        })

    return result


@router.get("/{order_id}/track")
def track_order(
    order_id: int,
    request: Request,
    db: Session = Depends(get_db)
):
    buyer_id = get_current_user_id(request)

    order = db.query(Order).filter(
        Order.id == order_id,
        Order.buyer_id == buyer_id
    ).first()

    if not order:
        raise HTTPException(404, "Order not found.")

    stages = ["placed", "confirmed", "shipped", "delivered"]

    return {
        "order_number": order.order_number,
        "status": order.order_status,
        "stages": stages,
        "current_stage": (
            stages.index(order.order_status)
            if order.order_status in stages else -1
        )
    }
