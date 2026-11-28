from io import BytesIO

from fastapi import APIRouter, File, HTTPException, UploadFile
from PIL import Image, UnidentifiedImageError
from fastapi import APIRouter, File, HTTPException, UploadFile, Depends, Query
from sqlalchemy.orm import Session

from backend.db import get_db
from backend.db import Product, Category
from .predict import predict_image

router = APIRouter(
    prefix="/api/crop-disease",
    tags=["Crop Disease"]
)


@router.post("/predict")
async def predict_crop_disease(file: UploadFile = File(...)):
    if file.content_type not in {
        "image/jpeg",
        "image/png",
        "image/webp"
    }:
        raise HTTPException(
            status_code=400,
            detail="Upload a JPG, PNG, or WebP image."
        )

    try:
        contents = await file.read()

        if not contents:
            raise HTTPException(
                status_code=400,
                detail="The uploaded image is empty."
            )

        if len(contents) > 10 * 1024 * 1024:
            raise HTTPException(
                status_code=413,
                detail="Image size must be under 10 MB."
            )

        image = Image.open(BytesIO(contents))
        image.verify()

        image = Image.open(BytesIO(contents)).convert("RGB")

        return predict_image(image)

    except HTTPException:
        raise

    except (UnidentifiedImageError, OSError):
        raise HTTPException(
            status_code=400,
            detail="The uploaded file is not a valid image."
        )

    finally:
        await file.close()


DISEASE_CLASSES = {
    "grapes_Grape___Black_rot": {
        "crop": "Grapes",
        "disease": "Black Rot",
        "keywords": ["black rot", "blackrot"]
    },
    "grapes_Grape___Esca_(Black_Measles)": {
        "crop": "Grapes",
        "disease": "Esca (Black Measles)",
        "keywords": ["esca", "black measles", "black-measles"]
    },
    "grapes_Grape___Leaf_blight_(Isariopsis_Leaf_Spot)": {
        "crop": "Grapes",
        "disease": "Leaf Blight",
        "keywords": ["leaf blight", "isariopsis", "leaf spot"]
    },
    "sugarcane_Mosaic": {
        "crop": "Sugarcane",
        "disease": "Mosaic",
        "keywords": ["mosaic", "sugarcane mosaic"]
    },
    "sugarcane_RedRot": {
        "crop": "Sugarcane",
        "disease": "Red Rot",
        "keywords": ["red rot", "redrot"]
    },
    "sugarcane_Rust": {
        "crop": "Sugarcane",
        "disease": "Rust",
        "keywords": ["rust", "sugarcane rust"]
    },
    "sugarcane_Yellow": {
        "crop": "Sugarcane",
        "disease": "Yellow",
        "keywords": ["yellow", "yellow disease", "yellow leaf"]
    }
}

HEALTHY_CLASSES = {
    "grapes_Grape___healthy",
    "sugarcane_Healthy"
}


def get_product_type(category_name):
    name = category_name.lower()

    if "fertilizer" in name or "fertiliser" in name:
        return "fertilizers"

    if "insecticide" in name:
        return "insecticides"

    if "pesticide" in name or "fungicide" in name:
        return "pesticides"

    return None


@router.get("/recommendations")
def get_disease_recommendations(
    class_name: str = Query(...),
    db: Session = Depends(get_db)
):
    if class_name in HEALTHY_CLASSES:
        return {
            "crop": "Grapes" if class_name.startswith("grapes_") else "Sugarcane",
            "disease": "Healthy",
            "healthy": True,
            "recommendations": {
                "fertilizers": [],
                "pesticides": [],
                "insecticides": []
            }
        }

    disease_info = DISEASE_CLASSES.get(class_name)

    if not disease_info:
        raise HTTPException(
            status_code=400,
            detail="Unsupported crop disease class"
        )

    rows = (
        db.query(Product, Category)
        .join(Category, Product.category_id == Category.id)
        .filter(
            Product.status == "Available",
            Product.stock > 0
        )
        .all()
    )

    recommendations = {
        "fertilizers": [],
        "pesticides": [],
        "insecticides": []
    }

    keywords = disease_info["keywords"]

    for product, category in rows:
        product_type = get_product_type(category.name)

        if not product_type:
            continue

        searchable_text = (
            f"{product.name or ''} "
            f"{product.description or ''} "
            f"{category.name or ''}"
        ).lower()

        # Only return products whose descriptions/names
        # explicitly identify relevance to this disease.
        if not any(keyword in searchable_text for keyword in keywords):
            continue

        images = product.images or []
        primary_image = next(
            (img.image_url for img in images if img.is_primary),
            images[0].image_url if images else None
        )

        recommendations[product_type].append({
            "id": product.id,
            "name": product.name,
            "description": product.description,
            "price": float(product.price),
            "stock": float(product.stock),
            "unit": product.unit,
            "image": primary_image,
            "category": category.name
        })

    return {
        "crop": disease_info["crop"],
        "disease": disease_info["disease"],
        "healthy": False,
        "recommendations": recommendations
    }
