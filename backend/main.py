import os
from pathlib import Path

from fastapi import FastAPI, Request , HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from jose import jwt, JWTError
from starlette.middleware.sessions import SessionMiddleware

from backend.db import Base, engine
from backend.auth import router as auth_router
from backend.admin.product_management.store import router as store_router
from backend.admin.orders.orders import router as admin_orders_router
from backend.routes.cart import router as cart_router
from backend.routes.checkout import router as checkout_router
from backend.admin.platform.users import router as users_router
from backend.admin.platform.reviews import router as reviews_router
from backend.admin.platform.reports import router as reports_router
from backend.admin.marketplace.farm import router as farm_router
from backend.admin.marketplace.inventory import router as inventory_router
from backend.admin.orders.payments import router as admin_payments_router
from backend.admin.logistics.logistics import router as logistics_router
from backend.admin.logistics.traceability import router as traceability_router
from backend.admin.finance_sustain.finance import router as finance_router
from backend.admin.finance_sustain.carbon import router as carbon_router
from backend.ai.crop_disease.routes import router as crop_disease_router
from backend.admin.profile import router as profile_router
from backend.social.routes import router as social_router

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"
UPLOAD_DIR = BASE_DIR / "backend" / "uploads"

SECRET_KEY = os.getenv("JWT_SECRET_KEY")
ALGORITHM = "HS256"

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="AgroSage")

BASE_DIR = Path(__file__).resolve().parent.parent
SOCIAL_UPLOADS_DIR = BASE_DIR / "uploads" / "social"
SOCIAL_UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

app.mount(
    "/uploads/social",
    StaticFiles(directory=str(SOCIAL_UPLOADS_DIR)),
    name="social_uploads",
)

SESSION_SECRET = os.getenv("SESSION_SECRET")

if not SESSION_SECRET or len(SESSION_SECRET) < 32:
    raise RuntimeError(
        "SESSION_SECRET must be configured with a strong secret."
    )

app.add_middleware(
    SessionMiddleware,
    secret_key=SESSION_SECRET
)

Base.metadata.create_all(bind=engine)

app.include_router(profile_router)
app.include_router(finance_router)
app.include_router(traceability_router)
app.include_router(logistics_router)
app.include_router(farm_router)
app.include_router(carbon_router)
app.include_router(inventory_router)
app.include_router(reports_router)
app.include_router(social_router)
app.include_router(checkout_router)
app.include_router(cart_router)
app.include_router(admin_orders_router)
app.include_router(auth_router)
app.include_router(store_router)
app.include_router(users_router)
app.include_router(reviews_router)
app.include_router(admin_payments_router)
app.include_router(crop_disease_router)

@app.get("/user/social/{file_path:path}", include_in_schema=False)
async def social_page_compat(file_path: str):
    social_dir = (FRONTEND_DIR / "social").resolve()
    requested_file = (social_dir / file_path).resolve()

    if not requested_file.is_relative_to(social_dir) or not requested_file.is_file():
        raise HTTPException(status_code=404, detail="Social page not found")

    return FileResponse(requested_file)

app.mount(
    "/user",
    StaticFiles(directory=str(FRONTEND_DIR / "user"), html=True),
    name="user"
)

app.mount(
    "/admin",
    StaticFiles(directory=str(FRONTEND_DIR / "admin"), html=True),
    name="admin"
)

app.mount(
    "/social",
    StaticFiles(directory=str(FRONTEND_DIR / "social"), html=True),
    name="social"
)

app.mount(
    "/uploads",
    StaticFiles(directory=str(UPLOAD_DIR)),
    name="uploads"
)


def verify_token(token: str):
    try:
        return jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        return None


@app.get("/")
async def home(request: Request):
    token = request.cookies.get("access_token")

    if token and verify_token(token):
        return FileResponse(FRONTEND_DIR / "index.html")

    return FileResponse(FRONTEND_DIR / "login.html")


@app.get("/disease.html")
async def disease_page():
    return FileResponse(FRONTEND_DIR / "disease.html")


@app.get("/login.html")
async def login_page():
    return FileResponse(FRONTEND_DIR / "login.html")


@app.get("/checkout")
async def checkout_page():
    return FileResponse(FRONTEND_DIR / "user" / "checkout.html")


@app.get("/browse.html")
async def browse_page():
    return FileResponse(FRONTEND_DIR / "user" / "browse.html")


@app.get("/register.html")
async def register_page():
    return FileResponse(FRONTEND_DIR / "register.html")


@app.get("/forgot-password.html")
async def forgot_password_page():
    return FileResponse(FRONTEND_DIR / "forgot-password.html")
@app.get("/reset-password.html")
def reset_password_page():
    return FileResponse(FRONTEND_DIR / "reset-password.html")

@app.get("/index.html")
async def index_page():
    return FileResponse(FRONTEND_DIR / "index.html")


@app.get("/product-details.html")
async def product_details_page():
    return FileResponse(FRONTEND_DIR / "admin" / "product_details.html")


@app.get("/profile.html")
async def profile_page():
    return FileResponse(FRONTEND_DIR / "user" / "profile.html")