from concurrent.futures import ThreadPoolExecutor

import pytest

from backend.app import models


def stock_of(client, product_id):
    return next(p["stock"] for p in client.get("/products?limit=50").json() if p["product_id"] == product_id)


# ---------- Accounts ----------
def test_signup_saves_city_and_hides_password(client, make_user):
    me = client.get("/me", headers=make_user()).json()
    assert me["city"] == "Satara"
    assert "password_hash" not in me


def test_duplicate_email_is_refused(client, make_user):
    make_user()
    r = client.post("/signup", json={"customer_name": "B", "email": "user@example.com", "password": "secret12"})
    assert r.status_code == 400


@pytest.mark.parametrize("change", [
    {"email": "notanemail"}, {"customer_name": ""}, {"customer_name": "x" * 101},
    {"password": "short"}, {"password": "म" * 30}, {"age": -1},
])
def test_bad_signup_is_refused(client, change):
    body = {"customer_name": "A", "email": "a@example.com", "password": "secret12", **change}
    assert client.post("/signup", json=body).status_code == 422


@pytest.mark.parametrize("password", ["wrong-one", "x" * 100, "म" * 30])
def test_wrong_password_is_401(client, make_user, password):
    make_user()
    assert client.post("/login", json={"email": "user@example.com", "password": password}).status_code == 401


def test_login_is_rate_limited(client):
    codes = [client.post("/login", json={"email": "a@b.in", "password": "nope"}).status_code for _ in range(6)]
    assert codes == [401] * 5 + [429]


# ---------- Permissions ----------
def test_customer_cannot_use_admin_routes(client, make_user):
    user = make_user()
    assert client.get("/customers", headers=user).status_code == 403
    assert client.post("/products", headers=user, json={"product_name": "x", "price": 1}).status_code == 403
    assert client.patch("/orders/1/status", headers=user, json={"status": "packed"}).status_code == 403


def test_login_is_required(client):
    for path in ("/me", "/cart", "/my-orders", "/customers"):
        assert client.get(path).status_code in (401, 403)


def test_cannot_open_another_customers_order(client, make_user, add_product):
    a, b = make_user("a@example.com"), make_user("b@example.com")
    pid = add_product()
    oid = client.post("/orders", headers=a, json={"items": [{"product_id": pid, "quantity": 1}]}).json()["order_id"]
    assert client.get(f"/orders/{oid}", headers=a).status_code == 200
    assert client.get(f"/orders/{oid}", headers=b).status_code == 403


# ---------- Products ----------
@pytest.mark.parametrize("bad", [{"price": -1}, {"stock": -1}, {"product_name": ""}])
def test_bad_product_is_refused(client, add_product, bad):
    body = {"product_name": "x", "price": 1, "stock": 1, **bad}
    assert client.post("/products", headers=add_product.admin, json=body).status_code == 422


def test_all_products_can_be_read_page_by_page(client, db):
    db.add_all([models.Product(product_name=f"P{i}", price=1, stock=1) for i in range(60)])
    db.commit()
    pages = [client.get(f"/products?page={p}&limit=50").json() for p in (1, 2)]
    assert [len(p) for p in pages] == [50, 10]
    assert len({x["product_id"] for p in pages for x in p}) == 60


def test_search_treats_percent_as_text(client, add_product):
    add_product("Milk")
    assert len(client.get("/products/search?q=mi").json()) == 1
    assert client.get("/products/search?q=%25").json() == []


# ---------- Cart ----------
def test_cart_total_and_stock_limit(client, make_user, add_product):
    user, pid = make_user(), add_product(price=30, stock=5)
    cart = client.post("/cart/items", headers=user, json={"product_id": pid, "quantity": 2}).json()
    assert cart["total_amount"] == 60
    r = client.post("/cart/items", headers=user, json={"product_id": pid, "quantity": 4})
    assert r.status_code == 400
    item = cart["items"][0]["cart_item_id"]
    assert client.patch(f"/cart/items/{item}", headers=user, json={"quantity": 5}).json()["total_items"] == 5
    assert client.delete(f"/cart/items/{item}", headers=user).json()["items"] == []


# ---------- Orders ----------
def test_order_reduces_stock_clears_cart_and_shows_total(client, make_user, add_product):
    user, pid = make_user(), add_product(price=30, stock=5)
    client.post("/cart/items", headers=user, json={"product_id": pid, "quantity": 2})
    r = client.post("/orders", headers=user, json={"items": [{"product_id": pid, "quantity": 2}]})
    assert r.status_code == 201
    assert stock_of(client, pid) == 3
    assert client.get("/cart", headers=user).json()["items"] == []
    assert client.get("/my-orders", headers=user).json()[0]["total_amount"] == 60


def test_failed_order_changes_nothing(client, make_user, add_product):
    user, ok, low = make_user(), add_product("Ok", stock=5), add_product("Low", stock=1)
    items = [{"product_id": ok, "quantity": 2}, {"product_id": low, "quantity": 2}]
    assert client.post("/orders", headers=user, json={"items": items}).status_code == 400
    assert stock_of(client, ok) == 5
    assert client.get("/my-orders", headers=user).json() == []


def test_same_product_twice_cannot_exceed_stock(client, make_user, add_product):
    user, pid = make_user(), add_product(stock=3)
    items = [{"product_id": pid, "quantity": 2}, {"product_id": pid, "quantity": 2}]
    assert client.post("/orders", headers=user, json={"items": items}).status_code == 400
    assert stock_of(client, pid) == 3


def test_two_buyers_cannot_oversell(client, make_user, add_product):
    pid = add_product(stock=3)
    users = [make_user(f"u{i}@example.com") for i in range(8)]
    buy = lambda u: client.post("/orders", headers=u, json={"items": [{"product_id": pid, "quantity": 1}]}).status_code
    with ThreadPoolExecutor(8) as pool:
        codes = sorted(pool.map(buy, users))
    assert codes == [201] * 3 + [400] * 5
    assert stock_of(client, pid) == 0


def test_orders_listing_products_in_opposite_order_do_not_deadlock(client, make_user, add_product):
    a, b = add_product("A", stock=100), add_product("B", stock=100)
    users = [make_user(f"u{i}@example.com") for i in range(8)]

    def buy(i):
        ids = [a, b] if i % 2 else [b, a]
        body = {"items": [{"product_id": p, "quantity": 1} for p in ids]}
        return client.post("/orders", headers=users[i % 8], json=body).status_code

    with ThreadPoolExecutor(8) as pool:
        codes = list(pool.map(buy, range(40)))
    assert codes == [201] * 40
    assert stock_of(client, a) == stock_of(client, b) == 60


def test_status_flow_and_cancel_returns_stock(client, make_user, add_product):
    user, pid, admin = make_user(), add_product(stock=5), add_product.admin
    oid = client.post("/orders", headers=user, json={"items": [{"product_id": pid, "quantity": 2}]}).json()["order_id"]
    move = lambda s: client.patch(f"/orders/{oid}/status", headers=admin, json={"status": s}).status_code
    assert move("delivered") == 400
    assert move("packed") == 200
    assert move("cancelled") == 200
    assert stock_of(client, pid) == 5
    assert move("cancelled") == 400


# ---------- Web page ----------
def test_web_page_opens(client):
    r = client.get("/app")
    assert r.status_code == 200
    assert "QuickKart" in r.text
