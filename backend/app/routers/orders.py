from decimal import Decimal
from typing import Annotated, List, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Response
from sqlalchemy.orm import Session, selectinload

from .. import auth, cache, config, models, ratelimit, schemas
from ..database import get_db
from .cart import lock_cart
from .catalog import Limit, Page

router = APIRouter(tags=["Orders"])

# Each status and the ones that may follow it
NEXT_STATUS = {
    "placed": ["packed", "cancelled"],
    "packed": ["out_for_delivery", "cancelled"],
    "out_for_delivery": ["delivered"],
    "delivered": [],
    "cancelled": [],
}


def order_response(order: models.Order):
    estimated = order.total is None
    lines = []
    for item in order.items:
        price = item.unit_price if item.unit_price is not None else item.product.price
        lines.append({
            "product_id": item.product_id,
            "product_name": item.product_name or item.product.product_name,
            "image_path": item.product.image_path,
            "quantity": item.quantity,
            "unit_price": price,
            "line_total": price * item.quantity,
        })
    subtotal = sum((line["line_total"] for line in lines), Decimal("0")) if estimated else order.subtotal
    payment = order.payment
    return {
        "order_id": order.order_id,
        "order_number": f"QK{order.order_id:06d}",
        "status": order.status,
        "created_at": order.created_at,
        "items": lines,
        "subtotal": subtotal,
        "delivery_fee": order.delivery_fee or 0,
        "total": subtotal if estimated else order.total,
        "amounts_are_estimated": estimated,
        "payment": payment and {
            "method": payment.method,
            "label": config.PAYMENT_METHODS[payment.method],
            "status": payment.status,
        },
        "delivery_address": order.delivery_address,
        "can_cancel": order.status == "placed",
    }


@router.post("/orders", response_model=schemas.OrderOut, status_code=201)
def create_order(
    data: schemas.OrderCreate,
    response: Response,
    idempotency_key: Annotated[Optional[str], Header(min_length=8, max_length=64, pattern="^[A-Za-z0-9_-]+$")] = None,
    db: Session = Depends(get_db),
    current: models.Customer = Depends(auth.get_current_customer),
):
    """Turns the saved cart into an order: everything is saved, or nothing is.

    Send a new Idempotency-Key for each checkout. Repeating the request with the same key
    returns the first order (status 200) instead of making another."""
    customer_id = current.customer_id
    ratelimit.enforce(f"order:{customer_id}", 10, 60, "Too many orders.")

    # A double click waits here until the first request has finished
    cart = lock_cart(db, customer_id)
    if idempotency_key:
        earlier = db.query(models.Order).filter_by(customer_id=customer_id, idempotency_key=idempotency_key).first()
        if earlier:
            response.status_code = 200
            return order_response(earlier)

    address = db.query(models.Address).filter_by(address_id=data.address_id, customer_id=customer_id).first()
    if address is None:
        raise HTTPException(404, "Address not found")

    quantities = dict(
        db.query(models.CartItem.product_id, models.CartItem.quantity).filter_by(cart_id=cart.cart_id).all()
    )
    if not quantities:
        raise HTTPException(400, "Your cart is empty")

    # Lock products in one fixed order, so two orders cannot block each other
    products = (
        db.query(models.Product)
        .filter(models.Product.product_id.in_(quantities))
        .order_by(models.Product.product_id)
        .with_for_update(of=models.Product)
        .populate_existing()
        .all()
    )
    subtotal = Decimal("0")
    for product in products:
        quantity = quantities[product.product_id]
        if product.stock < quantity:
            raise HTTPException(409, f"Not enough stock for {product.product_name}: {product.stock} left")
        product.stock -= quantity
        subtotal += product.price * quantity

    fee = config.delivery_fee(subtotal)
    total = subtotal + fee
    if data.expected_total is not None and round(Decimal(str(data.expected_total)), 2) != total:
        raise HTTPException(409, "Prices or cart items changed. Check the new total and try again.")

    order = models.Order(
        customer_id=customer_id,
        status="placed",
        subtotal=subtotal,
        delivery_fee=fee,
        total=total,
        delivery_address=schemas.AddressOut.model_validate(address).model_dump(exclude={"address_id"}),
        idempotency_key=idempotency_key,
        items=[
            models.OrderItem(
                product_id=p.product_id,
                product_name=p.product_name,
                unit_price=p.price,
                quantity=quantities[p.product_id],
            )
            for p in products
        ],
        # No gateway is connected, so the online method only records a test payment
        payment=models.Payment(
            method=data.payment_method,
            status="pending" if data.payment_method == "cod" else "test_paid",
            amount=total,
        ),
    )
    db.add(order)
    db.query(models.CartItem).filter_by(cart_id=cart.cart_id).delete()
    db.commit()
    cache.clear()
    db.refresh(order)
    return order_response(order)


