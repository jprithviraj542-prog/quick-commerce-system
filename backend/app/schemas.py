import re
from datetime import datetime
from typing import Annotated, List, Literal, Optional

from fastapi import Path
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, field_validator

# Largest number a PostgreSQL INTEGER column can hold
MAX_INT = 2_147_483_647


def clean(value):
    if isinstance(value, str):
        if "\x00" in value:  # PostgreSQL cannot store this character
            raise ValueError("Contains an invalid character")
        return value.strip()
    return value


def empty_is_none(value):
    return clean(value) or None


Text = Annotated[str, BeforeValidator(clean)]
OptionalText = Annotated[Optional[str], BeforeValidator(empty_is_none)]
Id = Annotated[int, Path(ge=1, le=MAX_INT)]


class Row(BaseModel):
    """Built from a database row."""
    model_config = ConfigDict(from_attributes=True)


# ---------- Accounts ----------
class Customer(Row):
    customer_id: int
    customer_name: str
    city: Optional[str] = None
    age: Optional[int] = None
    email: Optional[str] = None


class Me(Customer):
    role: str


class SignupRequest(BaseModel):
    customer_name: Text = Field(min_length=1, max_length=100)
    email: Text = Field(max_length=100)
    password: str = Field(min_length=8, max_length=72)
    city: OptionalText = Field(default=None, max_length=50)
    age: Optional[int] = Field(default=None, ge=0, le=150)

    @field_validator("email")
    @classmethod
    def email_looks_right(cls, value):
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("Enter a valid email address")
        return value.lower()

    @field_validator("password")
    @classmethod
    def password_fits_bcrypt(cls, value):
        # bcrypt accepts 72 bytes; one Marathi or Hindi letter uses 3 bytes
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password is too long")
        if "\x00" in value:
            raise ValueError("Password contains an invalid character")
        return value


class LoginRequest(BaseModel):
    email: Text = Field(max_length=100)
    password: str = Field(max_length=1000)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ---------- Products ----------
class ProductCreate(BaseModel):
    product_name: Text = Field(min_length=1, max_length=100)
    category: OptionalText = Field(default=None, max_length=50)
    price: float = Field(ge=0, lt=100_000_000, allow_inf_nan=False)
    stock: int = Field(default=0, ge=0, le=MAX_INT)
    unit: OptionalText = Field(default=None, max_length=30)
    description: OptionalText = Field(default=None, max_length=2000)


class Product(Row):
    product_id: int
    product_name: str
    category: Optional[str] = None
    price: float
    mrp: Optional[float] = None
    stock: int
    unit: Optional[str] = None
    image_path: Optional[str] = None
    image_status: str


class ProductDetail(Product):
    description: Optional[str] = None
    related: List[Product] = []


class Category(Row):
    category_id: int
    name: str
    slug: str
    product_count: int
    image_path: Optional[str] = None


# ---------- Addresses ----------
class AddressIn(BaseModel):
    full_name: Text = Field(min_length=1, max_length=100)
    phone: Text
    line1: Text = Field(min_length=3, max_length=150)
    line2: OptionalText = Field(default=None, max_length=150)
    city: Text = Field(min_length=1, max_length=50)
    pincode: Text

    @field_validator("phone")
    @classmethod
    def indian_mobile(cls, value):
        digits = re.sub(r"^(\+91|0)", "", re.sub(r"[\s-]", "", value))
        if not re.fullmatch(r"[6-9][0-9]{9}", digits):
            raise ValueError("Enter a 10-digit mobile number")
        return digits

    @field_validator("pincode")
    @classmethod
    def six_digits(cls, value):
        if not re.fullmatch(r"[1-9][0-9]{5}", value):
            raise ValueError("Enter a 6-digit PIN code")
        return value


class AddressOut(Row):
    address_id: int
    full_name: str
    phone: str
    line1: str
    line2: Optional[str] = None
    city: str
    pincode: str


# ---------- Cart ----------
class CartItemAdd(BaseModel):
    product_id: int = Field(gt=0, le=MAX_INT)
    quantity: int = Field(default=1, gt=0, le=MAX_INT)


class CartItemUpdate(BaseModel):
    quantity: int = Field(gt=0, le=MAX_INT)


class CartLine(BaseModel):
    cart_item_id: int
    product_id: int
    product_name: str
    unit: Optional[str]
    image_path: Optional[str]
    price: float
    quantity: int
    stock: int
    line_total: float


class CartOut(BaseModel):
    items: List[CartLine]
    total_items: int
    subtotal: float
    delivery_fee: float
    total: float
    free_delivery_over: float


# ---------- Orders ----------
class OrderCreate(BaseModel):
    # An order is always the saved cart. A request that still sends its own items is refused.
    model_config = ConfigDict(extra="forbid")

    address_id: int = Field(gt=0, le=MAX_INT)
    payment_method: Literal["cod", "test_online"]
    # The total the shopper saw. If prices changed since then, the order is refused.
    expected_total: Optional[float] = Field(default=None, allow_inf_nan=False)


class OrderStatusUpdate(BaseModel):
    status: str


class OrderLine(BaseModel):
    product_id: int
    product_name: str
    image_path: Optional[str]
    quantity: int
    unit_price: float
    line_total: float


class PaymentOut(BaseModel):
    method: str
    label: str
    status: str


class OrderOut(BaseModel):
    order_id: int
    order_number: str
    status: str
    created_at: Optional[datetime]
    items: List[OrderLine]
    subtotal: float
    delivery_fee: float
    total: float
    # True for orders made before prices were stored: amounts then use today's prices
    amounts_are_estimated: bool
    payment: Optional[PaymentOut]
    delivery_address: Optional[dict]
    can_cancel: bool
