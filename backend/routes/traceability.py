from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import desc

from backend.auth import get_current_user
from backend.db import get_db, Product, Order, OrderItem, Address

router = APIRouter(prefix="/traceability", tags=["My Traceability"])


def iso(value):
    return value.isoformat() if value is not None else None


def make_record(product, record_type, order=None, item=None, address=None):
    events = []

    if product.created_at:
        events.append({
            "event": "Product listing created",
            "date": iso(product.created_at),
        })

    if product.harvest_date:
        events.append({
            "event": "Recorded harvest date",
            "date": iso(product.harvest_date),
        })

    if order and order.ordered_at:
        events.append({
            "event": "Order placed",
            "date": iso(order.ordered_at),
        })

    if order and order.order_status:
        events.append({
            "event": "Recorded order status: " + str(order.order_status),
            "date": iso(order.ordered_at),
        })

    destination = None
    if address:
        destination = ", ".join(
            str(value).strip()
            for value in (
                address.address_line_1,
                address.address_line_2,
                address.city,
                address.district,
                address.state,
                address.pincode,
                address.country,
            )
            if value and str(value).strip()
        )

    return {
        "id": product.id,
        "record_id": (
            f"product-{product.id}-order-{order.id}"
            if order else f"product-{product.id}"
        ),
        "product_id": product.id,
        "product_name": product.name,
        "record_type": record_type,
        "description": product.description,
        "quantity": float(product.quantity or 0),
        "unit": product.unit,
        "price": float(product.price or 0),
        "stock": float(product.stock or 0),
        "origin": product.location,
        "location": product.location,
        "is_organic": bool(product.is_organic),
        "harvest_date": iso(product.harvest_date),
        "expiry_date": iso(product.expiry_date),
        "product_status": (
            getattr(product.status, "value", product.status)
            if product.status is not None else None
        ),
        "order_id": order.id if order else None,
        "order_number": order.order_number if order else None,
        "order_status": (
            getattr(order.order_status, "value", order.order_status)
            if order else None
        ),
        "payment_status": (
            getattr(order.payment_status, "value", order.payment_status)
            if order else None
        ),
        "ordered_at": iso(order.ordered_at) if order else None,
        "destination": destination,
        "amount": (
            float(item.subtotal or 0)
            if item else None
        ),
        "status": (
            getattr(order.order_status, "value", order.order_status)
            if order else "Not recorded"
        ),
        "verification_status": "Not recorded",
        "verified": False,
        "is_flagged": False,
        "timeline": events,
    }


@router.get("/my")
def get_my_traceability(
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    records = []

    # Products listed by the signed-in user.
    owned_products = (
        db.query(Product)
        .filter(Product.farmer_id == current_user.id)
        .order_by(desc(Product.created_at))
        .all()
    )

    for product in owned_products:
        records.append(
            make_record(product, "My product listing")
        )

    # Products purchased by the signed-in user.
    purchased_items = (
        db.query(Product, Order, OrderItem)
        .join(OrderItem, OrderItem.product_id == Product.id)
        .join(Order, Order.id == OrderItem.order_id)
        .filter(Order.buyer_id == current_user.id)
        .order_by(desc(Order.ordered_at))
        .all()
    )

    for product, order, item in purchased_items:
        address = (
            db.query(Address)
            .filter(
                Address.id == order.address_id,
                Address.user_id == current_user.id,
            )
            .first()
        )

        records.append(
            make_record(
                product,
                "Purchased product",
                order,
                item,
                address,
            )
        )

    # Orders containing products sold by the signed-in user.
    sold_items = (
        db.query(Product, Order, OrderItem)
        .join(OrderItem, OrderItem.product_id == Product.id)
        .join(Order, Order.id == OrderItem.order_id)
        .filter(OrderItem.farmer_id == current_user.id)
        .order_by(desc(Order.ordered_at))
        .all()
    )

    for product, order, item in sold_items:
        address = (
            db.query(Address)
            .filter(
                Address.id == order.address_id,
                Address.user_id == order.buyer_id,
            )
            .first()
        )

        records.append(
            make_record(
                product,
                "My product sale",
                order,
                item,
                address,
            )
        )

    verified_count = sum(1 for record in records if record["verified"])
    flagged_count = sum(1 for record in records if record["is_flagged"])

    progress_count = sum(
        1 for record in records
        if str(record["status"]).lower() in (
            "shipped", "in_transit", "out_for_delivery"
        )
    )

    return {
        "records": records,
        "summary": {
            "total_records": len(records),
            "verified_records": verified_count,
            "in_progress": progress_count,
            "flagged_records": flagged_count,
        },
    }
