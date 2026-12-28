from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field


# =========================
# CUSTOMERS
# =========================
class CustomerCreate(BaseModel):
    customer_name: str
    age: Optional[int] = None
    email: Optional[str] = None


class Customer(CustomerCreate):
    model_config = ConfigDict(from_attributes=True)

    customer_id: int


# =========================
# AUTHENTICATION
# =========================
class SignupRequest(BaseModel):
    customer_name: str
    email: str
    password: str = Field(min_length=6, max_length=72)
    age: Optional[int] = None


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
    product_name: str
    category: Optional[str] = None
    price: float
    stock: int = 0


class Product(ProductCreate):
    model_config = ConfigDict(from_attributes=True)

    product_id: int


# =========================
# ORDERS
# =========================
class OrderItemIn(BaseModel):
    product_id: int
    quantity: int = Field(gt=0)


class OrderCreate(BaseModel):
    items: List[OrderItemIn]


class OrderStatusUpdate(BaseModel):
    status: str


# =========================
# CART
# =========================
class CartItemAdd(BaseModel):
    product_id: int
    quantity: int = Field(default=1, gt=0)


class CartItemUpdate(BaseModel):
    quantity: int = Field(gt=0)


class CartItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    cart_item_id: int
    product_id: int
    quantity: int


class CartOut(BaseModel):
    cart_id: int
    customer_id: int
    items: List[CartItemOut] = []