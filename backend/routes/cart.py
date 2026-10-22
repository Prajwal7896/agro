
from decimal import Decimal
import traceback

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.db import get_db, Cart, CartItem, Product

router = APIRouter(prefix="/cart", tags=["Cart"])


class AddToCartRequest(BaseModel):
    product_id: int
    quantity: Decimal = Field(gt=0)


@router.post("/items")
def add_to_cart(
    data: AddToCartRequest,
    request: Request,
    db: Session = Depends(get_db)
):
    user_id = request.session.get("user_id")

    if not user_id:
        raise HTTPException(
            status_code=401,
            detail="Please log in before adding products to your cart."
        )

    try:
        product = db.query(Product).filter(
            Product.id == data.product_id
        ).first()

        if not product:
            raise HTTPException(
                status_code=404,
                detail="Product not found."
            )

        if product.status != "Available":
            raise HTTPException(
                status_code=400,
                detail="This product is not currently available."
            )

        quantity = data.quantity
        stock = Decimal(str(product.stock or 0))

        if quantity > stock:
            raise HTTPException(
                status_code=400,
                detail="Requested quantity exceeds available stock."
            )

        cart = db.query(Cart).filter(
            Cart.user_id == user_id
        ).first()

        if not cart:
            cart = Cart(user_id=user_id)
            db.add(cart)
            db.flush()

        item = db.query(CartItem).filter(
            CartItem.cart_id == cart.id,
            CartItem.product_id == product.id
        ).first()

        existing_quantity = (
            Decimal(str(item.quantity)) if item else Decimal("0")
        )
        new_quantity = existing_quantity + quantity

        if new_quantity > stock:
            raise HTTPException(
                status_code=400,
                detail="Total cart quantity exceeds available stock."
            )

        unit_price = Decimal(str(product.price))

        if item:
            item.quantity = new_quantity
            item.unit_price = unit_price
            item.subtotal = new_quantity * unit_price
        else:
            item = CartItem(
                cart_id=cart.id,
                product_id=product.id,
                quantity=new_quantity,
                unit_price=unit_price,
                subtotal=new_quantity * unit_price
            )
            db.add(item)

        db.commit()
        db.refresh(item)

        return {
            "message": "Product added to cart successfully.",
            "cart_id": cart.id,
            "item_id": item.id,
            "product_id": item.product_id,
            "quantity": str(item.quantity),
            "unit_price": str(item.unit_price),
            "subtotal": str(item.subtotal)
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as e:
        db.rollback()
        traceback.print_exc()
        print("CART SAVE ERROR:", repr(e))

        raise HTTPException(
            status_code=500,
            detail="Unable to save the cart item. Check the server terminal."
        )

@router.get("")
def get_cart(
    request: Request,
    db: Session = Depends(get_db)
):
    user_id = request.session.get("user_id")

    if not user_id:
        raise HTTPException(
            status_code=401,
            detail="Please log in to view your cart."
        )

    cart = db.query(Cart).filter(
        Cart.user_id == user_id
    ).first()

    if not cart:
        return {
            "items": [],
            "total": "0.00"
        }

    items = db.query(CartItem, Product).join(
        Product,
        CartItem.product_id == Product.id
    ).filter(
        CartItem.cart_id == cart.id
    ).all()

    result = []
    total = Decimal("0.00")

    for item, product in items:
        subtotal = Decimal(str(item.quantity)) * Decimal(
            str(item.unit_price)
        )
        total += subtotal

        result.append({
            "item_id": item.id,
            "product_id": product.id,
            "product_name": getattr(product, "name", f"Product #{product.id}"),
            "quantity": str(item.quantity),
            "unit_price": str(item.unit_price),
            "subtotal": str(subtotal)
        })

    return {
        "items": result,
        "total": str(total)
    }