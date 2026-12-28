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


# Create database tables
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Quick Commerce System",
    description="Instamart-style Quick Commerce Backend",
    version="1.0.0"
)


# Order status flow
ALLOWED_STATUS = {
    "placed": ["packed", "cancelled"],
    "packed": ["out_for_delivery", "cancelled"],
    "out_for_delivery": ["delivered"],
    "delivered": [],
    "cancelled": []
}


# ---------- ADMIN PERMISSION ----------
def require_admin(
    current: models.Customer = Depends(auth.get_current_customer)
):
    if current.role != "admin":
        raise HTTPException(status_code=403, detail="Admin only")
    return current


# ---------- CART HELPER ----------
def get_or_create_cart(
    db: Session,
    customer_id: int
):
    cart = db.query(models.Cart).filter(
        models.Cart.customer_id == customer_id
    ).first()

    if cart is None:
        cart = models.Cart(customer_id=customer_id)
        db.add(cart)

        try:
            db.commit()
            db.refresh(cart)
        except IntegrityError:
            db.rollback()
            cart = db.query(models.Cart).filter(
                models.Cart.customer_id == customer_id
            ).first()

    return cart


# ---------- CART RESPONSE HELPER ----------
def build_cart_response(
    db: Session,
    cart: models.Cart
):
    items = (
        db.query(models.CartItem, models.Product)
        .join(
            models.Product,
            models.CartItem.product_id == models.Product.product_id
        )
        .filter(models.CartItem.cart_id == cart.cart_id)
        .all()
    )

    cart_items = []
    total_amount = 0

    for cart_item, product in items:
        line_total = product.price * cart_item.quantity
        total_amount += line_total

        cart_items.append({
            "cart_item_id": cart_item.cart_item_id,
            "product_id": product.product_id,
            "product_name": product.product_name,
            "price": product.price,
            "quantity": cart_item.quantity,
            "stock": product.stock,
            "line_total": round(line_total, 2)
        })

    return {
        "cart_id": cart.cart_id,
        "customer_id": cart.customer_id,
        "items": cart_items,
        "total_items": sum(item["quantity"] for item in cart_items),
        "total_amount": round(total_amount, 2)
    }


# ---------- HOME ----------
@app.get("/")
def root():
    return {
        "message": "Quick Commerce API is running",
        "status": "success"
    }


@app.get("/health")
def health():
    return {"status": "healthy"}


# ---------- FRONTEND ----------
@app.get("/app", include_in_schema=False)
def web_page():
    html_file = (
        Path(__file__).resolve().parents[2]
        / "frontend"
        / "index.html"
    )

    if not html_file.is_file():
        raise HTTPException(
            status_code=404,
            detail=f"Frontend file not found: {html_file}"
        )

    return FileResponse(
        html_file,
        media_type="text/html",
        headers={"Cache-Control": "no-store"}
    )


# ---------- CUSTOMERS ----------
@app.get("/customers", response_model=List[schemas.Customer])
def get_customers(
    db: Session = Depends(get_db),
    admin: models.Customer = Depends(require_admin)
):
    return db.query(models.Customer).all()


# ---------- SIGNUP ----------
@app.post(
    "/signup",
    response_model=schemas.Customer,
    status_code=201
)
def signup(
    data: schemas.SignupRequest,
    db: Session = Depends(get_db)
):
    existing = db.query(models.Customer).filter(
        models.Customer.email == data.email
    ).first()

    if existing:
        raise HTTPException(
            status_code=400,
            detail="Email already exists"
        )

    customer = models.Customer(
        customer_name=data.customer_name,
        email=data.email,
        city=data.city,
        age=data.age,
        password_hash=auth.hash_password(data.password),
        role="customer"
    )

    db.add(customer)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail="Email already exists"
        )

    db.refresh(customer)
    return customer


