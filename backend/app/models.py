from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    ForeignKey,
    DateTime,
    UniqueConstraint,
    CheckConstraint
)
from sqlalchemy.sql import func

from .database import Base


# =========================
# CUSTOMER MODEL
# =========================
class Customer(Base):
    __tablename__ = "customers"

    customer_id = Column(Integer, primary_key=True, index=True)
    customer_name = Column(String(100), nullable=False)
    city = Column(String(50))
    age = Column(Integer)
    email = Column(String(100), unique=True)
    password_hash = Column(String(255))
    role = Column(String(30), nullable=False, default="customer")


# =========================
# PRODUCT MODEL
# =========================
class Product(Base):
    __tablename__ = "products"

    product_id = Column(Integer, primary_key=True, index=True)
    product_name = Column(String(100), index=True, nullable=False)
    category = Column(String(50))
    price = Column(Float, nullable=False)
    stock = Column(Integer, nullable=False, default=0)


# =========================
# ORDER MODEL
# =========================
class Order(Base):
    __tablename__ = "orders"

    order_id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(
        Integer,
        ForeignKey("customers.customer_id"),
        nullable=False
    )
    status = Column(String(30), default="placed")
    created_at = Column(DateTime, server_default=func.now())


# =========================
# ORDER ITEM MODEL
# =========================
class OrderItem(Base):
    __tablename__ = "order_items"

    item_id = Column(Integer, primary_key=True, index=True)
    order_id = Column(
        Integer,
        ForeignKey("orders.order_id"),
        nullable=False
    )
    product_id = Column(
        Integer,
        ForeignKey("products.product_id"),
        nullable=False
    )
    quantity = Column(Integer, nullable=False)


# =========================
# CART MODEL
# =========================
class Cart(Base):
    __tablename__ = "carts"

    cart_id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(
        Integer,
        ForeignKey("customers.customer_id"),
        nullable=False,
        unique=True
    )


# =========================
# CART ITEM MODEL
# =========================
class CartItem(Base):
    __tablename__ = "cart_items"

    cart_item_id = Column(Integer, primary_key=True, index=True)
    cart_id = Column(
        Integer,
        ForeignKey("carts.cart_id"),
        nullable=False
    )
    product_id = Column(
        Integer,
        ForeignKey("products.product_id"),
        nullable=False
    )
    quantity = Column(Integer, nullable=False, default=1)

    __table_args__ = (
        UniqueConstraint(
            "cart_id",
            "product_id",
            name="uq_cart_product"
        ),
        CheckConstraint(
            "quantity > 0",
            name="ck_cart_quantity_positive"
        )
    )