from concurrent.futures import ThreadPoolExecutor

import pytest

from backend.app import models


def stock_of(client, product_id):
    return client.get(f"/products/{product_id}").json()["stock"]


# ---------- Accounts ----------
def test_signup_saves_city_and_hides_password(client, make_user):
    me = client.get("/me", headers=make_user()).json()
    assert me["city"] == "Satara"
    assert "password_hash" not in me


def test_password_is_stored_as_a_hash(make_user, db):
    make_user()
    assert db.query(models.Customer).one().password_hash.startswith("$2b$")


@pytest.mark.parametrize("email", ["user@example.com", "USER@Example.com"])
def test_duplicate_email_is_refused(client, make_user, email):
    make_user()
    r = client.post("/auth/register", json={"customer_name": "B", "email": email, "password": "secret12"})
    assert r.status_code == 400


def test_same_email_at_the_same_moment_makes_one_account(client, db):
    body = {"customer_name": "A", "email": "a@example.com", "password": "secret12"}
    with ThreadPoolExecutor(6) as pool:
        codes = sorted(pool.map(lambda _: client.post("/auth/register", json=body).status_code, range(6)))
    assert codes == [201] + [400] * 5


@pytest.mark.parametrize("change", [
    {"email": "notanemail"}, {"customer_name": ""}, {"customer_name": "   "}, {"customer_name": "x" * 101},
    {"customer_name": "a\x00b"}, {"password": "short"}, {"password": "म" * 30}, {"age": -1},
])
def test_bad_signup_is_refused(client, change):
    body = {"customer_name": "A", "email": "a@example.com", "password": "secret12", **change}
    assert client.post("/auth/register", json=body).status_code == 422


@pytest.mark.parametrize("password", ["wrong-one", "x" * 100, "म" * 30, "a\x00b"])
def test_wrong_password_is_401(client, make_user, password):
    make_user()
    assert client.post("/auth/login", json={"email": "user@example.com", "password": password}).status_code == 401


def test_login_ignores_email_capitals(client, make_user):
    make_user()
    assert client.post("/auth/login", json={"email": "User@Example.com", "password": "secret12"}).status_code == 200


def test_login_is_rate_limited(client):
    codes = [client.post("/auth/login", json={"email": "a@b.in", "password": "nope"}).status_code for _ in range(6)]
    assert codes == [401] * 5 + [429]


def test_account_without_password_cannot_log_in(client, db):
    db.add(models.Customer(customer_name="Old", email="old@example.com"))
    db.commit()
    assert client.post("/auth/login", json={"email": "old@example.com", "password": "x"}).status_code == 401


def test_logout_ends_the_session(client, make_user):
    user = make_user()
    assert client.post("/auth/logout", headers=user).status_code == 204
    assert client.get("/me", headers=user).status_code == 401


def test_changed_token_is_refused(client, make_user):
    token = make_user()["Authorization"]
    assert client.get("/me", headers={"Authorization": token[:-4] + "AAAA"}).status_code == 401


# ---------- Permissions ----------
def test_customer_cannot_use_admin_routes(client, make_user):
    user = make_user()
    assert client.get("/customers", headers=user).status_code == 403
    assert client.post("/products", headers=user, json={"product_name": "x", "price": 1}).status_code == 403
    assert client.patch("/orders/1/status", headers=user, json={"status": "packed"}).status_code == 403


@pytest.mark.parametrize("path", ["/me", "/cart", "/orders", "/orders/1", "/addresses", "/customers", "/products/recommended"])
def test_login_is_required(client, path):
    assert client.get(path).status_code in (401, 403)


def test_cannot_use_another_customers_data(client, make_user, add_product, buy, add_address, fill_cart, checkout):
    a, b = make_user("a@example.com"), make_user("b@example.com")
    pid = add_product()
    oid = buy(a, {pid: 1}).json()["order_id"]
    assert client.get(f"/orders/{oid}", headers=a).status_code == 200
    assert client.get(f"/orders/{oid}", headers=b).status_code == 403
    assert client.post(f"/orders/{oid}/cancel", headers=b).status_code == 403

    address = add_address(a)
    fill_cart(b, {pid: 1})
    assert checkout(b, address).status_code == 404
    assert client.delete(f"/addresses/{address}", headers=b).status_code == 404

    fill_cart(a, {pid: 1})
    item = client.get("/cart", headers=a).json()["items"][0]["cart_item_id"]
    assert client.patch(f"/cart/items/{item}", headers=b, json={"quantity": 2}).status_code == 404
    assert client.delete(f"/cart/items/{item}", headers=b).status_code == 404


