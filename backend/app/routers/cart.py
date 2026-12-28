from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from .. import auth, config, models, schemas
from ..database import get_db

router = APIRouter(prefix="/cart", tags=["Cart"])


def lock_cart(db: Session, customer_id: int) -> models.Cart:
    """Creates the cart if needed, and makes this customer's other requests wait until we finish."""
    db.execute(insert(models.Cart).values(customer_id=customer_id).on_conflict_do_nothing())
    return db.query(models.Cart).filter_by(customer_id=customer_id).with_for_update().one()


def cart_rows(db: Session, customer_id: int):
    return (
        db.query(models.CartItem, models.Product)
        .join(models.Cart, models.Cart.cart_id == models.CartItem.cart_id)
        .join(models.Product, models.Product.product_id == models.CartItem.product_id)
        .filter(models.Cart.customer_id == customer_id)
        .order_by(models.CartItem.cart_item_id)
        .all()
    )


def cart_response(db: Session, customer_id: int):
    rows = cart_rows(db, customer_id)
    subtotal = sum((product.price * item.quantity for item, product in rows), Decimal("0"))
    fee = config.delivery_fee(subtotal)
    return {
        "items": [
            {
                "cart_item_id": item.cart_item_id,
                "product_id": product.product_id,
                "product_name": product.product_name,
                "unit": product.unit,
                "image_path": product.image_path,
                "price": product.price,
                "quantity": item.quantity,
                "stock": product.stock,
                "line_total": product.price * item.quantity,
            }
            for item, product in rows
        ],
        "total_items": sum(item.quantity for item, _ in rows),
        "subtotal": subtotal,
        "delivery_fee": fee,
        "total": subtotal + fee,
        "free_delivery_over": config.FREE_DELIVERY_OVER,
    }


def check_stock(product: models.Product, quantity: int):
    if quantity > product.stock:
        raise HTTPException(
            400, f"Only {product.stock} units available" if product.stock else f"{product.product_name} is out of stock"
        )


def own_item(db: Session, cart: models.Cart, cart_item_id: int) -> models.CartItem:
    item = db.query(models.CartItem).filter_by(cart_item_id=cart_item_id, cart_id=cart.cart_id).first()
    if item is None:
        raise HTTPException(404, "Cart item not found")
    return item


@router.get("", response_model=schemas.CartOut)
def get_cart(db: Session = Depends(get_db), current: models.Customer = Depends(auth.get_current_customer)):
    return cart_response(db, current.customer_id)


@router.post("/items", response_model=schemas.CartOut, status_code=201)
def add_item(
    data: schemas.CartItemAdd,
    db: Session = Depends(get_db),
    current: models.Customer = Depends(auth.get_current_customer),
):
    customer_id = current.customer_id
    product = db.get(models.Product, data.product_id)
    if product is None:
        raise HTTPException(404, "Product not found")

    cart = lock_cart(db, customer_id)
    item = db.query(models.CartItem).filter_by(cart_id=cart.cart_id, product_id=data.product_id).first()
    quantity = data.quantity + (item.quantity if item else 0)
    check_stock(product, quantity)
    if item:
        item.quantity = quantity
    else:
        db.add(models.CartItem(cart_id=cart.cart_id, product_id=data.product_id, quantity=quantity))
    db.commit()
    return cart_response(db, customer_id)


@router.patch("/items/{cart_item_id}", response_model=schemas.CartOut)
def change_quantity(
    cart_item_id: schemas.Id,
    data: schemas.CartItemUpdate,
    db: Session = Depends(get_db),
    current: models.Customer = Depends(auth.get_current_customer),
):
    customer_id = current.customer_id
    item = own_item(db, lock_cart(db, customer_id), cart_item_id)
    check_stock(db.get(models.Product, item.product_id), data.quantity)
    item.quantity = data.quantity
    db.commit()
    return cart_response(db, customer_id)


@router.delete("/items/{cart_item_id}", response_model=schemas.CartOut)
def remove_item(
    cart_item_id: schemas.Id,
    db: Session = Depends(get_db),
    current: models.Customer = Depends(auth.get_current_customer),
):
    customer_id = current.customer_id
    db.delete(own_item(db, lock_cart(db, customer_id), cart_item_id))
    db.commit()
    return cart_response(db, customer_id)


@router.delete("", response_model=schemas.CartOut)
def clear_cart(db: Session = Depends(get_db), current: models.Customer = Depends(auth.get_current_customer)):
    customer_id = current.customer_id
    cart = lock_cart(db, customer_id)
    db.query(models.CartItem).filter_by(cart_id=cart.cart_id).delete()
    db.commit()
    return cart_response(db, customer_id)
