
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, case, cast, Date
from sqlalchemy.orm import Session

from backend.db import (
    get_db,
    User,
    Product,
    Category,
    Order,
    OrderItem,
    Payment,
    Feedback,
)
from backend.auth import get_current_user

router = APIRouter(prefix="/admin/reports", tags=["Admin Analytics"])
    
def require_admin(current_user: User = Depends(get_current_user)):
    if current_user.role != "admin":
        raise HTTPException(status_code=403, detail="Admin access required")
    return current_user


def serialize_rows(rows):
    return [
        {
            key: float(value) if hasattr(value, "as_integer_ratio") else value
            for key, value in row.items()
        }
        for row in rows
    ]


@router.get("/overview")
def overview(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    total_users = db.query(func.count(User.id)).scalar() or 0
    total_buyers = (
        db.query(func.count(User.id)).filter(User.role == "buyer").scalar() or 0
    )
    total_farmers = (
        db.query(func.count(User.id)).filter(User.role == "farmer").scalar() or 0
    )
    total_products = db.query(func.count(Product.id)).scalar() or 0
    total_orders = db.query(func.count(Order.id)).scalar() or 0
    total_feedback = db.query(func.count(Feedback.id)).scalar() or 0

    paid_revenue = (
        db.query(func.coalesce(func.sum(Order.total_amount), 0))
        .filter(Order.payment_status == "paid")
        .scalar()
    )

    pending_orders = (
        db.query(func.count(Order.id))
        .filter(Order.order_status.in_(["placed", "confirmed"]))
        .scalar()
        or 0
    )
    cancelled_orders = (
        db.query(func.count(Order.id))
        .filter(Order.order_status == "cancelled")
        .scalar()
        or 0
    )
    open_feedback = (
        db.query(func.count(Feedback.id))
        .filter(Feedback.status.in_(["Open", "In Progress"]))
        .scalar()
        or 0
    )
    low_stock = (
        db.query(func.count(Product.id))
        .filter(Product.stock <= 10, Product.stock > 0)
        .scalar()
        or 0
    )
    out_of_stock = (
        db.query(func.count(Product.id))
        .filter(Product.stock <= 0)
        .scalar()
        or 0
    )

    return {
        "total_users": total_users,
        "total_buyers": total_buyers,
        "total_farmers": total_farmers,
        "total_products": total_products,
        "total_orders": total_orders,
        "paid_revenue": float(paid_revenue or 0),
        "pending_orders": pending_orders,
        "cancelled_orders": cancelled_orders,
        "total_feedback": total_feedback,
        "open_feedback": open_feedback,
        "low_stock_products": low_stock,
        "out_of_stock_products": out_of_stock,
    }


@router.get("/sales")
def sales_trend(
    days: int = Query(default=30, ge=7, le=365),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    start_date = datetime.now(timezone.utc) - timedelta(days=days - 1)

    rows = (
        db.query(
            cast(Order.ordered_at, Date).label("date"),
            func.count(Order.id).label("orders"),
            func.coalesce(
                func.sum(
                    case(
                        (Order.payment_status == "paid", Order.total_amount),
                        else_=0,
                    )
                ),
                0,
            ).label("revenue"),
        )
        .filter(Order.ordered_at >= start_date)
        .group_by(cast(Order.ordered_at, Date))
        .order_by(cast(Order.ordered_at, Date))
        .all()
    )

    return {
        "days": days,
        "data": [
            {
                "date": str(row.date),
                "orders": row.orders,
                "revenue": float(row.revenue or 0),
            }
            for row in rows
        ],
    }


@router.get("/products/top-selling")
def top_selling_products(
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    rows = (
        db.query(
            Product.id.label("product_id"),
            Product.name.label("product_name"),
            func.coalesce(func.sum(OrderItem.quantity), 0).label("units_sold"),
            func.coalesce(func.sum(OrderItem.subtotal), 0).label("sales_value"),
        )
        .join(OrderItem, OrderItem.product_id == Product.id)
        .join(Order, Order.id == OrderItem.order_id)
        .filter(Order.payment_status == "paid")
        .group_by(Product.id, Product.name)
        .order_by(func.sum(OrderItem.quantity).desc())
        .limit(limit)
        .all()
    )

    return {
        "data": [
            {
                "product_id": row.product_id,
                "product_name": row.product_name,
                "units_sold": float(row.units_sold or 0),
                "sales_value": float(row.sales_value or 0),
            }
            for row in rows
        ]
    }


@router.get("/categories")
def category_performance(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    rows = (
        db.query(
            Category.id.label("category_id"),
            Category.name.label("category_name"),
            func.count(func.distinct(Product.id)).label("product_count"),
            func.coalesce(func.sum(OrderItem.subtotal), 0).label("sales_value"),
            func.coalesce(func.sum(OrderItem.quantity), 0).label("units_sold"),
        )
        .outerjoin(Product, Product.category_id == Category.id)
        .outerjoin(OrderItem, OrderItem.product_id == Product.id)
        .outerjoin(Order, Order.id == OrderItem.order_id)
        .filter((Order.id.is_(None)) | (Order.payment_status == "paid"))
        .group_by(Category.id, Category.name)
        .order_by(func.sum(OrderItem.subtotal).desc().nullslast())
        .all()
    )

    return {
        "data": [
            {
                "category_id": row.category_id,
                "category_name": row.category_name,
                "product_count": row.product_count,
                "sales_value": float(row.sales_value or 0),
                "units_sold": float(row.units_sold or 0),
            }
            for row in rows
        ]
    }


@router.get("/orders/status")
def order_status_breakdown(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    rows = (
        db.query(Order.order_status, func.count(Order.id).label("count"))
        .group_by(Order.order_status)
        .all()
    )

    return {
        "data": [
            {"status": row.order_status, "count": row.count}
            for row in rows
        ]
    }


@router.get("/payments")
def payment_analytics(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    rows = (
        db.query(
            Payment.payment_status,
            func.count(Payment.id).label("count"),
            func.coalesce(func.sum(Payment.amount), 0).label("amount"),
        )
        .group_by(Payment.payment_status)
        .all()
    )

    return {
        "data": [
            {
                "status": row.payment_status,
                "count": row.count,
                "amount": float(row.amount or 0),
            }
            for row in rows
        ]
    }


@router.get("/inventory")
def inventory_analytics(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    total_products = db.query(func.count(Product.id)).scalar() or 0
    available = (
        db.query(func.count(Product.id))
        .filter(Product.status == "Available", Product.stock > 0)
        .scalar()
        or 0
    )
    out_of_stock = (
        db.query(func.count(Product.id))
        .filter(Product.stock <= 0)
        .scalar()
        or 0
    )
    low_stock = (
        db.query(func.count(Product.id))
        .filter(Product.stock > 0, Product.stock <= 10)
        .scalar()
        or 0
    )

    expiring_soon = (
        db.query(func.count(Product.id))
        .filter(
            Product.expiry_date.isnot(None),
            Product.expiry_date >= datetime.now(timezone.utc).date(),
            Product.expiry_date
            <= (datetime.now(timezone.utc) + timedelta(days=30)).date(),
        )
        .scalar()
        or 0
    )

    return {
        "total_products": total_products,
        "available_products": available,
        "low_stock_products": low_stock,
        "out_of_stock_products": out_of_stock,
        "expiring_within_30_days": expiring_soon,
    }


@router.get("/farmers")
def farmer_performance(
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    rows = (
        db.query(
            User.id.label("farmer_id"),
            User.full_name.label("farmer_name"),
            func.count(func.distinct(Product.id)).label("product_count"),
            func.coalesce(func.sum(OrderItem.quantity), 0).label("units_sold"),
            func.coalesce(func.sum(OrderItem.subtotal), 0).label("sales_value"),
        )
        .filter(User.role == "farmer")
        .outerjoin(Product, Product.farmer_id == User.id)
        .outerjoin(OrderItem, OrderItem.farmer_id == User.id)
        .outerjoin(Order, Order.id == OrderItem.order_id)
        .filter((Order.id.is_(None)) | (Order.payment_status == "paid"))
        .group_by(User.id, User.full_name)
        .order_by(func.sum(OrderItem.subtotal).desc().nullslast())
        .limit(limit)
        .all()
    )

    return {
        "data": [
            {
                "farmer_id": row.farmer_id,
                "farmer_name": row.farmer_name,
                "product_count": row.product_count,
                "units_sold": float(row.units_sold or 0),
                "sales_value": float(row.sales_value or 0),
            }
            for row in rows
        ]
    }


@router.get("/feedback")
def feedback_analytics(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    status_rows = (
        db.query(Feedback.status, func.count(Feedback.id).label("count"))
        .group_by(Feedback.status)
        .all()
    )

    type_rows = (
        db.query(Feedback.type, func.count(Feedback.id).label("count"))
        .group_by(Feedback.type)
        .all()
    )

    average_rating = (
        db.query(func.avg(Feedback.rating))
        .filter(Feedback.rating.isnot(None))
        .scalar()
    )

    return {
        "total_feedback": db.query(func.count(Feedback.id)).scalar() or 0,
        "average_rating": (
            round(float(average_rating), 2)
            if average_rating is not None
            else None
        ),
        "by_status": [
            {"status": row.status, "count": row.count}
            for row in status_rows
        ],
        "by_type": [
            {"type": row.type, "count": row.count}
            for row in type_rows
        ],
    }



@router.get("/users/growth")
def user_growth(
    months: int = Query(default=12, ge=1, le=36),
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    start_date = datetime.now(timezone.utc) - timedelta(days=months * 31)

    year_expr = func.extract("year", User.created_at)
    month_expr = func.extract("month", User.created_at)

    rows = (
        db.query(
            year_expr.label("year"),
            month_expr.label("month"),
            User.role.label("role"),
            func.count(User.id).label("count"),
        )
        .filter(User.created_at >= start_date)
        .group_by(year_expr, month_expr, User.role)
        .order_by(year_expr, month_expr)
        .all()
    )

    return {
        "months": months,
        "data": [
            {
                "month": f"{int(row.year):04d}-{int(row.month):02d}",
                "role": (
                    row.role.value
                    if hasattr(row.role, "value")
                    else str(row.role)
                ),
                "count": row.count,
            }
            for row in rows
        ],
    }