# ---------- Products ----------
@pytest.mark.parametrize("bad", [{"price": -1}, {"stock": -1}, {"product_name": ""}, {"price": 1e12}])
def test_bad_product_is_refused(client, add_product, bad):
    body = {"product_name": "x", "price": 1, "stock": 1, **bad}
    assert client.post("/products", headers=add_product.admin, json=body).status_code == 422


def test_all_products_can_be_read_page_by_page(client, db):
    db.add_all([models.Product(product_name=f"P{i}", price=1, stock=1) for i in range(60)])
    db.commit()
    pages = [client.get(f"/products?page={p}&limit=50") for p in (1, 2)]
    assert [len(p.json()) for p in pages] == [50, 10]
    assert pages[0].headers["X-Total-Count"] == "60"
    assert len({x["product_id"] for p in pages for x in p.json()}) == 60


def test_filter_and_sort(client, add_product, make_user, buy):
    milk = add_product("Milk", 60, category="Dairy")
    curd = add_product("Curd", 35, 0, category="dairy")
    add_product("Apple", 120, category="Fruits")
    names = lambda query: [p["product_name"] for p in client.get(f"/products?{query}").json()]
    assert names("category=dairy") == ["Milk", "Curd"]
    assert names("category=dairy&category=fruits&sort=price_desc") == ["Apple", "Milk", "Curd"]
    assert names("sort=price_asc") == ["Curd", "Milk", "Apple"]
    assert names("sort=name") == ["Apple", "Curd", "Milk"]
    assert names("in_stock=true") == ["Milk", "Apple"]
    assert names("category=nothing") == []
    assert client.get("/products?sort=random").status_code == 422
    assert [(c["slug"], c["product_count"]) for c in client.get("/categories").json()] == [("dairy", 2), ("fruits", 1)]
    detail = client.get(f"/products/{milk}").json()
    assert [p["product_id"] for p in detail["related"]] == [curd]


def test_popular_ignores_cancelled_orders(client, make_user, add_product, buy):
    a, b = add_product("A", stock=50), add_product("B", stock=50)
    user = make_user()
    cancelled = buy(user, {a: 9}).json()["order_id"]
    client.post(f"/orders/{cancelled}/cancel", headers=user)
    buy(user, {b: 1})
    assert client.get("/products?sort=popular").json()[0]["product_id"] == b


def test_recommended_comes_from_bought_categories(client, make_user, add_product, buy):
    milk = add_product("Milk", category="Dairy")
    curd = add_product("Curd", category="Dairy")
    add_product("Apple", category="Fruits")
    user = make_user()
    assert client.get("/products/recommended", headers=user).json() == []
    buy(user, {milk: 1})
    assert [p["product_id"] for p in client.get("/products/recommended", headers=user).json()] == [curd]


@pytest.mark.parametrize("path,code", [
    ("/products/999", 404), ("/products/0", 422), ("/products/99999999999", 422), ("/products/abc", 422),
    ("/products?page=0", 422), ("/products?limit=101", 422), ("/products?category=a%00b", 200),
])
def test_odd_product_requests_get_a_clean_answer(client, path, code):
    assert client.get(path).status_code == code


def test_search(client, add_product):
    add_product("Brown Bread", category="Bakery")
    add_product("Bread", category="Bakery")
    add_product("Milk", category="Dairy")
    names = lambda q: [p["product_name"] for p in client.get("/search", params={"q": q}).json()]
    assert names("BREAD") == ["Bread", "Brown Bread"]
    assert names("dairy") == ["Milk"]
    assert names("bakery brown") == ["Brown Bread"]
    assert names("zzz") == names("%") == names("_") == names("' OR 1=1 --") == []
    assert client.get("/search?q=%20").status_code == 400


# ---------- Cart ----------
def test_cart_amounts_and_stock_limit(client, make_user, add_product):
    user, pid = make_user(), add_product(price=30, stock=8)
    cart = client.post("/cart/items", headers=user, json={"product_id": pid, "quantity": 2}).json()
    assert (cart["subtotal"], cart["delivery_fee"], cart["total"]) == (60, 25, 85)
    assert client.post("/cart/items", headers=user, json={"product_id": pid, "quantity": 7}).status_code == 400
    item = cart["items"][0]["cart_item_id"]
    cart = client.patch(f"/cart/items/{item}", headers=user, json={"quantity": 7}).json()
    assert (cart["total_items"], cart["subtotal"], cart["delivery_fee"], cart["total"]) == (7, 210, 0, 210)
    empty = client.delete(f"/cart/items/{item}", headers=user).json()
    assert (empty["items"], empty["total"]) == ([], 0)


