
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.db import get_db, Product, User
from backend.auth import get_current_user


router = APIRouter(
    prefix="/api/admin/traceability",
    tags=["Admin Traceability"]
)


def require_admin(current_user: User = Depends(get_current_user)):
    role = getattr(current_user, "role", "")
    role = getattr(role, "value", role)

    if str(role).strip().lower() != "admin":
        raise HTTPException(
            status_code=403,
            detail="Admin access required"
        )

    return current_user


def get_columns(model):
    return {
        column.name: getattr(model, column.name)
        for column in model.__table__.columns
    }


def serialize_value(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()

    if isinstance(value, Decimal):
        return float(value)

    if isinstance(value, Enum):
        return value.value

    if isinstance(value, UUID):
        return str(value)

    return value


def get_value(record, candidates, default=None):
    for field in candidates:
        value = getattr(record, field, None)
        if value is not None:
            return value

    return default


def normalize_status(value):
    status = str(value or "").strip().lower()
    status = status.replace("_", " ").replace("-", " ")

    if status in {
        "verified", "approved", "authentic",
        "complete", "completed"
    }:
        return "verified"

    if status in {
        "in progress", "processing", "in transit",
        "pending", "growing", "harvesting"
    }:
        return "progress"

    if status in {
        "flagged", "rejected", "invalid",
        "failed", "recalled", "disputed"
    }:
        return "flagged"

    return "unknown"


def serialize_product(product, columns):
    record = {
        name: serialize_value(getattr(product, name, None))
        for name in columns
    }

    record["status"] = str(
        getattr(
            get_value(
                product,
                ["traceability_status", "verification_status", "status"],
                "Unknown"
            ),
            "value",
            get_value(
                product,
                ["traceability_status", "verification_status", "status"],
                "Unknown"
            )
        )
    )

    return record


def is_verified(record):
    for field in ("verified", "is_verified", "verification_passed"):
        if field in record:
            value = record[field]

            if value is True or value == 1:
                return True

            if isinstance(value, str):
                return value.strip().lower() in {
                    "true", "yes", "verified", "approved", "1"
                }

            return False

    status = normalize_status(record.get("status"))
    return status == "verified"


def is_flagged(record):
    for field in ("is_flagged", "flagged", "has_issue", "is_recalled"):
        if field in record:
            value = record[field]

            if value is True or value == 1:
                return True

            if isinstance(value, str):
                return value.strip().lower() in {
                    "true", "yes", "flagged", "1"
                }

            return False

    return normalize_status(record.get("status")) == "flagged"


@router.get("")
def list_traceability_records(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    columns = get_columns(Product)

    date_column = next(
        (
            columns[field]
            for field in ("created_at", "updated_at", "id")
            if field in columns
        ),
        None
    )

    query = db.query(Product)

    if date_column is not None:
        query = query.order_by(date_column.desc())

    products = query.all()

    records = [
        serialize_product(product, columns)
        for product in products
    ]

    verified_count = sum(is_verified(record) for record in records)
    flagged_count = sum(is_flagged(record) for record in records)
    progress_count = sum(
        normalize_status(record.get("status")) == "progress"
        for record in records
    )

    return {
        "records": records,
        "summary": {
            "total_records": len(records),
            "verified_records": verified_count,
            "in_progress": progress_count,
            "flagged_records": flagged_count
        }
    }


@router.get("/{product_id}")
def get_traceability_record(
    product_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    columns = get_columns(Product)

    if "id" not in columns:
        raise HTTPException(
            status_code=500,
            detail="Product model has no id column"
        )

    product = db.query(Product).filter(
        columns["id"] == product_id
    ).first()

    if product is None:
        raise HTTPException(
            status_code=404,
            detail="Product not found"
        )

    return serialize_product(product, columns)
