"""Shop page, security headers, error pages, migrations and catalogue."""
import json
from pathlib import Path

import pytest
from alembic import command
from sqlalchemy import inspect, text

from backend.app import models
from backend.app.database import engine, get_db
from backend.app.main import app
from backend.seed_catalog import CATALOG, seed
from conftest import ALEMBIC

FRONTEND = Path(__file__).resolve().parents[1] / "frontend"


def test_shop_opens_with_its_files(client):
    page = client.get("/app")
    assert page.status_code == 200 and "QuickKart" in page.text
    assert client.get("/", follow_redirects=False).headers["location"] == "/app"
    for file in ("css/app.css", "js/app.js"):
        assert client.get(f"/static/{file}").status_code == 200


def test_private_files_cannot_be_opened(client):
    for path in ("/static/../../.env", "/static/%2e%2e/%2e%2e/.env", "/.env", "/static/..%5c..%5c.env"):
        assert client.get(path).status_code == 404


def test_security_headers(client):
    headers = client.get("/app").headers
    assert "default-src 'self'" in headers["Content-Security-Policy"]
    assert headers["X-Content-Type-Options"] == "nosniff"


def test_unexpected_error_hides_details(client):
    def broken():
        raise RuntimeError("secret detail")
        yield
    app.dependency_overrides[get_db] = broken
    try:
        r = client.get("/categories")
    finally:
        app.dependency_overrides.clear()
    assert r.status_code == 500 and "secret" not in r.text and "Reference" in r.json()["detail"]


def test_health_and_config(client):
    assert client.get("/health").json() == {"status": "healthy"}
    config = client.get("/config").json()
    assert (config["delivery_fee"], config["free_delivery_over"]) == (25, 199)


@pytest.mark.parametrize("old,body", [
    ("/signup", {"customer_name": "A", "email": "a@b.in", "password": "secret12"}),
    ("/login", {"email": "a@b.in", "password": "x"}),
])
def test_first_version_addresses_still_answer(client, old, body):
    assert client.post(old, json=body).status_code in (201, 401)


def test_models_match_the_migrations(database):
    command.check(ALEMBIC)


def test_old_database_can_be_upgraded_without_losing_rows():
    """Builds the first version's tables with awkward rows, then runs the real migration on them."""
    try:
        with engine.begin() as c:
            c.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
        command.upgrade(ALEMBIC, "0001")
        with engine.begin() as c:
            c.execute(text("""
                INSERT INTO products (product_id, product_name, category, price, stock) VALUES
                    (7, 'Milk', 'Dairy', 30, 5), (100017, 'Soap', 'Personal Care', 38.5, NULL), (9, 'Odd', NULL, 1, 1);
                INSERT INTO customers (customer_name, email, password_hash) VALUES
                    ('Old', 'same@x.in', NULL), ('Old', 'same@x.in', NULL), ('Login', 'me@x.in', 'hash');
                INSERT INTO orders (customer_id, status) VALUES (1, NULL), (1, 'delivered');
                INSERT INTO order_items (order_id, product_id, quantity) VALUES (1, 7, 2);
            """))
        command.upgrade(ALEMBIC, "head")
        with engine.connect() as c:
            rows = lambda sql: [tuple(r) for r in c.execute(text(sql))]
            assert rows("""SELECT product_id, product_name, slug, price::float, stock, created_at
                           FROM products LEFT JOIN categories USING (category_id) ORDER BY 1""") == [
                (7, "Milk", "dairy", 30.0, 5, None), (9, "Odd", None, 1.0, 1, None),
                (100017, "Soap", "personal-care", 38.5, 0, None)]
            assert rows("SELECT count(*) FROM customers") == [(3,)]
            assert rows("SELECT status, total FROM orders ORDER BY order_id") == [("placed", None), ("delivered", None)]
            assert rows("SELECT quantity, unit_price FROM order_items") == [(2, None)]
    finally:
        with engine.begin() as c:
            c.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
        command.upgrade(ALEMBIC, "head")


# ---------- Catalogue ----------
def test_seed_fills_an_empty_shop_and_can_run_twice(client, db):
    entries = json.loads(CATALOG.read_text(encoding="utf-8"))
    assert seed(db) == (len(entries), 0)
    db.query(models.Product).filter_by(product_id=1).update({"price": 61, "stock": 3})
    db.commit()
    seed(db)
    db.expire_all()
    milk = db.get(models.Product, 1)
    assert (float(milk.price), milk.stock) == (61, 3)  # the shop's own price and stock stay
    assert db.query(models.Product).count() == len(entries)
    # A new product must not collide with the fixed ids
    db.add(models.Product(product_name="New", price=1))
    db.commit()


def test_seed_skips_an_id_that_belongs_to_another_product(db):
    db.add(models.Product(product_id=1, product_name="Something else", price=5, stock=1))
    db.commit()
    seed(db)
    db.expire_all()
    assert db.get(models.Product, 1).image_path is None


def test_every_product_has_its_own_picture():
    entries = json.loads(CATALOG.read_text(encoding="utf-8"))
    assert len(entries) == 59
    used = []
    for e in entries:
        file = FRONTEND / "static" / "images" / "products" / e["image"]
        assert file.is_file(), e["product_name"]
        used.append(file.read_bytes())
        assert e["image_status"] in ("verified", "representative")
        assert e["source"]["page"].startswith("https://") and e["source"]["license"]
    assert len(set(used)) == 59