def test_paise_add_up_exactly(client, make_user, add_product):
    cart = client.post("/cart/items", headers=make_user(),
                       json={"product_id": add_product(price=0.1, stock=9), "quantity": 3}).json()
    assert cart["subtotal"] == 0.3


def test_adding_at_the_same_moment_counts_every_click(client, make_user, add_product):
    user, pid = make_user(), add_product(stock=50)
    add = lambda _: client.post("/cart/items", headers=user, json={"product_id": pid}).status_code
    with ThreadPoolExecutor(8) as pool:
        assert set(pool.map(add, range(16))) == {201}
    assert client.get("/cart", headers=user).json()["total_items"] == 16


# ---------- Addresses ----------
@pytest.mark.parametrize("change", [{"phone": "12345"}, {"pincode": "0123"}, {"line1": " "}, {"city": ""}])
def test_bad_address_is_refused(client, make_user, change):
    body = {"full_name": "A", "phone": "9876543210", "line1": "12 Road", "city": "Satara", "pincode": "415001", **change}
    assert client.post("/addresses", headers=make_user(), json=body).status_code == 422


def test_phone_with_country_code_is_accepted(client, make_user, add_address):
    user = make_user()
    add_address(user, phone="+91 98765 43210")
    assert client.get("/addresses", headers=user).json()[0]["phone"] == "9876543210"


# ---------- Orders ----------
def test_order_saves_prices_address_and_payment(client, make_user, add_product, buy, db):
    user, pid = make_user(), add_product(price=30, stock=5)
    r = buy(user, {pid: 2})
    assert r.status_code == 201
    assert stock_of(client, pid) == 3
    assert client.get("/cart", headers=user).json()["items"] == []

    # Later changes must not touch the order
    db.query(models.Product).update({"price": 99, "product_name": "New name"})
    db.commit()
    client.delete(f"/addresses/{client.get('/addresses', headers=user).json()[0]['address_id']}", headers=user)

    order = client.get(f"/orders/{r.json()['order_id']}", headers=user).json()
    assert (order["subtotal"], order["delivery_fee"], order["total"]) == (60, 25, 85)
    assert (order["items"][0]["product_name"], order["items"][0]["unit_price"]) == ("Milk", 30)
    assert order["delivery_address"]["pincode"] == "415001"
    assert (order["payment"]["method"], order["payment"]["status"]) == ("cod", "pending")
    assert order["amounts_are_estimated"] is False
    assert client.get("/orders", headers=user).json() == [order]


def test_test_payment_is_never_called_paid(make_user, add_product, buy):
    payment = buy(make_user(), {add_product(): 1}, payment_method="test_online").json()["payment"]
    assert payment["status"] == "test_paid" and "test mode" in payment["label"]


def test_unknown_payment_method_is_refused(make_user, add_product, buy):
    assert buy(make_user(), {add_product(): 1}, payment_method="card").status_code == 422


def test_order_without_stored_prices_is_marked_as_estimated(client, make_user, add_product, db):
    user, pid = make_user(), add_product(price=30)
    db.add(models.Order(customer_id=client.get("/me", headers=user).json()["customer_id"],
                        items=[models.OrderItem(product_id=pid, quantity=2)]))
    db.commit()
    order = client.get("/orders", headers=user).json()[0]
    assert (order["total"], order["amounts_are_estimated"], order["payment"]) == (60, True, None)


def test_failed_order_changes_nothing(client, make_user, add_product, fill_cart, add_address, checkout, db):
    user, ok, low = make_user(), add_product("Ok", stock=5), add_product("Low", stock=2)
    fill_cart(user, {ok: 2, low: 2})
    db.query(models.Product).filter_by(product_id=low).update({"stock": 1})
    db.commit()
    r = checkout(user, add_address(user))
    assert r.status_code == 409 and "Low" in r.json()["detail"]
    assert stock_of(client, ok) == 5
    assert client.get("/orders", headers=user).json() == []
    assert client.get("/cart", headers=user).json()["total_items"] == 4


def test_empty_cart_cannot_be_ordered(make_user, add_address, checkout):
    user = make_user()
    assert checkout(user, add_address(user)).status_code == 400


