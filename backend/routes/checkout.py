from decimal import Decimal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.db import (
    get_db,
    Cart,
    CartItem,
    Product,
    Address,
    Order,
    OrderItem,
    Payment,
)

router = APIRouter(prefix="/checkout", tags=["Checkout"])


class CheckoutRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    phone: str = Field(pattern=r"^[0-9]{10}$")
    address_line_1: str = Field(min_length=5, max_length=255)
    address_line_2: str | None = None
    city: str
    district: str
    state: str
    pincode: str = Field(pattern=r"^[0-9]{6}$")
    country: str = "India"
    payment_method: str = "COD"


@router.post("")
def create_order(
    data: CheckoutRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    user_id = request.session.get("user_id")

    if not user_id:
        raise HTTPException(
            status_code=401,
            detail="Please log in before placing an order.",
        )

    payment_method = data.payment_method.strip().upper()

    if payment_method != "COD":
        raise HTTPException(
            status_code=400,
            detail=(
                f"{payment_method} payments are not available yet. "
                "Please select Cash on Delivery."
            ),
        )

    try:
        cart = (
            db.query(Cart)
            .filter(Cart.user_id == user_id)
            .with_for_update()
            .first()
        )

        if not cart:
            raise HTTPException(status_code=400, detail="Your cart is empty.")

        cart_items = (
            db.query(CartItem)
            .filter(CartItem.cart_id == cart.id)
            .with_for_update()
            .all()
        )

        if not cart_items:
            raise HTTPException(status_code=400, detail="Your cart is empty.")

        subtotal = Decimal("0.00")
        order_items_data = []

        for cart_item in cart_items:
            product = (
                db.query(Product)
                .filter(Product.id == cart_item.product_id)
                .with_for_update()
                .first()
            )

            if not product:
                raise HTTPException(
                    status_code=400,
                    detail=f"Product {cart_item.product_id} no longer exists.",
                )

            if product.status != "Available":
                raise HTTPException(
                    status_code=400,
                    detail=f"{product.name} is currently unavailable.",
                )

            quantity = Decimal(str(cart_item.quantity))
            stock = Decimal(str(product.stock or 0))

            if quantity <= 0 or quantity > stock:
                raise HTTPException(
                    status_code=400,
                    detail=f"Insufficient stock for {product.name}.",
                )

            unit_price = Decimal(str(product.price))
            item_subtotal = quantity * unit_price
            subtotal += item_subtotal

            order_items_data.append({
                "product_id": product.id,
                "farmer_id": product.farmer_id,
                "quantity": quantity,
                "unit_price": unit_price,
                "subtotal": item_subtotal,
                "product": product,
            })

        address = Address(
            user_id=user_id,
            full_name=data.full_name,
            phone=data.phone,
            address_line_1=data.address_line_1,
            address_line_2=data.address_line_2,
            city=data.city,
            district=data.district,
            state=data.state,
            pincode=data.pincode,
            country=data.country,
        )

        db.add(address)
        db.flush()

        shipping_cost = Decimal("0.00")
        total_amount = subtotal + shipping_cost

        order = Order(
            order_number=f"AG-{uuid4().hex[:12].upper()}",
            buyer_id=user_id,
            address_id=address.id,
            subtotal=subtotal,
            shipping_cost=shipping_cost,
            total_amount=total_amount,
            payment_status="pending",
            order_status="placed",
        )

        db.add(order)
        db.flush()

        payment = Payment(
            order_id=order.id,
            payment_method="cod",
            payment_gateway="Cash on Delivery",
            amount=total_amount,
            payment_status="pending",
        )
        db.add(payment)

        for item_data in order_items_data:
            product = item_data["product"]

            order_item = OrderItem(
                order_id=order.id,
                product_id=item_data["product_id"],
                farmer_id=item_data["farmer_id"],
                quantity=item_data["quantity"],
                unit_price=item_data["unit_price"],
                subtotal=item_data["subtotal"],
            )

            db.add(order_item)
            product.stock = (
                Decimal(str(product.stock or 0)) - item_data["quantity"]
            )

        for cart_item in cart_items:
            db.delete(cart_item)

        db.commit()

        return {
            "message": "Order placed successfully.",
            "order_id": order.id,
            "order_number": order.order_number,
            "subtotal": str(subtotal),
            "shipping_cost": str(shipping_cost),
            "total_amount": str(total_amount),
            "payment_status": order.payment_status,
            "payment_method": "COD",
            "order_status": order.order_status,
        }

    except HTTPException:
        db.rollback()
        raise
    except Exception as exc:
        import logging
        logging.exception("Checkout failed: %s", exc)
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to place order. Please try again.",
        )
