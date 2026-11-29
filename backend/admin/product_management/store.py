import os
import shutil
import uuid
from sqlalchemy import Date, Boolean
from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException
from sqlalchemy.orm import Session
from datetime import date
from backend.auth import get_current_user
from backend.db import (
    get_db,
    Product,
    ProductImage,
    User,
    Category
)

router = APIRouter(
    prefix="/store",
    tags=["Products"]
)

from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2]
UPLOAD_FOLDER = BACKEND_DIR / "uploads" / "products"
UPLOAD_FOLDER.mkdir(parents=True, exist_ok=True)


# ----------------------------
# Add Product
# ----------------------------
from sqlalchemy.exc import SQLAlchemyError

@router.post("/products")
async def add_product(
    category_id: int = Form(...),
    name: str = Form(...),
    description: str = Form(""),
    quantity: float = Form(...),
    unit: str = Form(...),
    price: float = Form(...),
    harvest_date: date = Form(None),
    expiry_date: date = Form(None),
    status: str = Form("Available"),
    stock: float = Form(...),
    location: str = Form(""),
    is_organic: bool = Form(False),
    images: list[UploadFile] = File([]),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    category = db.query(Category).filter(
        Category.id == category_id
    ).first()

    if not category:
        raise HTTPException(400, "Category not found")

    slug = f"{name.lower().replace(' ','-')}-{uuid.uuid4().hex[:6]}"

    product = Product(
        farmer_id=current_user.id,
        category_id=category_id,
        name=name,
        slug=slug,
        description=description,
        quantity=quantity,
        unit=unit,
        price=price,
        stock=stock,
        location=location,
        is_organic=is_organic,
        harvest_date=harvest_date,
        expiry_date=expiry_date,
        status=status
    )

    db.add(product)
    db.commit()
    db.refresh(product)

    for index, image in enumerate(images):

        ext = os.path.splitext(image.filename)[1]
        filename = f"{uuid.uuid4()}{ext}"

        filepath = os.path.join(
            UPLOAD_FOLDER,
            filename
        )

        with open(filepath, "wb") as buffer:
            shutil.copyfileobj(image.file, buffer)

        db.add(
            ProductImage(
                product_id=product.id,
                image_url=f"/uploads/products/{filename}",
                is_primary=index == 0
            )
        )

    db.commit()

    return {
        "message": "Product Added Successfully",
        "product_id": product.id
    }

# ----------------------------
# View Products
# ----------------------------

from fastapi import Request
from jose import jwt, JWTError
import os

SECRET_KEY = os.getenv("JWT_SECRET_KEY")
ALGORITHM = "HS256"



@router.get("/products")
def get_products(db: Session = Depends(get_db)):
    products = db.query(Product).filter(
        Product.status == "Available",
        Product.stock > 0
    ).all()

    data = []

    for product in products:
        images = db.query(ProductImage).filter(
            ProductImage.product_id == product.id
        ).all()

        category = db.query(Category).filter(
            Category.id == product.category_id
        ).first()

        farmer = db.query(User).filter(
            User.id == product.farmer_id
        ).first()

        data.append({
            "id": product.id,
            "farmer_id": product.farmer_id,
            "farmer_name": farmer.full_name if farmer else None,
            "name": product.name,
            "category": category.name if category else "",
            "description": product.description,
            "quantity": float(product.quantity or 0),
            "unit": product.unit,
            "price": float(product.price or 0),
            "stock": float(product.stock or 0),
            "location": product.location,
            "status": product.status,
            "is_organic": product.is_organic,
            "harvest_date": product.harvest_date,
            "expiry_date": product.expiry_date,
            "images": [img.image_url for img in images]
        })

    return data


@router.get("/products/mine")
def get_my_products(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    products = db.query(Product).filter(
        Product.farmer_id == current_user.id
    ).all()

    data = []

    for p in products:
        category = db.query(Category).filter(
            Category.id == p.category_id
        ).first()

        data.append({
            "id": p.id,
            "name": p.name,
            "category_id": p.category_id,
            "category": category.name if category else None,
            "description": p.description,
            "quantity": float(p.quantity or 0),
            "unit": p.unit,
            "price": float(p.price or 0),
            "stock": float(p.stock or 0),
            "location": p.location,
            "is_organic": p.is_organic,
            "harvest_date": p.harvest_date,
            "expiry_date": p.expiry_date,
            "status": p.status,
            "images": [img.image_url for img in p.images]
        })

    return data

# ----------------------------
# Single Product
# ----------------------------
@router.get("/categories")
def get_categories(db: Session = Depends(get_db)):
    categories = db.query(Category).all()

    return [
        {
            "id": c.id,
            "name": c.name
        }
        for c in categories
    ]

# ----------------------------
# Single Product Details
# ----------------------------
@router.get("/products/{product_id}")
def get_product_details(
    product_id: int,
    db: Session = Depends(get_db)
):
    product = db.query(Product).filter(
        Product.id == product_id
    ).first()

    if not product:
        raise HTTPException(
            status_code=404,
            detail="Product not found"
        )

    images = db.query(ProductImage).filter(
        ProductImage.product_id == product.id
    ).all()

    category = db.query(Category).filter(
        Category.id == product.category_id
    ).first()

    farmer = db.query(User).filter(
        User.id == product.farmer_id
    ).first()

    return {
        "id": product.id,
        "farmer_id": product.farmer_id,
        "farmer_name": farmer.full_name if farmer else None,
        "category_id": product.category_id,
        "category": category.name if category else None,
        "name": product.name,
        "slug": product.slug,
        "description": product.description,
        "quantity": float(product.quantity or 0),
        "unit": product.unit,
        "price": float(product.price or 0),
        "stock": float(product.stock or 0),
        "location": product.location,
        "is_organic": product.is_organic,
        "harvest_date": product.harvest_date,
        "expiry_date": product.expiry_date,
        "status": product.status,
        "images": [img.image_url for img in images]
    }

# ----------------------------
# Update Product
# ----------------------------
@router.put("/products/{product_id}")
async def update_product(
    product_id: int,
    category_id: int = Form(...),
    name: str = Form(...),
    description: str = Form(""),
    quantity: float = Form(...),
    unit: str = Form(...),
    price: float = Form(...),
    stock: float = Form(...),
    location: str = Form(""),
    is_organic: bool = Form(False),
    harvest_date: date = Form(None),
    expiry_date: date = Form(None),
    status: str = Form("Available"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    product = db.query(Product).filter(
        Product.id == product_id,
        Product.farmer_id == current_user.id
    ).first()

    if not product:
        raise HTTPException(404, "Product not found")

    category = db.query(Category).filter(
        Category.id == category_id
    ).first()

    if not category:
        raise HTTPException(400, "Category not found")

    product.category_id = category_id
    product.name = name
    product.description = description
    product.quantity = quantity
    product.unit = unit
    product.price = price
    product.stock = stock
    product.location = location
    product.is_organic = is_organic
    product.harvest_date = harvest_date
    product.expiry_date = expiry_date
    product.status = status

    db.commit()

    return {
        "message": "Updated Successfully"
    }


# ----------------------------
# Delete Product
# ----------------------------
@router.delete("/products/{product_id}")
def delete_product(
    product_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    product = db.query(Product).filter(
        Product.id == product_id,
        Product.farmer_id == current_user.id
    ).first()

    if not product:
        raise HTTPException(404, "Product not found")

    images = db.query(ProductImage).filter(
        ProductImage.product_id == product.id
    ).all()

    # Delete image files
    for image in images:
        filename = os.path.basename(image.image_url)
        path = UPLOAD_FOLDER / filename

        if path.exists():
            path.unlink()

        db.delete(image)

    # First remove image records
    db.commit()

    # Now delete product
    db.delete(product)
    db.commit()

    return {
        "message": "Deleted Successfully"
    }