def test_own_item_list_is_refused_instead_of_ignored(client, make_user):
    body = {"address_id": 1, "payment_method": "cod", "items": [{"product_id": 1, "quantity": 1}]}
    assert client.post("/orders", headers=make_user(), json=body).status_code == 422


def test_changed_total_is_refused(client, make_user, add_product, buy, checkout):
    user, pid = make_user(), add_product(price=30)
    assert buy(user, {pid: 1}, expected_total=30).status_code == 409
    assert stock_of(client, pid) == 5
    address = client.get("/addresses", headers=user).json()[0]["address_id"]
    assert checkout(user, address, expected_total=55).status_code == 201


def test_same_key_makes_one_order(client, make_user, add_product, fill_cart, add_address, checkout):
    user, pid = make_user(), add_product(stock=5)
    fill_cart(user, {pid: 1})
    address = add_address(user)
    with ThreadPoolExecutor(6) as pool:
        answers = list(pool.map(lambda _: checkout(user, address, key="click-0001"), range(6)))
    assert sorted(r.status_code for r in answers) == [200] * 5 + [201]
    assert len({r.json()["order_id"] for r in answers}) == 1
    assert stock_of(client, pid) == 4


def test_double_click_without_key_makes_one_order(make_user, add_product, fill_cart, add_address, checkout):
    user = make_user()
    fill_cart(user, {add_product(): 1})
    address = add_address(user)
    with ThreadPoolExecutor(4) as pool:
        codes = sorted(pool.map(lambda _: checkout(user, address).status_code, range(4)))
    assert codes == [201, 400, 400, 400]


def test_two_buyers_cannot_oversell(client, make_user, add_product, fill_cart, add_address, checkout):
    pid = add_product(stock=3)
    users = [make_user(f"u{i}@example.com") for i in range(8)]
    for user in users:
        fill_cart(user, {pid: 1})
    ready = [(user, add_address(user)) for user in users]
    with ThreadPoolExecutor(8) as pool:
        codes = sorted(pool.map(lambda a: checkout(*a).status_code, ready))
    assert codes == [201] * 3 + [409] * 5
    assert stock_of(client, pid) == 0


def test_orders_and_cancels_in_opposite_order_do_not_deadlock(client, make_user, add_product, fill_cart, add_address, checkout):
    a, b = add_product("A", stock=100), add_product("B", stock=100)
    users = [make_user(f"u{i}@example.com") for i in range(8)]
    ready = [(user, add_address(user)) for user in users]

    def shop(i):
        user, address = ready[i]
        codes = []
        for _ in range(3):
            fill_cart(user, dict.fromkeys([a, b] if i % 2 else [b, a], 1))
            r = checkout(user, address)
            codes += [r.status_code, client.post(f"/orders/{r.json()['order_id']}/cancel", headers=user).status_code]
        return codes

    with ThreadPoolExecutor(8) as pool:
        assert list(pool.map(shop, range(8))) == [[201, 200] * 3] * 8
    assert stock_of(client, a) == stock_of(client, b) == 100


def test_status_flow_cancel_and_payment(client, make_user, add_product, buy):
    user, pid, admin = make_user(), add_product(stock=5), add_product.admin
    move = lambda oid, s: client.patch(f"/orders/{oid}/status", headers=admin, json={"status": s})
    first = buy(user, {pid: 2}).json()["order_id"]
    assert move(first, "delivered").status_code == move(first, "flying").status_code == 400
    assert move(first, "packed").status_code == 200
    assert client.post(f"/orders/{first}/cancel", headers=user).status_code == 400
    assert move(first, "cancelled").json()["payment"]["status"] == "cancelled"
    assert stock_of(client, pid) == 5
    assert move(first, "cancelled").status_code == 400

    second = buy(user, {pid: 1}).json()["order_id"]
    for status in ("packed", "out_for_delivery", "delivered"):
        order = move(second, status).json()
    assert (order["status"], order["payment"]["status"]) == ("delivered", "collected")

    third = buy(user, {pid: 1}, payment_method="test_online").json()["order_id"]
    cancelled = client.post(f"/orders/{third}/cancel", headers=user).json()
    assert (cancelled["status"], cancelled["payment"]["status"]) == ("cancelled", "test_refunded")
    assert stock_of(client, pid) == 4


def test_order_history_has_pages(client, make_user, add_product, buy):
    user, pid = make_user(), add_product(stock=9)
    for _ in range(3):
        buy(user, {pid: 1})
    r = client.get("/orders?limit=2&page=2", headers=user)
    assert (len(r.json()), r.headers["X-Total-Count"]) == (1, "3")
