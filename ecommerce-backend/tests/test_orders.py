from tests.conftest import auth_headers, make_admin_and_login, register_and_login, unique_email


def _create_product(client, admin_token, stock=10, price=25.0, name="Order Test Product"):
    category = client.post(
        "/categories", json={"name": f"Cat-{name}"}, headers=auth_headers(admin_token)
    ).json()
    return client.post(
        "/products",
        json={"name": name, "price": price, "stock_quantity": stock, "category_id": category["id"]},
        headers=auth_headers(admin_token),
    ).json()


def test_checkout_empty_cart_rejected(client):
    user_token = register_and_login(client, unique_email())
    resp = client.post("/orders/create", headers=auth_headers(user_token))
    assert resp.status_code == 400


def test_checkout_creates_order_and_empties_cart(client, db_session):
    admin_token = make_admin_and_login(client, db_session, unique_email("admin"))
    product = _create_product(client, admin_token, stock=10, price=25.0)

    user_token = register_and_login(client, unique_email())
    client.post(
        "/cart/add", json={"product_id": product["id"], "quantity": 3}, headers=auth_headers(user_token)
    )

    resp = client.post("/orders/create", headers=auth_headers(user_token))
    assert resp.status_code == 201
    order = resp.json()
    assert order["status"] == "pending"
    assert order["total_amount"] == 75.0
    assert len(order["items"]) == 1
    assert order["items"][0]["quantity"] == 3

    # Cart should now be empty
    cart_resp = client.get("/cart", headers=auth_headers(user_token))
    assert cart_resp.json()["items"] == []


def test_checkout_deducts_stock(client, db_session):
    admin_token = make_admin_and_login(client, db_session, unique_email("admin"))
    product = _create_product(client, admin_token, stock=10, price=10.0)

    user_token = register_and_login(client, unique_email())
    client.post(
        "/cart/add", json={"product_id": product["id"], "quantity": 4}, headers=auth_headers(user_token)
    )
    client.post("/orders/create", headers=auth_headers(user_token))

    updated_product = client.get(f"/products/{product['id']}").json()
    assert updated_product["stock_quantity"] == 6


def test_checkout_rejects_when_stock_changed_after_add_to_cart(client, db_session):
    admin_token = make_admin_and_login(client, db_session, unique_email("admin"))
    product = _create_product(client, admin_token, stock=5, price=10.0)

    user_token = register_and_login(client, unique_email())
    client.post(
        "/cart/add", json={"product_id": product["id"], "quantity": 5}, headers=auth_headers(user_token)
    )

    # Admin reduces stock after the item was already added to the cart.
    client.put(
        f"/products/{product['id']}", json={"stock_quantity": 2}, headers=auth_headers(admin_token)
    )

    resp = client.post("/orders/create", headers=auth_headers(user_token))
    assert resp.status_code == 400

    # And the cart should NOT have been cleared, since checkout failed.
    cart_resp = client.get("/cart", headers=auth_headers(user_token))
    assert len(cart_resp.json()["items"]) == 1


def test_list_my_orders(client, db_session):
    admin_token = make_admin_and_login(client, db_session, unique_email("admin"))
    product = _create_product(client, admin_token, stock=10, price=10.0)

    user_token = register_and_login(client, unique_email())
    client.post(
        "/cart/add", json={"product_id": product["id"], "quantity": 1}, headers=auth_headers(user_token)
    )
    client.post("/orders/create", headers=auth_headers(user_token))

    resp = client.get("/orders", headers=auth_headers(user_token))
    assert resp.status_code == 200
    assert len(resp.json()) == 1


def test_user_cannot_view_another_users_order(client, db_session):
    admin_token = make_admin_and_login(client, db_session, unique_email("admin"))
    product = _create_product(client, admin_token, stock=10, price=10.0)

    user_a_token = register_and_login(client, unique_email("usera"))
    client.post(
        "/cart/add", json={"product_id": product["id"], "quantity": 1}, headers=auth_headers(user_a_token)
    )
    order = client.post("/orders/create", headers=auth_headers(user_a_token)).json()

    user_b_token = register_and_login(client, unique_email("userb"))
    resp = client.get(f"/orders/{order['id']}", headers=auth_headers(user_b_token))
    assert resp.status_code == 404
