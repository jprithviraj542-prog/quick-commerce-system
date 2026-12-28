"""Tests need their own PostgreSQL database, because they delete everything in it.

Set TEST_DATABASE_URL to a database on this computer whose name contains "test".
"""
import os

import pytest
from sqlalchemy.engine import make_url

url = os.getenv("TEST_DATABASE_URL")
if not url:
    pytest.exit("Set TEST_DATABASE_URL first (see readme.md).", returncode=2)
parsed = make_url(url)
if parsed.host not in ("localhost", "127.0.0.1") or "test" not in (parsed.database or ""):
    pytest.exit("Refusing: TEST_DATABASE_URL must be a local database with 'test' in its name.", returncode=2)

os.environ["DATABASE_URL"] = url
os.environ["SECRET_KEY"] = "only-for-tests-only-for-tests-only-for-tests"

from fastapi.testclient import TestClient  # noqa: E402

from backend.app import cache, models, ratelimit  # noqa: E402
from backend.app.database import Base, SessionLocal, engine  # noqa: E402
from backend.app.main import app  # noqa: E402


@pytest.fixture(autouse=True)
def clean_database():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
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
        assert client.post("/signup", json=body).status_code == 201
        if role != "customer":
            db.query(models.Customer).filter_by(email=email).update({"role": role})
            db.commit()
        token = client.post("/login", json={"email": email, "password": "secret12"}).json()["access_token"]
        return {"Authorization": f"Bearer {token}"}

    return _make


@pytest.fixture
def add_product(client, make_user):
    admin = make_user("admin@example.com", "admin")

    def _add(name="Milk", price=30, stock=5):
        r = client.post("/products", headers=admin, json={"product_name": name, "price": price, "stock": stock})
        assert r.status_code == 200
        return r.json()["product_id"]

    _add.admin = admin
    return _add
