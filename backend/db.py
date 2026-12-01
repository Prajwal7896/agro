import os
from datetime import datetime, timezone

from sqlalchemy import (
    create_engine, Column, BigInteger, String, Boolean,
    Text, ForeignKey, DateTime, Date, DECIMAL, Enum,
    Integer, text as sql_text
)
from sqlalchemy.orm import declarative_base, sessionmaker, relationship
from sqlalchemy.sql import func
from pathlib import Path

import os
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from dotenv import load_dotenv
BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BASE_DIR / ".env"
load_dotenv(dotenv_path=ENV_FILE, override=True)
print("ENV FILE:", ENV_FILE)
print("ENV EXISTS:", ENV_FILE.exists())
print("DATABASE_URL LOADED:", bool(os.getenv("DATABASE_URL")))
DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise RuntimeError("DATABASE_URL must be configured.")

database_url = make_url(DATABASE_URL)

if database_url.drivername == "postgresql":
    database_url = database_url.set(drivername="postgresql+psycopg")
elif database_url.drivername != "postgresql+psycopg":
    raise RuntimeError("Only PostgreSQL with psycopg is supported.")

DATABASE_URL = database_url.render_as_string(hide_password=False)

if not database_url.password:
    raise RuntimeError("Database password must be configured.")

engine = create_engine(
    DATABASE_URL,
    pool_size=10,
    max_overflow=10,
    pool_pre_ping=True,
    pool_recycle=1800,
    pool_timeout=30,
    connect_args={"connect_timeout": 10},
    echo=False
)


def migrate_user_roles_to_single_user():
    """Safely migrate legacy account roles to the single-user model."""
    with engine.begin() as connection:
        connection.execute(
            sql_text("SELECT pg_advisory_xact_lock(hashtext(:lock_key))"),
            {"lock_key": "agrosage:user_roles:varchar:v1"}
        )

        column = connection.execute(sql_text("""
            SELECT data_type, udt_name
            FROM information_schema.columns
            WHERE table_schema = current_schema()
              AND table_name = 'users'
              AND column_name = 'role'
        """)).mappings().first()

        # On a fresh database, create_all() will create the correct column.
        if column is None:
            print("ROLE MIGRATION: users.role not found; skipping.")
            return

        if column["data_type"] == "USER-DEFINED":
            if column["udt_name"] != "user_roles":
                raise RuntimeError(
                    "Unexpected enum type for users.role: "
                    + str(column["udt_name"])
                )

            connection.execute(sql_text(
                "ALTER TABLE users ALTER COLUMN role DROP DEFAULT"
            ))
            connection.execute(sql_text("""
                ALTER TABLE users
                ALTER COLUMN role TYPE VARCHAR(20)
                USING role::text
            """))

        connection.execute(sql_text("""
            UPDATE users
            SET role = 'user'
            WHERE role IS DISTINCT FROM 'user'
        """))

        connection.execute(sql_text(
            "ALTER TABLE users ALTER COLUMN role SET DEFAULT 'user'"
        ))
        connection.execute(sql_text(
            "ALTER TABLE users ALTER COLUMN role SET NOT NULL"
        ))

    print("ROLE MIGRATION: users.role is now VARCHAR(20); all accounts use role=user.")


