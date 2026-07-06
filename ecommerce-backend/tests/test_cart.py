from tests.conftest import auth_headers, make_admin_and_login, register_and_login, unique_email


def _create_product(client, admin_token, stock=10, price=25.0, name="Test Product"):
    category = client.post(
        "/categories", json={"name": f"Cat-{name}"}, headers=auth_headers(admin_token)
    ).json()
    return client.post(
        "/products",
        json={"name": name, "price": price, "stock_quantity": stock, "category_id": category["id"]},
        headers=auth_headers(admin_token),
    ).json()


def test_add_to_cart(client, db_session):
    admin_token = make_admin_and_login(client, db_session, unique_email("admin"))
    product = _create_product(client, admin_token, stock=10)

    user_token = register_and_login(client, unique_email())
    resp = client.post(
        "/cart/add",
        json={"product_id": product["id"], "quantity": 2},
        headers=auth_headers(user_token),
    )
    assert resp.status_code == 201
    body = resp.json()
    assert len(body["items"]) == 1
    assert body["items"][0]["quantity"] == 2
    assert body["total_amount"] == 50.0


def test_add_same_product_twice_increments_quantity(client, db_session):
    admin_token = make_admin_and_login(client, db_session, unique_email("admin"))
    product = _create_product(client, admin_token, stock=10)

    user_token = register_and_login(client, unique_email())
    client.post(
        "/cart/add", json={"product_id": product["id"], "quantity": 2}, headers=auth_headers(user_token)
    )
    resp = client.post(
        "/cart/add", json={"product_id": product["id"], "quantity": 3}, headers=auth_headers(user_token)
    )
    assert resp.status_code == 201
    body = resp.json()
    assert len(body["items"]) == 1
    assert body["items"][0]["quantity"] == 5


def test_add_to_cart_exceeding_stock_rejected(client, db_session):
    admin_token = make_admin_and_login(client, db_session, unique_email("admin"))
    product = _create_product(client, admin_token, stock=3)

    user_token = register_and_login(client, unique_email())
    resp = client.post(
        "/cart/add",
        json={"product_id": product["id"], "quantity": 5},
        headers=auth_headers(user_token),
    )
    assert resp.status_code == 400


def test_add_nonexistent_product_returns_404(client):
    user_token = register_and_login(client, unique_email())
    resp = client.post(
        "/cart/add",
        json={"product_id": "00000000-0000-0000-0000-000000000000", "quantity": 1},
        headers=auth_headers(user_token),
    )
    assert resp.status_code == 404


def test_view_empty_cart(client):
    user_token = register_and_login(client, unique_email())
    resp = client.get("/cart", headers=auth_headers(user_token))
    assert resp.status_code == 200
    assert resp.json()["items"] == []
    assert resp.json()["total_amount"] == 0.0


def test_remove_cart_item(client, db_session):
    admin_token = make_admin_and_login(client, db_session, unique_email("admin"))
    product = _create_product(client, admin_token, stock=10)

    user_token = register_and_login(client, unique_email())
    cart = client.post(
        "/cart/add", json={"product_id": product["id"], "quantity": 2}, headers=auth_headers(user_token)
    ).json()
    item_id = cart["items"][0]["id"]

    resp = client.delete(f"/cart/item/{item_id}", headers=auth_headers(user_token))
    assert resp.status_code == 204

    resp = client.get("/cart", headers=auth_headers(user_token))
    assert resp.json()["items"] == []


def test_user_cannot_remove_another_users_cart_item(client, db_session):
    admin_token = make_admin_and_login(client, db_session, unique_email("admin"))
    product = _create_product(client, admin_token, stock=10)

    user_a_token = register_and_login(client, unique_email("usera"))
    cart = client.post(
        "/cart/add", json={"product_id": product["id"], "quantity": 1}, headers=auth_headers(user_a_token)
    ).json()
    item_id = cart["items"][0]["id"]

    user_b_token = register_and_login(client, unique_email("userb"))
    resp = client.delete(f"/cart/item/{item_id}", headers=auth_headers(user_b_token))
    assert resp.status_code == 404