@router.get("/orders", response_model=List[schemas.OrderOut])
@router.get("/my-orders", response_model=List[schemas.OrderOut], include_in_schema=False)
def my_orders(
    response: Response,
    page: Page = 1,
    limit: Limit = 20,
    db: Session = Depends(get_db),
    current: models.Customer = Depends(auth.get_current_customer),
):
    """This customer's orders, newest first. The header X-Total-Count has the number of all orders."""
    query = db.query(models.Order).filter_by(customer_id=current.customer_id)
    response.headers["X-Total-Count"] = str(query.count())
    orders = (
        query.options(selectinload(models.Order.items), selectinload(models.Order.payment))
        .order_by(models.Order.order_id.desc())
        .offset((page - 1) * limit)
        .limit(limit)
        .all()
    )
    return [order_response(order) for order in orders]


def find_order(db: Session, order_id: int, current: models.Customer, lock: bool = False) -> models.Order:
    query = db.query(models.Order).filter_by(order_id=order_id)
    order = (query.with_for_update() if lock else query).first()
    if order is None:
        raise HTTPException(404, "Order not found")
    if order.customer_id != current.customer_id and current.role != "admin":
        raise HTTPException(403, "Not allowed")
    return order


@router.get("/orders/{order_id}", response_model=schemas.OrderOut)
def get_order(
    order_id: schemas.Id,
    db: Session = Depends(get_db),
    current: models.Customer = Depends(auth.get_current_customer),
):
    return order_response(find_order(db, order_id, current))


def set_status(db: Session, order: models.Order, new_status: str):
    """Moves a locked order to its next status, with its stock and payment."""
    if new_status not in NEXT_STATUS:
        raise HTTPException(400, "Unknown status")
    if new_status not in NEXT_STATUS[order.status]:
        raise HTTPException(400, f"Cannot change from {order.status} to {new_status}")

    if new_status == "cancelled":
        # Same locking order as create_order
        for item in sorted(order.items, key=lambda i: i.product_id):
            db.query(models.Product).filter_by(product_id=item.product_id).update(
                {"stock": models.Product.stock + item.quantity}
            )
        if order.payment:
            order.payment.status = "test_refunded" if order.payment.status == "test_paid" else "cancelled"
    if new_status == "delivered" and order.payment and order.payment.method == "cod":
        order.payment.status = "collected"

    order.status = new_status
    db.commit()
    cache.clear()
    db.refresh(order)
    return order_response(order)


@router.post("/orders/{order_id}/cancel", response_model=schemas.OrderOut)
def cancel_order(
    order_id: schemas.Id,
    db: Session = Depends(get_db),
    current: models.Customer = Depends(auth.get_current_customer),
):
    """A customer can cancel until the order is packed."""
    order = find_order(db, order_id, current, lock=True)
    if order.status != "placed":
        raise HTTPException(400, "This order can no longer be cancelled")
    return set_status(db, order, "cancelled")


@router.patch("/orders/{order_id}/status", response_model=schemas.OrderOut)
def update_status(
    order_id: schemas.Id,
    data: schemas.OrderStatusUpdate,
    db: Session = Depends(get_db),
    admin: models.Customer = Depends(auth.require_admin),
):
    return set_status(db, find_order(db, order_id, admin, lock=True), data.status)
