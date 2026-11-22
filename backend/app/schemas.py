from typing import List, Optional
from pydantic import BaseModel, ConfigDict


# ---------- Customers ----------
class CustomerCreate(BaseModel):
    customer_name: str
    age: Optional[int] = None
    email: Optional[str] = None


class Customer(CustomerCreate):
    model_config = ConfigDict(from_attributes=True)
    customer_id: int


# ---------- Products ----------
class ProductCreate(BaseModel):
    product_name: str
    category: Optional[str] = None
    price: float
    stock: int = 0


class Product(ProductCreate):
    model_config = ConfigDict(from_attributes=True)
    product_id: int


# ---------- Orders (new) ----------
class OrderItemIn(BaseModel):
    product_id: int
    quantity: int


class OrderCreate(BaseModel):
    customer_id: int
    items: List[OrderItemIn]