def migrate_social_posts_group_id():
    """Add the group relationship to existing social posts safely."""
    constraint_name = "fk_social_posts_group_id_social_groups"

    with engine.begin() as connection:
        connection.execute(
            sql_text(
                "SELECT pg_advisory_xact_lock(hashtext(:lock_key))"
            ),
            {"lock_key": "agrosage:social_posts:group_id:v1"},
        )

        posts_table = connection.execute(sql_text("""
            SELECT 1
            FROM information_schema.tables
            WHERE table_schema = current_schema()
              AND table_name = 'social_posts'
        """)).first()

        if posts_table is None:
            print("SOCIAL POST MIGRATION: social_posts not found; skipping.")
            return

        groups_table = connection.execute(sql_text("""
            SELECT 1
            FROM information_schema.tables
            WHERE table_schema = current_schema()
              AND table_name = 'social_groups'
        """)).first()

        if groups_table is None:
            raise RuntimeError(
                "SOCIAL POST MIGRATION: social_groups table is missing."
            )

        connection.execute(sql_text("""
            ALTER TABLE social_posts
            ADD COLUMN IF NOT EXISTS group_id BIGINT
        """))

        constraint_exists = connection.execute(
            sql_text("""
                SELECT 1
                FROM pg_constraint
                WHERE conname = :constraint_name
                  AND conrelid = 'social_posts'::regclass
            """),
            {"constraint_name": constraint_name},
        ).first()

        if constraint_exists is None:
            connection.execute(sql_text(f"""
                ALTER TABLE social_posts
                ADD CONSTRAINT {constraint_name}
                FOREIGN KEY (group_id)
                REFERENCES social_groups(id)
                ON DELETE SET NULL
            """))

        connection.execute(sql_text("""
            CREATE INDEX IF NOT EXISTS ix_social_posts_group_id
            ON social_posts (group_id)
        """))

    print(
        "SOCIAL POST MIGRATION: group_id column, foreign key, "
        "and index are ready."
    )


SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