# ---------- LOGIN ----------
@app.post("/login", response_model=schemas.TokenOut)
def login(
    data: schemas.LoginRequest,
    request: Request,
    db: Session = Depends(get_db)
):
    ip = request.client.host if request.client else "unknown"

    allowed, wait = ratelimit.check(
        f"login:{ip}:{data.email}",
        limit=5,
        window=60
    )

    if not allowed:
        raise HTTPException(
            status_code=429,
            detail=f"Too many attempts. Try again in {wait} seconds",
            headers={"Retry-After": str(wait)}
        )

    customer = db.query(models.Customer).filter(
        models.Customer.email == data.email
    ).first()

    if (
        customer is None
        or customer.password_hash is None
        or not auth.verify_password(
            data.password,
            customer.password_hash
        )
    ):
        raise HTTPException(
            status_code=401,
            detail="Wrong email or password"
        )

    token = auth.create_token(
        customer.customer_id,
        customer.role
    )

    return {
        "access_token": token,
        "token_type": "bearer"
    }


# ---------- CURRENT CUSTOMER ----------
@app.get("/me", response_model=schemas.Customer)
def me(
    current: models.Customer = Depends(auth.get_current_customer)
):
    return current


# ---------- GET PRODUCTS ----------
@app.get("/products", response_model=List[schemas.Product])
def get_products(
    response: Response,
    page: int = 1,
    limit: int = 10,
    db: Session = Depends(get_db)
):
    page = max(page, 1)
    limit = min(max(limit, 1), 50)

    start = time.perf_counter()
    key = f"products:{page}:{limit}"

    cached = cache.get(key)

    if cached is not None:
        response.headers["X-Cache"] = "HIT"
        response.headers["X-Time-ms"] = str(
            (time.perf_counter() - start) * 1000
        )
        return cached

    rows = (
        db.query(models.Product)
        .order_by(models.Product.product_id)
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )

    data = [
        schemas.Product.model_validate(row).model_dump()
        for row in rows
    ]

    cache.set(key, data, ttl=30)

    response.headers["X-Cache"] = "MISS"
    response.headers["X-Time-ms"] = str(
        (time.perf_counter() - start) * 1000
    )

    return data


# ---------- SEARCH PRODUCTS ----------
@app.get("/products/search", response_model=List[schemas.Product])
def search_products(
    q: str,
    page: int = 1,
    limit: int = 10,
    db: Session = Depends(get_db)
):
    q = q.strip()

    if not q:
        raise HTTPException(
            status_code=400,
            detail="Search query is required"
        )

    page = max(page, 1)
    limit = min(max(limit, 1), 50)

    safe = (
        q.lower()
        .replace("\\", "\\\\")
        .replace("%", "\\%")
        .replace("_", "\\_")
    )

    return (
        db.query(models.Product)
        .filter(
            func.lower(models.Product.product_name).like(
                safe + "%",
                escape="\\"
            )
        )
        .order_by(models.Product.product_id)
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )


# ---------- ADD PRODUCT (ADMIN) ----------
@app.post("/products", response_model=schemas.Product)
def create_product(
    product: schemas.ProductCreate,
    db: Session = Depends(get_db),
    admin: models.Customer = Depends(require_admin)
):
    new_product = models.Product(**product.model_dump())

    db.add(new_product)
    db.commit()
    db.refresh(new_product)

    cache.clear()

    return new_product


# ==========================================
# PERSISTENT SHOPPING CART
# ==========================================

# ---------- GET CART ----------
@app.get("/cart")
def get_cart(
    db: Session = Depends(get_db),
    current: models.Customer = Depends(auth.get_current_customer)
):
    cart = get_or_create_cart(db, current.customer_id)

    return build_cart_response(db, cart)


# ---------- ADD ITEM TO CART ----------
@app.post("/cart/items", status_code=201)
def add_cart_item(
    data: schemas.CartItemAdd,
    db: Session = Depends(get_db),
    current: models.Customer = Depends(auth.get_current_customer)
):
    try:
        product = db.query(models.Product).filter(
            models.Product.product_id == data.product_id
        ).first()

        if product is None:
            raise HTTPException(
                status_code=404,
                detail="Product not found"
            )

        cart = get_or_create_cart(db, current.customer_id)

        cart_item = db.query(models.CartItem).filter(
            models.CartItem.cart_id == cart.cart_id,
            models.CartItem.product_id == data.product_id
        ).first()

        new_quantity = data.quantity

        if cart_item:
            new_quantity += cart_item.quantity

        if new_quantity > product.stock:
            raise HTTPException(
                status_code=400,
                detail=f"Only {product.stock} units available"
            )

        if cart_item:
            cart_item.quantity = new_quantity
        else:
            cart_item = models.CartItem(
                cart_id=cart.cart_id,
                product_id=data.product_id,
                quantity=data.quantity
            )
            db.add(cart_item)

        db.commit()

        return build_cart_response(db, cart)

    except Exception:
        db.rollback()
        raise


