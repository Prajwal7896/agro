from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import desc

from backend.auth import get_current_user
from backend.db import (
    get_db,
    User,
    Order,
    OrderItem,
    Product,
    Address,
)

router = APIRouter(prefix="/orders", tags=["My Orders"])


@router.get("/my")
def get_my_orders(
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    orders = (
        db.query(Order)
        .filter(Order.buyer_id == current_user.id)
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
                    "subtotal": float(item.subtotal),
                }
                for item, product in items
            ],
        })

    return result


@router.get("/sales")
def get_my_sales(
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    orders = (
        db.query(Order)
        .join(OrderItem, OrderItem.order_id == Order.id)
        .filter(OrderItem.farmer_id == current_user.id)
        .distinct()
        .order_by(desc(Order.ordered_at))
        .all()
    )

    result = []

    for order in orders:
        items = (
            db.query(OrderItem, Product)
            .join(Product, OrderItem.product_id == Product.id)
            .filter(
                OrderItem.order_id == order.id,
                OrderItem.farmer_id == current_user.id,
            )
            .all()
        )

        address = (
            db.query(Address)
            .filter(
                Address.id == order.address_id,
                Address.user_id == order.buyer_id,
            )
            .first()
        )

        result.append({
            "id": order.id,
            "order_number": order.order_number,
            "ordered_at": (
                order.ordered_at.isoformat()
                if order.ordered_at else None
            ),
            "order_status": order.order_status,
            "payment_status": order.payment_status,
            "seller_subtotal": sum(
                (float(item.subtotal) for item, _ in items),
                0.0,
            ),
            "customer": (
                {
                    "name": address.full_name,
                    "phone": address.phone,
                    "address_line_1": address.address_line_1,
                    "address_line_2": address.address_line_2,
                    "city": address.city,
                    "district": address.district,
                    "state": address.state,
                    "pincode": address.pincode,
                    "country": address.country,
                }
                if address else None
            ),
            "items": [
                {
                    "product_id": product.id,
                    "product_name": product.name,
                    "quantity": float(item.quantity),
                    "unit_price": float(item.unit_price),
                    "subtotal": float(item.subtotal),
                }
                for item, product in items
            ],
        })

    return result


@router.get("/{order_id}/track")
def track_order(
    order_id: int,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = (
        db.query(Order)
        .filter(
            Order.id == order_id,
            Order.buyer_id == current_user.id,
        )
        .first()
    )

    if not order:
        from fastapi import HTTPException
        raise HTTPException(404, "Order not found.")

    stages = ["placed", "confirmed", "shipped", "delivered"]

    return {
        "order_number": order.order_number,
        "status": order.order_status,
        "stages": stages,
        "current_stage": (
            stages.index(order.order_status)
            if order.order_status in stages else -1
        ),
    }
