import re
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator

# Largest number a PostgreSQL INTEGER column can hold
MAX_INT = 2_147_483_647


# =========================
# CUSTOMERS
# =========================
class CustomerCreate(BaseModel):
    customer_name: str
    city: Optional[str] = None
    age: Optional[int] = None
    email: Optional[str] = None


class Customer(CustomerCreate):
    model_config = ConfigDict(from_attributes=True)

    customer_id: int


# =========================
# AUTHENTICATION
# =========================
class SignupRequest(BaseModel):
    customer_name: str = Field(min_length=1, max_length=100)
    email: str = Field(max_length=100)
    password: str = Field(min_length=6, max_length=72)
    city: Optional[str] = Field(default=None, max_length=50)
    age: Optional[int] = Field(default=None, ge=0, le=150)

    @field_validator("email")
    @classmethod
    def email_looks_right(cls, value):
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("Enter a valid email address")
        return value

    @field_validator("password")
    @classmethod
    def password_fits_bcrypt(cls, value):
        # bcrypt accepts 72 bytes; one Marathi or Hindi letter uses 3 bytes
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password is too long")
        return value


class LoginRequest(BaseModel):
    email: str
    password: str


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


# =========================
# PRODUCTS
# =========================
class ProductCreate(BaseModel):
    product_name: str = Field(min_length=1, max_length=100)
    category: Optional[str] = Field(default=None, max_length=50)
    price: float = Field(ge=0, allow_inf_nan=False)
    stock: int = Field(default=0, ge=0, le=MAX_INT)


# Separate from ProductCreate, so an old row that breaks today's rules can still be listed
class Product(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    product_id: int
    product_name: str
    category: Optional[str] = None
    price: float
    stock: int


# =========================
# ORDERS
# =========================
class OrderItemIn(BaseModel):
    product_id: int = Field(gt=0, le=MAX_INT)
    quantity: int = Field(gt=0, le=MAX_INT)


class OrderCreate(BaseModel):
    items: List[OrderItemIn]


class OrderStatusUpdate(BaseModel):
    status: str


# =========================
# CART
# =========================
class CartItemAdd(BaseModel):
    product_id: int = Field(gt=0, le=MAX_INT)
    quantity: int = Field(default=1, gt=0, le=MAX_INT)


class CartItemUpdate(BaseModel):
    quantity: int = Field(gt=0, le=MAX_INT)


class CartItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    cart_item_id: int
    product_id: int
    quantity: int


class CartOut(BaseModel):
    cart_id: int
    customer_id: int
    items: List[CartItemOut] = []
