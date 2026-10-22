
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from backend.db import get_db, User, Product, Category
from backend.auth import get_current_user

router = APIRouter(prefix="/admin/farms", tags=["Admin Farms"])


def require_admin(current_user: User = Depends(get_current_user)):
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return current_user


@router.get("")
def list_farms(
    search: str | None = Query(default=None, max_length=100),
    farmer_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    query = (
        db.query(
            User.id.label("farmer_id"),
            User.full_name.label("farmer_name"),
            User.email.label("email"),
            User.phone.label("phone"),
            func.count(func.distinct(Product.id)).label("product_count"),
            func.coalesce(func.sum(Product.stock), 0).label("total_stock"),
        )
        .outerjoin(Product, Product.farmer_id == User.id)
        .filter(User.role == "farmer")
    )

    if farmer_id is not None:
        query = query.filter(User.id == farmer_id)

    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(
            or_(
                User.full_name.ilike(pattern),
                User.email.ilike(pattern),
                User.phone.ilike(pattern),
            )
        )

    rows = (
        query.group_by(User.id, User.full_name, User.email, User.phone)
        .order_by(User.full_name)
        .all()
    )

    return {
        "data": [
            {
                "id": row.farmer_id,
                "farmer_id": row.farmer_id,
                "name": row.farmer_name,
                "farmer_name": row.farmer_name,
                "email": row.email,
                "phone": row.phone,
                "product_count": row.product_count,
                "total_stock": int(row.total_stock or 0),
            }
            for row in rows
        ],
        "total": len(rows),
    }


@router.get("/summary")
def farm_summary(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    total_farmers = (
        db.query(func.count(User.id))
        .filter(User.role == "farmer")
        .scalar()
        or 0
    )

    total_products = db.query(func.count(Product.id)).scalar() or 0

    total_stock = (
        db.query(func.coalesce(func.sum(Product.stock), 0)).scalar() or 0
    )

    category_count = db.query(func.count(Category.id)).scalar() or 0

    return {
        "total_farmers": total_farmers,
        "total_products": total_products,
        "total_stock": int(total_stock),
        "category_count": category_count,
    }


@router.get("/{farmer_id}")
def get_farmer_details(
    farmer_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    farmer = (
        db.query(User)
        .filter(User.id == farmer_id, User.role == "farmer")
        .first()
    )

    if farmer is None:
        raise HTTPException(status_code=404, detail="Farmer not found")

    products = (
        db.query(Product)
        .filter(Product.farmer_id == farmer_id)
        .order_by(Product.created_at.desc())
        .all()
    )

    return {
        "farmer": {
            "id": farmer.id,
            "full_name": farmer.full_name,
            "email": farmer.email,
            "phone": farmer.phone,
        },
        "products": [
            {
                "id": product.id,
                "name": product.name,
                "category_id": product.category_id,
                "quantity": product.quantity,
                "price": float(product.price or 0),
                "stock": product.stock,
                "status": product.status,
                "expiry_date": (
                    product.expiry_date.isoformat()
                    if product.expiry_date
                    else None
                ),
                "created_at": (
                    product.created_at.isoformat()
                    if product.created_at
                    else None
                ),
            }
            for product in products
        ],
        "product_count": len(products),
    }