# ---------- UPDATE CART ITEM ----------
@app.patch("/cart/items/{cart_item_id}")
def update_cart_item(
    cart_item_id: int,
    data: schemas.CartItemUpdate,
    db: Session = Depends(get_db),
    current: models.Customer = Depends(auth.get_current_customer)
):
    cart = db.query(models.Cart).filter(
        models.Cart.customer_id == current.customer_id
    ).first()

    if cart is None:
        raise HTTPException(status_code=404, detail="Cart not found")

    cart_item = db.query(models.CartItem).filter(
        models.CartItem.cart_item_id == cart_item_id,
        models.CartItem.cart_id == cart.cart_id
    ).first()

    if cart_item is None:
        raise HTTPException(
            status_code=404,
            detail="Cart item not found"
        )

    product = db.query(models.Product).filter(
        models.Product.product_id == cart_item.product_id
    ).first()

    if product is None:
        raise HTTPException(status_code=404, detail="Product not found")

    if data.quantity > product.stock:
        raise HTTPException(
            status_code=400,
            detail=f"Only {product.stock} units available"
        )

    cart_item.quantity = data.quantity

    db.commit()

    return build_cart_response(db, cart)


# ---------- REMOVE CART ITEM ----------
@app.delete("/cart/items/{cart_item_id}")
def remove_cart_item(
    cart_item_id: int,
    db: Session = Depends(get_db),
    current: models.Customer = Depends(auth.get_current_customer)
):
    cart = db.query(models.Cart).filter(
        models.Cart.customer_id == current.customer_id
    ).first()

    if cart is None:
        raise HTTPException(status_code=404, detail="Cart not found")

    cart_item = db.query(models.CartItem).filter(
        models.CartItem.cart_item_id == cart_item_id,
        models.CartItem.cart_id == cart.cart_id
    ).first()

    if cart_item is None:
        raise HTTPException(
            status_code=404,
            detail="Cart item not found"
        )

    db.delete(cart_item)
    db.commit()

    return build_cart_response(db, cart)


# ---------- CLEAR CART ----------
@app.delete("/cart")
def clear_cart(
    db: Session = Depends(get_db),
    current: models.Customer = Depends(auth.get_current_customer)
):
    cart = db.query(models.Cart).filter(
        models.Cart.customer_id == current.customer_id
    ).first()

    if cart is None:
        return {
            "message": "Cart is already empty",
            "items": []
        }

    db.query(models.CartItem).filter(
        models.CartItem.cart_id == cart.cart_id
    ).delete(synchronize_session=False)

    db.commit()

    return build_cart_response(db, cart)


# ==========================================
# ORDERS
# ==========================================

# ---------- CREATE ORDER ----------
@app.post("/orders", status_code=201)
def create_order(
    data: schemas.OrderCreate,
    db: Session = Depends(get_db),
    current: models.Customer = Depends(auth.get_current_customer)
):
    allowed, wait = ratelimit.check(
        f"order:{current.customer_id}",
        limit=10,
        window=60
    )

    if not allowed:
        raise HTTPException(
            status_code=429,
            detail=f"Too many orders. Try again in {wait} seconds",
            headers={"Retry-After": str(wait)}
        )

    if not data.items:
        raise HTTPException(
            status_code=400,
            detail="Order must contain at least one item"
        )

    try:
        order = models.Order(
            customer_id=current.customer_id
        )

        db.add(order)
        db.flush()

        # Lock products in one fixed order, so two orders cannot block each other
        for item in sorted(data.items, key=lambda i: i.product_id):

            if item.quantity <= 0:
                raise HTTPException(
                    status_code=400,
                    detail="Quantity must be positive"
                )

            product = (
                db.query(models.Product)
                .filter(
                    models.Product.product_id == item.product_id
                )
                .with_for_update()
                .first()
            )

            if product is None:
                raise HTTPException(
                    status_code=404,
                    detail="Product not found"
                )

            if product.stock < item.quantity:
                raise HTTPException(
                    status_code=400,
                    detail=f"Not enough stock for {product.product_name}"
                )

            product.stock -= item.quantity

            order_item = models.OrderItem(
                order_id=order.order_id,
                product_id=item.product_id,
                quantity=item.quantity
            )

            db.add(order_item)

        # Clear this customer's cart in the same transaction
        cart = db.query(models.Cart).filter(
            models.Cart.customer_id == current.customer_id
        ).first()

        if cart:
            db.query(models.CartItem).filter(
                models.CartItem.cart_id == cart.cart_id
            ).delete(synchronize_session=False)

        db.commit()
        db.refresh(order)

        cache.clear()

        return {"order_id": order.order_id}

    except Exception:
        db.rollback()
        raise


