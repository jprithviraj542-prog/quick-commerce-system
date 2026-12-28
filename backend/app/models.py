"""Database tables. Change them only together with a migration in backend/migrations."""
from sqlalchemy import (
    Boolean, CheckConstraint, Column, DateTime, ForeignKey, Index, Integer, Numeric, String, Text,
    UniqueConstraint, func, text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import relationship

from .database import Base

ORDER_STATUSES = ("placed", "packed", "out_for_delivery", "delivered", "cancelled")
PAYMENT_STATUSES = ("pending", "collected", "test_paid", "test_refunded", "cancelled")


def one_of(column, values):
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class Customer(Base):
    __tablename__ = "customers"

    customer_id = Column(Integer, primary_key=True, index=True)
    customer_name = Column(String(100), nullable=False)
    city = Column(String(50))
    age = Column(Integer)
    email = Column(String(100))
    password_hash = Column(String(255))
    role = Column(String(30), nullable=False, default="customer", server_default="customer")
    # Raised on logout, which makes every older token invalid
    token_version = Column(Integer, nullable=False, default=0, server_default="0")
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        # Old rows without a password share emails and cannot log in, so the rule skips them
        Index("uq_customers_login_email", text("lower(email)"), unique=True,
              postgresql_where=text("password_hash IS NOT NULL")),
    )


class Category(Base):
    __tablename__ = "categories"

    category_id = Column(Integer, primary_key=True)
    name = Column(String(50), nullable=False, unique=True)
    slug = Column(String(60), nullable=False, unique=True)
    sort_order = Column(Integer, nullable=False, default=100, server_default="100")


class Product(Base):
    __tablename__ = "products"

    product_id = Column(Integer, primary_key=True, index=True)
    product_name = Column(String(100), nullable=False)
    category_id = Column(Integer, ForeignKey("categories.category_id"), index=True)
    price = Column(Numeric(10, 2), nullable=False)
    mrp = Column(Numeric(10, 2))  # printed price; set only when it is really higher
    stock = Column(Integer, nullable=False, default=0, server_default="0")
    unit = Column(String(30))
    description = Column(Text)
    image_path = Column(String(200))
    image_status = Column(String(20), nullable=False, default="missing", server_default="missing")
    is_essential = Column(Boolean, nullable=False, default=False, server_default=text("false"))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    category_ref = relationship(Category, lazy="joined")

    __table_args__ = (
        Index("idx_products_name_lower", func.lower(product_name).label("name_lower"),
              postgresql_ops={"name_lower": "text_pattern_ops"}),
        CheckConstraint("price >= 0", name="ck_products_price"),
        CheckConstraint("stock >= 0", name="ck_products_stock"),
        CheckConstraint("mrp IS NULL OR mrp >= price", name="ck_products_mrp"),
        CheckConstraint(one_of("image_status", ("verified", "representative", "missing")), name="ck_products_image_status"),
    )

    @property
    def category(self):
        return self.category_ref.name if self.category_ref else None


class Address(Base):
    __tablename__ = "addresses"

    address_id = Column(Integer, primary_key=True)
    customer_id = Column(Integer, ForeignKey("customers.customer_id"), nullable=False, index=True)
    full_name = Column(String(100), nullable=False)
    phone = Column(String(10), nullable=False)
    line1 = Column(String(150), nullable=False)
    line2 = Column(String(150))
    city = Column(String(50), nullable=False)
    pincode = Column(String(6), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())


class Order(Base):
    __tablename__ = "orders"

    order_id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.customer_id"), nullable=False, index=True)
    status = Column(String(30), nullable=False, default="placed", server_default="placed")
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())
    # Empty on orders made before amounts were stored
    subtotal = Column(Numeric(12, 2))
    delivery_fee = Column(Numeric(10, 2))
    total = Column(Numeric(12, 2))
    # A copy, so editing or deleting an address never changes an old order
    delivery_address = Column(JSONB)
    idempotency_key = Column(String(64))

    items = relationship("OrderItem", order_by="OrderItem.item_id")
    payment = relationship("Payment", uselist=False)

    __table_args__ = (
        UniqueConstraint("customer_id", "idempotency_key", name="uq_orders_idempotency"),
        CheckConstraint(one_of("status", ORDER_STATUSES), name="ck_orders_status"),
    )


class OrderItem(Base):
    __tablename__ = "order_items"

    item_id = Column(Integer, primary_key=True, index=True)
    order_id = Column(Integer, ForeignKey("orders.order_id"), nullable=False, index=True)
    product_id = Column(Integer, ForeignKey("products.product_id"), nullable=False, index=True)
    quantity = Column(Integer, nullable=False)
    # Name and price at order time. Empty on orders made before they were stored.
    product_name = Column(String(100))
    unit_price = Column(Numeric(10, 2))

    product = relationship(Product, lazy="joined")

    __table_args__ = (CheckConstraint("quantity > 0", name="ck_order_items_quantity"),)


class Payment(Base):
    __tablename__ = "payments"

    payment_id = Column(Integer, primary_key=True)
    order_id = Column(Integer, ForeignKey("orders.order_id"), nullable=False, unique=True)
    method = Column(String(20), nullable=False)
    status = Column(String(20), nullable=False)
    amount = Column(Numeric(12, 2), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    __table_args__ = (
        CheckConstraint(one_of("method", ("cod", "test_online")), name="ck_payments_method"),
        CheckConstraint(one_of("status", PAYMENT_STATUSES), name="ck_payments_status"),
    )


class Cart(Base):
    __tablename__ = "carts"

    cart_id = Column(Integer, primary_key=True, index=True)
    customer_id = Column(Integer, ForeignKey("customers.customer_id"), nullable=False, unique=True)


class CartItem(Base):
    __tablename__ = "cart_items"

    cart_item_id = Column(Integer, primary_key=True, index=True)
    cart_id = Column(Integer, ForeignKey("carts.cart_id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.product_id"), nullable=False)
    quantity = Column(Integer, nullable=False, default=1)

    __table_args__ = (
        UniqueConstraint("cart_id", "product_id", name="uq_cart_product"),
        CheckConstraint("quantity > 0", name="ck_cart_quantity_positive"),
    )