class User(Base):
    __tablename__ = "users"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    full_name = Column(String(150), nullable=False)
    email = Column(String(255), unique=True, nullable=False)
    phone = Column(String(15), unique=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False, default="user", server_default="user")
    profile_image = Column(String(500))
    is_email_verified = Column(Boolean, default=False)
    is_phone_verified = Column(Boolean, default=False)
    email_otp = Column(String(6), nullable=True)
    token_version = Column(Integer, nullable=False, default=0, server_default="0")
    phone_otp = Column(String(6), nullable=True)
    otp_expiry = Column(DateTime(timezone=True))
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class Category(Base):
    __tablename__ = "categories"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    name = Column(String(100), unique=True, nullable=False)
    slug = Column(String(120), unique=True)
    description = Column(Text)
    image_url = Column(String(500))
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class Product(Base):
    __tablename__ = "products"

    id = Column(BigInteger, primary_key=True, autoincrement=True)

    farmer_id = Column(
        BigInteger,
        ForeignKey("users.id"),
        nullable=False
    )

    category_id = Column(
        BigInteger,
        ForeignKey("categories.id"),
        nullable=False
    )

    name = Column(String(255), nullable=False)

    slug = Column(String(255), unique=True)

    description = Column(Text)

    quantity = Column(
        DECIMAL(10, 2),
        nullable=False
    )

    unit = Column(
        String(20),
        nullable=False
    )

    price = Column(
        DECIMAL(10, 2),
        nullable=False
    )

    stock = Column(
        DECIMAL(10, 2),
        nullable=False
    )

    location = Column(String(255))

    is_organic = Column(
        Boolean,
        default=False
    )

    harvest_date = Column(
        Date,
        nullable=True
    )

    expiry_date = Column(
        Date,
        nullable=True
    )

    status = Column(
        Enum(
            "Available",
            "Out Of Stock",
            "Coming Soon",
            name="product_status"
        ),
        default="Available"
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    images = relationship(
        "ProductImage",
        cascade="all, delete-orphan",
        passive_deletes=True
    )

class ProductImage(Base):
    __tablename__ = "product_images"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    product_id = Column(
        BigInteger,
        ForeignKey("products.id", ondelete="CASCADE"),
        nullable=False
    )
    image_url = Column(String(500), nullable=False)
    is_primary = Column(Boolean, default=False)
    uploaded_at = Column(DateTime(timezone=True), server_default=func.now())

class Cart(Base):
    __tablename__ = "cart"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id"), nullable=False, unique=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

class CartItem(Base):
    __tablename__ = "cart_items"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    cart_id = Column(BigInteger, ForeignKey("cart.id"), nullable=False)
    product_id = Column(BigInteger, ForeignKey("products.id"), nullable=False)
    quantity = Column(DECIMAL(10, 2), nullable=False)
    unit_price = Column(DECIMAL(10, 2), nullable=False)
    subtotal = Column(DECIMAL(10, 2), nullable=False)

class Address(Base):
    __tablename__ = "addresses"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    full_name = Column(String(150), nullable=False)
    phone = Column(String(15), nullable=False)
    address_line_1 = Column(String(255), nullable=False)
    address_line_2 = Column(String(255))
    city = Column(String(100), nullable=False)
    district = Column(String(100), nullable=False)
    state = Column(String(100), nullable=False)
    pincode = Column(String(10), nullable=False)
    country = Column(String(100), default="India")

class Order(Base):
    __tablename__ = "orders"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    order_number = Column(String(50), unique=True)
    buyer_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    address_id = Column(BigInteger, ForeignKey("addresses.id"), nullable=False)
    subtotal = Column(DECIMAL(10, 2), nullable=False)
    shipping_cost = Column(DECIMAL(10, 2), default=0)
    total_amount = Column(DECIMAL(10, 2), nullable=False)
    payment_status = Column(Enum("pending", "paid", "failed", name="payment_status"), default="pending")
    order_status = Column(Enum("placed", "confirmed", "shipped", "delivered", "cancelled", name="order_status"), default="placed")
    ordered_at = Column(DateTime(timezone=True), server_default=func.now())
    razorpay_order_id = Column(String(100), nullable=True, unique=True)
    razorpay_payment_id = Column(String(100), nullable=True, unique=True)

class OrderItem(Base):
    __tablename__ = "order_items"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    order_id = Column(BigInteger, ForeignKey("orders.id"), nullable=False)
    product_id = Column(BigInteger, ForeignKey("products.id"), nullable=False)
    farmer_id = Column(BigInteger, ForeignKey("users.id"), nullable=False)
    quantity = Column(DECIMAL(10, 2), nullable=False)
    unit_price = Column(DECIMAL(10, 2), nullable=False)
    subtotal = Column(DECIMAL(10, 2), nullable=False)

class Payment(Base):
    __tablename__ = "payments"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    order_id = Column(BigInteger, ForeignKey("orders.id"), nullable=False)
    transaction_id = Column(String(255), unique=True)
    payment_method = Column(Enum("upi", "card", "cod", name="payment_method"), nullable=False)
    payment_gateway = Column(String(100))
    amount = Column(DECIMAL(10, 2), nullable=False)
    payment_status = Column(Enum("pending", "success", "failed", "refunded", name="transaction_status"), default="pending")
    paid_at = Column(DateTime(timezone=True))

class Feedback(Base):
    __tablename__ = "feedback"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    customer = Column(String(150), nullable=False)
    email = Column(String(255), nullable=False)
    subject = Column(String(200), nullable=False)
    message = Column(Text, nullable=False)
    type = Column(String(30), nullable=False)
    rating = Column(Integer, nullable=True)
    status = Column(String(30), nullable=False, default="Open")
    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

class Farm(Base):
    __tablename__ = "farms"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    owner_id = Column(BigInteger, ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String(150), nullable=False)
    location = Column(String(255), nullable=True)
    area = Column(DECIMAL(12, 2), nullable=True)
    area_unit = Column(String(30), nullable=True)
    crop = Column(String(255), nullable=True)
    status = Column(String(20), nullable=False, default="active", server_default="active")
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class AIPrediction(Base):
    __tablename__ = "ai_predictions"

    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, ForeignKey("users.id"), nullable=False, index=True)
    model_name = Column(String(100), nullable=False)
    model_version = Column(String(50), nullable=False, default="1.0")
    crop = Column(String(100), nullable=True)
    predicted_disease = Column(String(255), nullable=False)
    class_name = Column(String(255), nullable=False)
    confidence = Column(DECIMAL(6, 2), nullable=False)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

def create_tables():
    Base.metadata.create_all(bind=engine)

def drop_tables():
    Base.metadata.drop_all(bind=engine)
