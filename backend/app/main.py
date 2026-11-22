from typing import List

from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import models, schemas
from .database import Base, engine, get_db

# Creates any missing tables (orders, order_items) when the server starts
Base.metadata.create_all(bind=engine)

app = FastAPI(title="Quick Commerce System")


@app.get("/")
def root():
    return {"message": "Quick Commerce API is running"}


@app.get("/health")
def health():
    return {"status": "ok"}


# ---------- Customers ----------
@app.get("/customers", response_model=List[schemas.Customer])
def get_customers(db: Session = Depends(get_db)):
    return db.query(models.Customer).all()


@app.post("/customers", response_model=schemas.Customer)
def create_customer(customer: schemas.CustomerCreate, db: Session = Depends(get_db)):
    new_customer = models.Customer(**customer.model_dump())
    db.add(new_customer)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="email already exists")
    db.refresh(new_customer)
    return new_customer


# ---------- Products ----------
@app.get("/products", response_model=List[schemas.Product])
def get_products(db: Session = Depends(get_db)):
    return db.query(models.Product).all()


@app.post("/products", response_model=schemas.Product)
def create_product(product: schemas.ProductCreate, db: Session = Depends(get_db)):
    new_product = models.Product(**product.model_dump())
    db.add(new_product)
    db.commit()
    db.refresh(new_product)
    return new_product


# ---------- Orders ----------
@app.post("/orders", status_code=201)
def create_order(data: schemas.OrderCreate, db: Session = Depends(get_db)):
    customer = db.query(models.Customer).filter(
        models.Customer.customer_id == data.customer_id
    ).first()
    if customer is None:
        raise HTTPException(status_code=404, detail="customer not found")

    order = models.Order(customer_id=data.customer_id)
    db.add(order)
    db.flush()  # gives us order_id, nothing is saved yet

    for item in data.items:
        if item.quantity <= 0:
            raise HTTPException(status_code=400, detail="quantity must be positive")

        product = (
            db.query(models.Product)
            .filter(models.Product.product_id == item.product_id)
            .with_for_update()
            .first()
        )
        if product is None:
            raise HTTPException(status_code=404, detail="product not found")
        if product.stock < item.quantity:
            raise HTTPException(status_code=400, detail="not enough stock")

        product.stock -= item.quantity
        db.add(models.OrderItem(
            order_id=order.order_id,
            product_id=item.product_id,
            quantity=item.quantity,
        ))

    db.commit()  # everything is saved here, together
    return {"order_id": order.order_id}


@app.get("/orders/{order_id}")
def get_order(order_id: int, db: Session = Depends(get_db)):
    order = db.query(models.Order).filter(
        models.Order.order_id == order_id
    ).first()
    if order is None:
        raise HTTPException(status_code=404, detail="order not found")

    items = db.query(models.OrderItem).filter(
        models.OrderItem.order_id == order_id
    ).all()
    return {
        "order_id": order.order_id,
        "customer_id": order.customer_id,
        "status": order.status,
        "items": [
            {"product_id": i.product_id, "quantity": i.quantity} for i in items
        ],
    }