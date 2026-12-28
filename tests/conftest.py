"""Tests need their own PostgreSQL database, because they delete everything in it.

Set TEST_DATABASE_URL to a database on this computer whose name contains "test".
"""
import os
from pathlib import Path

import pytest
from sqlalchemy.engine import make_url

url = os.getenv("TEST_DATABASE_URL")
if not url:
    pytest.exit("Set TEST_DATABASE_URL first (see README.md).", returncode=2)
parsed = make_url(url)
if parsed.host not in ("localhost", "127.0.0.1") or "test" not in (parsed.database or ""):
    pytest.exit("Refusing: TEST_DATABASE_URL must be a local database with 'test' in its name.", returncode=2)

os.environ["DATABASE_URL"] = url
os.environ["SECRET_KEY"] = "only-for-tests-only-for-tests-only-for-tests"
for name in ("DELIVERY_FEE", "FREE_DELIVERY_OVER", "DELIVERY_MINUTES"):
    os.environ.pop(name, None)

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from backend.app import cache, models, ratelimit  # noqa: E402
from backend.app.database import Base, SessionLocal, engine  # noqa: E402
from backend.app.main import app  # noqa: E402

ALEMBIC = Config(Path(__file__).resolve().parents[1] / "alembic.ini")


@pytest.fixture(scope="session", autouse=True)
def database():
    """Builds the tables with the real migrations, starting from nothing."""
    with engine.begin() as c:
        c.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    command.upgrade(ALEMBIC, "head")


@pytest.fixture(autouse=True)
def clean_database(database):
    with engine.begin() as c:
        c.execute(text(f"TRUNCATE {', '.join(Base.metadata.tables)} RESTART IDENTITY CASCADE"))
    cache.clear()
    ratelimit._hits.clear()


@pytest.fixture
def client():
    return TestClient(app, raise_server_exceptions=False)


@pytest.fixture
def db():
    session = SessionLocal()
    yield session
    session.close()


@pytest.fixture
def make_user(client, db):
    def _make(email="user@example.com", role="customer"):
        body = {"customer_name": "Test", "email": email, "password": "secret12", "city": "Satara"}
        assert client.post("/auth/register", json=body).status_code == 201
        if role != "customer":
            db.query(models.Customer).filter_by(email=email).update({"role": role})
            db.commit()
        token = client.post("/auth/login", json={"email": email, "password": "secret12"}).json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    return _make


@pytest.fixture
def add_product(client, make_user):
    admin = make_user("admin@example.com", "admin")

    def _add(name="Milk", price=30, stock=5, category=None):
        r = client.post("/products", headers=admin, json={
            "product_name": name, "price": price, "stock": stock, "category": category})
        assert r.status_code == 201
        return r.json()["product_id"]

    _add.admin = admin
    return _add


ADDRESS = {"full_name": "Asha", "phone": "9876543210", "line1": "12 Main Road", "city": "Satara", "pincode": "415001"}


@pytest.fixture
def add_address(client):
    return lambda user, **change: client.post("/addresses", headers=user, json={**ADDRESS, **change}).json()["address_id"]


@pytest.fixture
def fill_cart(client):
    def _fill(user, items):
        for product_id, quantity in items.items():
            r = client.post("/cart/items", headers=user, json={"product_id": product_id, "quantity": quantity})
            assert r.status_code == 201, r.text

    return _fill


@pytest.fixture
def checkout(client):
    """Orders whatever is in the cart."""
    def _checkout(user, address_id, key=None, **change):
        headers = {**user, **({"Idempotency-Key": key} if key else {})}
        return client.post("/orders", headers=headers,
                           json={"address_id": address_id, "payment_method": "cod", **change})

    return _checkout


@pytest.fixture
def buy(add_address, fill_cart, checkout):
    def _buy(user, items, **change):
        fill_cart(user, items)
        return checkout(user, add_address(user), **change)

    return _buy
