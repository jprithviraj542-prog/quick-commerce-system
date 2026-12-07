from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field


# ---------- Customers ----------
class CustomerCreate(BaseModel):
    customer_name: str
    age: Optional[int] = None
    email: Optional[str] = None


class Customer(CustomerCreate):
    model_config = ConfigDict(from_attributes=True)
    customer_id: int


# ---------- Auth ----------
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


# ---------- Products ----------
class ProductCreate(BaseModel):
    product_name: str
    category: Optional[str] = None
    price: float
    stock: int = 0


class Product(ProductCreate):
    model_config = ConfigDict(from_attributes=True)
    product_id: int


# ---------- Orders ----------
class OrderItemIn(BaseModel):
    product_id: int
    quantity: int


class OrderCreate(BaseModel):
    items: List[OrderItemIn]


class OrderStatusUpdate(BaseModel):
    status: str