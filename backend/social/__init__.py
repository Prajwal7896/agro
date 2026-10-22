from fastapi import APIRouter
from fastapi.responses import RedirectResponse

router = APIRouter()

@router.get("/social", include_in_schema=False)
async def social_home():
    return RedirectResponse(
        url="/user/social/home.html",
        status_code=302
    )