"""Adds the grocery products and their pictures: python -m backend.seed_catalog

Safe to run again. Products that exist keep their name, price and stock.
An id that already belongs to a different product is left alone and reported.
"""
import json
from pathlib import Path

from sqlalchemy import func, text
from sqlalchemy.orm import Session

from .app import models
from .app.database import SessionLocal
from .app.routers.catalog import find_or_create_category

CATALOG = Path(__file__).parent / "data" / "catalog.json"
CATEGORY_ORDER = ["Fruits", "Vegetables", "Dairy", "Bakery", "Snacks", "Beverages",
                  "Grocery", "Personal Care", "Household"]


def seed(db: Session):
    added = skipped = 0
    for entry in json.loads(CATALOG.read_text(encoding="utf-8")):
        product = db.get(models.Product, entry["product_id"])
        if product is None:
            category = find_or_create_category(db, entry["category"])
            if category.name in CATEGORY_ORDER:
                category.sort_order = CATEGORY_ORDER.index(category.name) * 10 + 10
            product = models.Product(
                product_id=entry["product_id"], product_name=entry["product_name"],
                category_id=category.category_id, price=entry["price"], stock=entry["stock"],
            )
            db.add(product)
            added += 1
        elif product.product_name != entry["product_name"]:
            print(f"Skipped {entry['product_id']}: it is '{product.product_name}', not '{entry['product_name']}'")
            skipped += 1
            continue
        product.unit = entry["unit"]
        product.description = entry["description"]
        product.is_essential = entry["is_essential"]
        product.image_path = f"/static/images/products/{entry['image']}"
        product.image_status = entry["image_status"]
    db.flush()
    # The ids above are fixed, so move the automatic numbering past them
    db.execute(text("SELECT setval(pg_get_serial_sequence('products', 'product_id'), :top)"),
               {"top": db.query(func.max(models.Product.product_id)).scalar()})
    db.commit()
    return added, skipped


if __name__ == "__main__":
    with SessionLocal() as session:
        added, skipped = seed(session)
    print(f"Added {added} products, skipped {skipped}. The rest got their picture and description.")
