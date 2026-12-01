from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from backend.db import get_db, User, Product, Category
from backend.auth import get_current_user

router = APIRouter(prefix="/store/inventory", tags=["My Inventory"])


@router.get("")
def list_inventory(
    search: str | None = Query(default=None, max_length=100),
    category_id: int | None = Query(default=None, ge=1),
    stock_status: str | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = (
        db.query(Product, Category.name.label("category_name"))
        .outerjoin(Category, Product.category_id == Category.id)
        .filter(Product.farmer_id == current_user.id)
    )

    if category_id is not None:
        query = query.filter(Product.category_id == category_id)

    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(
            or_(
                Product.name.ilike(pattern),
                Category.name.ilike(pattern),
            )
        )

    rows = query.order_by(Product.id.desc()).all()
    records = []

    for product, category_name in rows:
        stock = float(product.stock) if product.stock is not None else None

        if stock is None:
            status = "unknown"
        elif stock <= 0:
            status = "out"
        else:
            status = "in"

        if stock_status and status != stock_status.lower():
            continue

        records.append({
            "id": product.id,
            "product_id": product.id,
            "name": product.name,
            "product_name": product.name,
            "farmer_id": product.farmer_id,
            "category_id": product.category_id,
            "category_name": category_name,
            "category": category_name,
            "quantity": float(product.quantity) if product.quantity is not None else None,
            "stock": stock,
            "stock_quantity": stock,
            "price": float(product.price) if product.price is not None else None,
            "status": product.status,
            "stock_status": status,
            "expiry_date": product.expiry_date.isoformat() if product.expiry_date else None,
            "created_at": product.created_at.isoformat() if product.created_at else None,
        })

    return {"data": records, "total": len(records)}


@router.get("/summary")
def inventory_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    products = (
        db.query(Product)
        .filter(Product.farmer_id == current_user.id)
        .all()
    )

    known_stock = [
        float(p.stock) for p in products if p.stock is not None
    ]

    return {
        "total_records": len(products),
        "total_units": sum(known_stock),
        "in_stock": sum(1 for stock in known_stock if stock > 0),
        "out_of_stock": sum(1 for stock in known_stock if stock <= 0),
        "unknown_stock": len(products) - len(known_stock),
    }


@router.get("/{product_id}")
def inventory_product_details(
    product_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = (
        db.query(Product, Category.name.label("category_name"))
        .outerjoin(Category, Product.category_id == Category.id)
        .filter(
            Product.id == product_id,
            Product.farmer_id == current_user.id,
        )
        .first()
    )

    if result is None:
        raise HTTPException(status_code=404, detail="Inventory product not found")

    product, category_name = result

    return {
        "id": product.id,
        "name": product.name,
        "farmer_id": product.farmer_id,
        "category_id": product.category_id,
        "category_name": category_name,
        "quantity": float(product.quantity) if product.quantity is not None else None,
        "stock": float(product.stock) if product.stock is not None else None,
        "price": float(product.price) if product.price is not None else None,
        "status": product.status,
        "expiry_date": product.expiry_date.isoformat() if product.expiry_date else None,
        "created_at": product.created_at.isoformat() if product.created_at else None,
    }
