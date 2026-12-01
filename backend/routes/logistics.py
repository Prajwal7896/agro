from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import desc, or_

from backend.auth import get_current_user
from backend.db import get_db, Order, OrderItem, Address

router = APIRouter(prefix="/logistics", tags=["My Logistics"])


@router.get("/my")
def get_my_logistics(
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    orders = (
        db.query(Order)
        .outerjoin(OrderItem, OrderItem.order_id == Order.id)
        .filter(
            or_(
                Order.buyer_id == current_user.id,
                OrderItem.farmer_id == current_user.id,
            )
        )
        .distinct()
        .order_by(desc(Order.ordered_at))
        .all()
    )

    records = []

    for order in orders:
        is_buyer = order.buyer_id == current_user.id

        seller_items = (
            db.query(OrderItem)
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

        destination_parts = []
        if address:
            destination_parts = [
                address.address_line_1,
                address.address_line_2,
                address.city,
                address.district,
                address.state,
                address.pincode,
                address.country,
            ]

        records.append({
            "id": order.id,
            "order_id": order.id,
            "order_number": order.order_number,
            "record_type": (
                "Buyer delivery" if is_buyer else "Seller fulfilment"
            ),
            "customer_name": address.full_name if address else None,
            "destination": ", ".join(
                str(part).strip()
                for part in destination_parts
                if part and str(part).strip()
            ) or None,
            "status": order.order_status,
            "order_status": order.order_status,
            "payment_status": order.payment_status,
            "amount": (
                float(order.total_amount)
                if is_buyer
                else sum(float(item.subtotal) for item in seller_items)
            ),
            "ordered_at": (
                order.ordered_at.isoformat()
                if order.ordered_at else None
            ),
        })

    return {
        "shipments": records,
        "summary": {
            "total_shipments": len(records),
            "in_transit": sum(
                1 for r in records
                if str(r["status"]).lower() in (
                    "shipped", "in_transit", "out_for_delivery"
                )
            ),
            "delivered": sum(
                1 for r in records
                if str(r["status"]).lower() == "delivered"
            ),
            "pending": sum(
                1 for r in records
                if str(r["status"]).lower() in (
                    "placed", "confirmed", "pending"
                )
            ),
        },
    }