# ---------- MY ORDERS ----------
@app.get("/my-orders")
def my_orders(
    db: Session = Depends(get_db),
    current: models.Customer = Depends(auth.get_current_customer)
):
    orders = (
        db.query(models.Order)
        .filter(
            models.Order.customer_id == current.customer_id
        )
        .order_by(models.Order.order_id.desc())
        .all()
    )

    # Order items do not store the price paid, so totals use the current product price
    totals = dict(
        db.query(
            models.OrderItem.order_id,
            func.sum(models.OrderItem.quantity * models.Product.price)
        )
        .join(
            models.Product,
            models.OrderItem.product_id == models.Product.product_id
        )
        .join(
            models.Order,
            models.OrderItem.order_id == models.Order.order_id
        )
        .filter(models.Order.customer_id == current.customer_id)
        .group_by(models.OrderItem.order_id)
        .all()
    )

    return [
        {
            "order_id": order.order_id,
            "status": order.status,
            "created_at": order.created_at,
            "total_amount": round(totals.get(order.order_id, 0), 2)
        }
        for order in orders
    ]


# ---------- ORDER DETAILS ----------
@app.get("/orders/{order_id}")
def get_order(
    order_id: int,
    db: Session = Depends(get_db),
    current: models.Customer = Depends(auth.get_current_customer)
):
    order = db.query(models.Order).filter(
        models.Order.order_id == order_id
    ).first()

    if order is None:
        raise HTTPException(
            status_code=404,
            detail="Order not found"
        )

    if (
        order.customer_id != current.customer_id
        and current.role != "admin"
    ):
        raise HTTPException(
            status_code=403,
            detail="Not allowed"
        )

    items = db.query(models.OrderItem).filter(
        models.OrderItem.order_id == order_id
    ).all()

    return {
        "order_id": order.order_id,
        "customer_id": order.customer_id,
        "status": order.status,
        "items": [
            {
                "product_id": item.product_id,
                "quantity": item.quantity
            }
            for item in items
        ]
    }


# ---------- UPDATE ORDER STATUS (ADMIN) ----------
@app.patch("/orders/{order_id}/status")
def update_order_status(
    order_id: int,
    data: schemas.OrderStatusUpdate,
    db: Session = Depends(get_db),
    admin: models.Customer = Depends(require_admin)
):
    try:
        order = (
            db.query(models.Order)
            .filter(models.Order.order_id == order_id)
            .with_for_update()
            .first()
        )

        if order is None:
            raise HTTPException(
                status_code=404,
                detail="Order not found"
            )

        current_status = order.status or "placed"
        new_status = data.status

        if new_status not in ALLOWED_STATUS:
            raise HTTPException(
                status_code=400,
                detail="Unknown status"
            )

        if new_status not in ALLOWED_STATUS[current_status]:
            raise HTTPException(
                status_code=400,
                detail=f"Cannot change from {current_status} to {new_status}"
            )

        # Return stock if order is cancelled
        if new_status == "cancelled":

            items = db.query(models.OrderItem).filter(
                models.OrderItem.order_id == order_id
            ).all()

            for item in items:
                product = (
                    db.query(models.Product)
                    .filter(
                        models.Product.product_id == item.product_id
                    )
                    .with_for_update()
                    .first()
                )

                if product is not None:
                    product.stock += item.quantity

        order.status = new_status

        db.commit()
        cache.clear()

        return {
            "order_id": order.order_id,
            "status": order.status
        }

    except Exception:
        db.rollback()
        raise
