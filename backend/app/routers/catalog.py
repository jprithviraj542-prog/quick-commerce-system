import re
import time
from typing import Annotated, List, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import and_, case, func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import auth, cache, models, schemas
from ..database import get_db

router = APIRouter(tags=["Products"])

Page = Annotated[int, Query(ge=1, le=10_000)]
Limit = Annotated[int, Query(ge=1, le=100)]
Sort = Literal["default", "price_asc", "price_desc", "name", "popular"]


def sold_quantities(db: Session):
    """Units sold per product, without cancelled orders."""
    return (
        db.query(models.OrderItem.product_id, func.sum(models.OrderItem.quantity).label("sold"))
        .join(models.Order, models.Order.order_id == models.OrderItem.order_id)
        .filter(models.Order.status != "cancelled")
        .group_by(models.OrderItem.product_id)
        .subquery()
    )


def dump(rows):
    return [schemas.Product.model_validate(row).model_dump() for row in rows]


@router.get("/products", response_model=List[schemas.Product])
def list_products(
    response: Response,
    page: Page = 1,
    limit: Limit = 10,
    category: Annotated[Optional[List[str]], Query(description="Category slug. Can be repeated.")] = None,
    essential: Optional[bool] = None,
    in_stock: bool = False,
    sort: Sort = "default",
    db: Session = Depends(get_db),
):
    """One page of products. The header X-Total-Count has the number of all matches."""
    start = time.perf_counter()
    slugs = sorted({c.replace("\x00", "") for c in category or []})
    key = f"products:{page}:{limit}:{slugs}:{essential}:{in_stock}:{sort}"
    cached = cache.get(key)
    response.headers["X-Cache"] = "MISS" if cached is None else "HIT"

    if cached is None:
        query = db.query(models.Product)
        if slugs:
            query = query.filter(models.Product.category_ref.has(models.Category.slug.in_(slugs)))
        if essential is not None:
            query = query.filter(models.Product.is_essential == essential)
        if in_stock:
            query = query.filter(models.Product.stock > 0)
        total = query.count()

        order = [models.Product.product_id]
        if sort == "price_asc":
            order.insert(0, models.Product.price)
        elif sort == "price_desc":
            order.insert(0, models.Product.price.desc())
        elif sort == "name":
            order.insert(0, func.lower(models.Product.product_name))
        elif sort == "popular":
            sold = sold_quantities(db)
            query = query.outerjoin(sold, sold.c.product_id == models.Product.product_id)
            order.insert(0, func.coalesce(sold.c.sold, 0).desc())

        cached = (total, dump(query.order_by(*order).offset((page - 1) * limit).limit(limit)))
        cache.set(key, cached, ttl=30)

    total, data = cached
    response.headers["X-Total-Count"] = str(total)
    response.headers["X-Time-ms"] = f"{(time.perf_counter() - start) * 1000:.2f}"
    return data


@router.get("/search", response_model=List[schemas.Product])
@router.get("/products/search", response_model=List[schemas.Product], include_in_schema=False)
def search_products(
    response: Response,
    q: Annotated[str, Query(max_length=100)],
    page: Page = 1,
    limit: Limit = 10,
    db: Session = Depends(get_db),
):
    """Every word must appear in the product name or its category."""
    words = q.replace("\x00", "").lower().split()
    if not words:
        raise HTTPException(400, "Search query is required")

    name = func.lower(models.Product.product_name)
    category = func.lower(func.coalesce(models.Category.name, ""))
    query = (
        db.query(models.Product)
        .outerjoin(models.Category, models.Product.category_id == models.Category.category_id)
        .filter(and_(*[
            or_(name.contains(w, autoescape=True), category.contains(w, autoescape=True)) for w in words
        ]))
    )
    text = " ".join(words)
    best_first = case(
        (name.startswith(text, autoescape=True), 0),
        (name.contains(text, autoescape=True), 1),
        else_=2,
    )
    response.headers["X-Total-Count"] = str(query.count())
    return query.order_by(best_first, models.Product.product_id).offset((page - 1) * limit).limit(limit).all()


@router.get("/products/recommended", response_model=List[schemas.Product])
def recommended(
    limit: Limit = 12,
    db: Session = Depends(get_db),
    current: models.Customer = Depends(auth.get_current_customer),
):
    """In-stock products this customer has not bought, from the categories they buy most.
    Empty for a customer with no orders."""
    mine = db.query(models.OrderItem.product_id).join(models.Order).filter(
        models.Order.customer_id == current.customer_id, models.Order.status != "cancelled"
    )
    favourite = (
        db.query(models.Product.category_id, func.sum(models.OrderItem.quantity).label("bought"))
        .join(models.OrderItem, models.OrderItem.product_id == models.Product.product_id)
        .join(models.Order)
        .filter(models.Order.customer_id == current.customer_id, models.Order.status != "cancelled")
        .group_by(models.Product.category_id)
        .subquery()
    )
    return (
        db.query(models.Product)
        .join(favourite, favourite.c.category_id == models.Product.category_id)
        .filter(models.Product.stock > 0, models.Product.product_id.notin_(mine))
        .order_by(favourite.c.bought.desc(), models.Product.product_id)
        .limit(limit)
        .all()
    )


@router.get("/products/{product_id}", response_model=schemas.ProductDetail)
def get_product(product_id: schemas.Id, db: Session = Depends(get_db)):
    product = db.get(models.Product, product_id)
    if product is None:
        raise HTTPException(404, "Product not found")
    detail = schemas.ProductDetail.model_validate(product)
    if product.category_id:
        detail.related = [
            schemas.Product.model_validate(row) for row in db.query(models.Product)
            .filter(models.Product.category_id == product.category_id, models.Product.product_id != product_id)
            .order_by((models.Product.stock > 0).desc(), models.Product.product_id)
            .limit(8)
        ]
    return detail


@router.get("/categories", response_model=List[schemas.Category])
def list_categories(db: Session = Depends(get_db)):
    """Categories that have products. The picture is one of the category's own products."""
    cached = cache.get("categories")
    if cached is None:
        rows = (
            db.query(
                models.Category,
                func.count(models.Product.product_id),
                func.min(models.Product.image_path),
            )
            .join(models.Product, models.Product.category_id == models.Category.category_id)
            .group_by(models.Category.category_id)
            .order_by(models.Category.sort_order, models.Category.name)
            .all()
        )
        cached = [
            {"category_id": c.category_id, "name": c.name, "slug": c.slug, "product_count": n, "image_path": image}
            for c, n, image in rows
        ]
        cache.set("categories", cached, ttl=30)
    return cached


def find_or_create_category(db: Session, name: str) -> models.Category:
    found = db.query(models.Category).filter(func.lower(models.Category.name) == name.lower()).first()
    if found:
        return found
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "category"
    taken = db.query(models.Category).filter_by(slug=slug).first()
    category = models.Category(name=name, slug=f"{slug}-{int(time.time())}" if taken else slug)
    db.add(category)
    db.flush()
    return category


@router.post("/products", response_model=schemas.Product, status_code=201)
def create_product(
    data: schemas.ProductCreate,
    db: Session = Depends(get_db),
    admin: models.Customer = Depends(auth.require_admin),
):
    values = data.model_dump(exclude={"category"})
    try:
        if data.category:
            values["category_id"] = find_or_create_category(db, data.category).category_id
        product = models.Product(**values)
        db.add(product)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "This category was just added by someone else. Try again.")
    db.refresh(product)
    cache.clear()
    return product
