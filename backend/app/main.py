import time
from pathlib import Path
from typing import List

from fastapi import FastAPI, Depends, HTTPException, Request, Response
from fastapi.responses import FileResponse
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import models, schemas, auth, cache, ratelimit
from .database import Base, engine, get_db

# Creates any missing tables when the server starts
Base.metadata.create_all(bind=engine)

app = FastAPI(title="Quick Commerce System")

# Which status can move to which (state machine)
ALLOWED_STATUS = {
    "placed": ["packed", "cancelled"],
    "packed": ["out_for_delivery", "cancelled"],
    "out_for_delivery": ["delivered"],
    "delivered": [],
    "cancelled": [],
}


def require_admin(current: models.Customer = Depends(auth.get_current_customer)):
    if current.role != "admin":
        raise HTTPException(status_code=403, detail="admin only")
    return current


@app.get("/")
def root():
    return {"message": "Quick Commerce API is running"}


@app.get("/health")
def health():
    return {"status": "ok"}


# ---------- Web page ----------
@app.get("/app", include_in_schema=False)
def web_page():
    # frontend/index.html sits in the main project folder, next to the backend folder
    return FileResponse(Path(__file__).resolve().parents[2] / "frontend" / "index.html")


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


# ---------- Auth ----------
@app.post("/signup", response_model=schemas.Customer, status_code=201)
def signup(data: schemas.SignupRequest, db: Session = Depends(get_db)):
    existing = db.query(models.Customer).filter(
        models.Customer.email == data.email
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="email already exists")

    customer = models.Customer(
        customer_name=data.customer_name,
        email=data.email,
        age=data.age,
        password_hash=auth.hash_password(data.password),
        role="customer",
    )
    db.add(customer)
    db.commit()
    db.refresh(customer)
    return customer


@app.post("/login", response_model=schemas.TokenOut)
def login(data: schemas.LoginRequest, request: Request, db: Session = Depends(get_db)):
    # Rate limit: 5 tries per minute for one email from one device
    ip = request.client.host if request.client else "unknown"
    allowed, wait = ratelimit.check(f"login:{ip}:{data.email}", limit=5, window=60)
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail=f"too many attempts, try again in {wait} seconds",
            headers={"Retry-After": str(wait)},
        )

    customer = db.query(models.Customer).filter(
        models.Customer.email == data.email
    ).first()
    if (
        customer is None
        or customer.password_hash is None
        or not auth.verify_password(data.password, customer.password_hash)
    ):
        raise HTTPException(status_code=401, detail="wrong email or password")

    token = auth.create_token(customer.customer_id, customer.role)
    return {"access_token": token, "token_type": "bearer"}


@app.get("/me", response_model=schemas.Customer)
def me(current: models.Customer = Depends(auth.get_current_customer)):
    return current


# ---------- Products (with cache) ----------
@app.get("/products", response_model=List[schemas.Product])
def get_products(
    response: Response,
    page: int = 1,
    limit: int = 10,
    db: Session = Depends(get_db),
):
    page = max(page, 1)
    limit = min(max(limit, 1), 50)

    start = time.perf_counter()
    key = f"products:{page}:{limit}"

    cached = cache.get(key)
    if cached is not None:
        response.headers["X-Cache"] = "HIT"
        response.headers["X-Time-ms"] = f"{(time.perf_counter() - start) * 1000:.3f}"
        return cached

    rows = (
        db.query(models.Product)
        .order_by(models.Product.product_id)
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )
    data = [schemas.Product.model_validate(r).model_dump() for r in rows]
    cache.set(key, data, ttl=30)

    response.headers["X-Cache"] = "MISS"
    response.headers["X-Time-ms"] = f"{(time.perf_counter() - start) * 1000:.3f}"
    return data


@app.get("/products/search", response_model=List[schemas.Product])
def search_products(
    q: str,
    page: int = 1,
    limit: int = 10,
    db: Session = Depends(get_db),
):
    # Prefix search: finds products whose name STARTS with q (not case sensitive)
    q = q.strip()
    if not q:
        raise HTTPException(status_code=400, detail="q is required")

    page = max(page, 1)
    limit = min(max(limit, 1), 50)

    # Escape the special characters so a user cannot break the pattern
    safe = q.lower().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")

    return (
        db.query(models.Product)
        .filter(func.lower(models.Product.product_name).like(safe + "%", escape="\\"))
        .order_by(models.Product.product_id)
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )


@app.post("/products", response_model=schemas.Product)
def create_product(product: schemas.ProductCreate, db: Session = Depends(get_db)):
    new_product = models.Product(**product.model_dump())
    db.add(new_product)
    db.commit()
    db.refresh(new_product)
    cache.clear()  # list changed, remove the saved answers
    return new_product


# ---------- Orders (login required) ----------
@app.post("/orders", status_code=201)
def create_order(
    data: schemas.OrderCreate,
    db: Session = Depends(get_db),
    current: models.Customer = Depends(auth.get_current_customer),
):
    # Rate limit: 10 orders per minute for one user
    allowed, wait = ratelimit.check(
        f"order:{current.customer_id}", limit=10, window=60
    )
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail=f"too many orders, try again in {wait} seconds",
            headers={"Retry-After": str(wait)},
        )

    order = models.Order(customer_id=current.customer_id)
    db.add(order)
    db.flush()  # gives order_id, nothing is saved yet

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
    cache.clear()  # stock changed, remove the saved answers
    return {"order_id": order.order_id}


@app.get("/my-orders")
def my_orders(
    db: Session = Depends(get_db),
    current: models.Customer = Depends(auth.get_current_customer),
):
    orders = (
        db.query(models.Order)
        .filter(models.Order.customer_id == current.customer_id)
        .order_by(models.Order.order_id.desc())
        .all()
    )
    return [
        {"order_id": o.order_id, "status": o.status, "created_at": o.created_at}
        for o in orders
    ]


@app.get("/orders/{order_id}")
def get_order(
    order_id: int,
    db: Session = Depends(get_db),
    current: models.Customer = Depends(auth.get_current_customer),
):
    order = db.query(models.Order).filter(
        models.Order.order_id == order_id
    ).first()
    if order is None:
        raise HTTPException(status_code=404, detail="order not found")

    # Own order only, admin can see all
    if order.customer_id != current.customer_id and current.role != "admin":
        raise HTTPException(status_code=403, detail="not allowed")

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


@app.patch("/orders/{order_id}/status")
def update_order_status(
    order_id: int,
    data: schemas.OrderStatusUpdate,
    db: Session = Depends(get_db),
    admin: models.Customer = Depends(require_admin),
):
    order = (
        db.query(models.Order)
        .filter(models.Order.order_id == order_id)
        .with_for_update()
        .first()
    )
    if order is None:
        raise HTTPException(status_code=404, detail="order not found")

    current_status = order.status or "placed"
    new_status = data.status

    if new_status not in ALLOWED_STATUS:
        raise HTTPException(status_code=400, detail="unknown status")
    if new_status not in ALLOWED_STATUS[current_status]:
        raise HTTPException(
            status_code=400,
            detail=f"cannot change from {current_status} to {new_status}",
        )

    # Cancelled order: give the stock back (same transaction)
    if new_status == "cancelled":
        items = db.query(models.OrderItem).filter(
            models.OrderItem.order_id == order_id
        ).all()
        for i in items:
            product = (
                db.query(models.Product)
                .filter(models.Product.product_id == i.product_id)
                .with_for_update()
                .first()
            )
            if product is not None:
                product.stock += i.quantity

    order.status = new_status
    db.commit()
    cache.clear()
    return {"order_id": order.order_id, "status": order.status}