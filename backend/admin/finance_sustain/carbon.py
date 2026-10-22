
from datetime import date, datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.db import get_db, Product, User
from backend.auth import get_current_user


router = APIRouter(
    prefix="/api/admin/carbon",
    tags=["Admin Carbon & Sustainability"]
)


def require_admin(
    current_user: User = Depends(get_current_user)
):
    role = getattr(current_user, "role", "")

    if str(getattr(role, "value", role)).lower() != "admin":
        raise HTTPException(
            status_code=403,
            detail="Admin access required"
        )

    return current_user


def serialize_value(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()

    if isinstance(value, Decimal):
        return float(value)

    return value


def serialize_product(product):
    return {
        column.name: serialize_value(
            getattr(product, column.name)
        )
        for column in Product.__table__.columns
    }


@router.get("")
def get_carbon_dashboard(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    products = (
        db.query(Product)
        .order_by(Product.created_at.desc())
        .all()
    )

    records = []

    for product in products:
        records.append({
            **serialize_product(product),
            "record_type": "product",
            "category": "Organic farming" if product.is_organic else "General farming",
            "sustainability_status": (
                "Organic product"
                if product.is_organic
                else "Not assessed"
            ),
            "carbon_emissions": None,
            "carbon_savings": None,
            "emissions_unit": None
        })

    organic_count = sum(
        1 for product in products if product.is_organic
    )

    return {
        "records": records,
        "summary": {
            "total_records": len(records),
            "organic_products": organic_count,
            "non_organic_products": len(products) - organic_count,
            "recorded_emissions": None,
            "recorded_carbon_savings": None,
            "assessment_count": 0,
            "emissions_unit": None,
            "message": (
                "Carbon emissions and savings are not recorded "
                "in the current database schema."
            )
        }
    }


@router.get("/products/{product_id}")
def get_product_sustainability_record(
    product_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    product = (
        db.query(Product)
        .filter(Product.id == product_id)
        .first()
    )

    if product is None:
        raise HTTPException(
            status_code=404,
            detail="Product not found"
        )

    return {
        **serialize_product(product),
        "record_type": "product",
        "category": "Organic farming" if product.is_organic else "General farming",
        "sustainability_status": (
            "Organic product"
            if product.is_organic
            else "Not assessed"
        ),
        "carbon_emissions": None,
        "carbon_savings": None,
        "emissions_unit": None
    }
