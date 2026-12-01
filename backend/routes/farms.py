from decimal import Decimal, InvalidOperation

from fastapi import APIRouter, Depends, HTTPException, Body
from sqlalchemy.orm import Session

from backend.db import get_db, User, Farm
from backend.auth import get_current_user

router = APIRouter(prefix="/farms", tags=["My Farms"])


def farm_data(farm):
    return {
        "id": farm.id,
        "name": farm.name,
        "location": farm.location,
        "area": float(farm.area) if farm.area is not None else None,
        "area_unit": farm.area_unit,
        "crop": farm.crop,
        "status": farm.status,
        "created_at": farm.created_at.isoformat() if farm.created_at else None,
    }


def validate_fields(data, creating=False):
    allowed = {"name", "location", "area", "area_unit", "crop", "status"}
    if not isinstance(data, dict):
        raise HTTPException(status_code=400, detail="Invalid request body")

    unknown = set(data) - allowed
    if unknown:
        raise HTTPException(status_code=400, detail="Unsupported farm fields")

    result = {}

    if creating and not str(data.get("name", "")).strip():
        raise HTTPException(status_code=422, detail="Farm name is required")

    if "name" in data:
        name = str(data["name"]).strip()
        if not name or len(name) > 150:
            raise HTTPException(status_code=422, detail="Farm name must be 1-150 characters")
        result["name"] = name

    for key, limit in (("location", 255), ("area_unit", 30), ("crop", 255)):
        if key in data:
            value = str(data[key]).strip() if data[key] is not None else None
            if value and len(value) > limit:
                raise HTTPException(status_code=422, detail=f"{key} is too long")
            result[key] = value or None

    if "area" in data:
        if data["area"] in (None, ""):
            result["area"] = None
        else:
            try:
                area = Decimal(str(data["area"]))
            except (InvalidOperation, ValueError):
                raise HTTPException(status_code=422, detail="Area must be numeric")
            if not area.is_finite() or area < 0:
                raise HTTPException(status_code=422, detail="Area must be a non-negative number")
            result["area"] = area

    if "status" in data:
        status = str(data["status"]).strip().lower()
        if status not in ("active", "inactive"):
            raise HTTPException(status_code=422, detail="Status must be active or inactive")
        result["status"] = status

    return result


@router.get("")
def list_my_farms(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    farms = (
        db.query(Farm)
        .filter(Farm.owner_id == current_user.id)
        .order_by(Farm.created_at.desc(), Farm.id.desc())
        .all()
    )
    return {"data": [farm_data(farm) for farm in farms], "total": len(farms)}


@router.get("/summary")
def my_farm_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    farms = db.query(Farm).filter(Farm.owner_id == current_user.id).all()
    return {
        "total_farms": len(farms),
        "active_farms": sum(1 for farm in farms if farm.status == "active"),
        "total_area": sum((farm.area or Decimal("0")) for farm in farms),
        "crop_types": len({farm.crop.strip().lower() for farm in farms if farm.crop}),
    }


@router.post("")
def create_my_farm(
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    values = validate_fields(payload, creating=True)
    farm = Farm(owner_id=current_user.id, **values)
    db.add(farm)
    db.commit()
    db.refresh(farm)
    return {"message": "Farm created successfully", "farm": farm_data(farm)}


@router.put("/{farm_id}")
def update_my_farm(
    farm_id: int,
    payload: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    farm = (
        db.query(Farm)
        .filter(Farm.id == farm_id, Farm.owner_id == current_user.id)
        .first()
    )
    if farm is None:
        raise HTTPException(status_code=404, detail="Farm not found")

    values = validate_fields(payload)
    if not values:
        raise HTTPException(status_code=400, detail="No valid fields supplied")

    for key, value in values.items():
        setattr(farm, key, value)

    db.commit()
    db.refresh(farm)
    return {"message": "Farm updated successfully", "farm": farm_data(farm)}


@router.delete("/{farm_id}")
def delete_my_farm(
    farm_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    farm = (
        db.query(Farm)
        .filter(Farm.id == farm_id, Farm.owner_id == current_user.id)
        .first()
    )
    if farm is None:
        raise HTTPException(status_code=404, detail="Farm not found")

    db.delete(farm)
    db.commit()
    return {"message": "Farm deleted successfully"}
