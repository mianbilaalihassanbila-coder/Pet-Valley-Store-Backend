from tests.conftest import auth_headers, make_admin_and_login, register_and_login, unique_email


def _create_category(client, token, name="Electronics"):
    return client.post("/categories", json={"name": name}, headers=auth_headers(token)).json()


def test_admin_can_create_product(client, db_session):
    token = make_admin_and_login(client, db_session, unique_email("admin"))
    category = _create_category(client, token)

    resp = client.post(
        "/products",
        json={
            "name": "Wireless Mouse",
            "description": "A mouse",
            "price": 19.99,
            "stock_quantity": 50,
            "category_id": category["id"],
        },
        headers=auth_headers(token),
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["name"] == "Wireless Mouse"
    assert body["stock_quantity"] == 50


def test_normal_user_cannot_create_product(client, db_session):
    admin_token = make_admin_and_login(client, db_session, unique_email("admin"))
    category = _create_category(client, admin_token)

    user_token = register_and_login(client, unique_email())
    resp = client.post(
        "/products",
        json={
            "name": "Keyboard",
            "price": 29.99,
            "stock_quantity": 10,
            "category_id": category["id"],
        },
        headers=auth_headers(user_token),
    )
    assert resp.status_code == 403


def test_create_product_with_invalid_category_returns_404(client, db_session):
    token = make_admin_and_login(client, db_session, unique_email("admin"))
    resp = client.post(
        "/products",
        json={
            "name": "Ghost Product",
            "price": 9.99,
            "stock_quantity": 5,
            "category_id": "00000000-0000-0000-0000-000000000000",
        },
        headers=auth_headers(token),
    )
    assert resp.status_code == 404


def test_create_product_negative_price_rejected(client, db_session):
    token = make_admin_and_login(client, db_session, unique_email("admin"))
    category = _create_category(client, token)
    resp = client.post(
        "/products",
        json={
            "name": "Bad Product",
            "price": -5,
            "stock_quantity": 5,
            "category_id": category["id"],
        },
        headers=auth_headers(token),
    )
    assert resp.status_code == 422


def test_list_and_filter_products_is_public(client, db_session):
    token = make_admin_and_login(client, db_session, unique_email("admin"))
    cat_a = _create_category(client, token, "Cat A")
    cat_b = _create_category(client, token, "Cat B")

    client.post(
        "/products",
        json={"name": "Product A", "price": 10, "stock_quantity": 5, "category_id": cat_a["id"]},
        headers=auth_headers(token),
    )
    client.post(
        "/products",
        json={"name": "Product B", "price": 20, "stock_quantity": 5, "category_id": cat_b["id"]},
        headers=auth_headers(token),
    )

    resp = client.get("/products")
    assert resp.status_code == 200
    assert len(resp.json()) == 2

    resp = client.get(f"/products?category_id={cat_a['id']}")
    assert resp.status_code == 200
    filtered = resp.json()
    assert len(filtered) == 1
    assert filtered[0]["name"] == "Product A"


def test_admin_can_update_product_stock(client, db_session):
    token = make_admin_and_login(client, db_session, unique_email("admin"))
    category = _create_category(client, token)
    product = client.post(
        "/products",
        json={"name": "Widget", "price": 5, "stock_quantity": 10, "category_id": category["id"]},
        headers=auth_headers(token),
    ).json()

    resp = client.put(
        f"/products/{product['id']}",
        json={"stock_quantity": 25},
        headers=auth_headers(token),
    )
    assert resp.status_code == 200
    assert resp.json()["stock_quantity"] == 25


def test_admin_can_delete_product(client, db_session):
    token = make_admin_and_login(client, db_session, unique_email("admin"))
    category = _create_category(client, token)
    product = client.post(
        "/products",
        json={"name": "Temp", "price": 5, "stock_quantity": 10, "category_id": category["id"]},
        headers=auth_headers(token),
    ).json()

    resp = client.delete(f"/products/{product['id']}", headers=auth_headers(token))
    assert resp.status_code == 204

    resp = client.get(f"/products/{product['id']}")
    assert resp.status_code == 404


def test_list_products_rejects_oversized_limit(client):
    """Pagination limit must be bounded so a caller can't request an
    unbounded/huge result set in a single query."""
    resp = client.get("/products?limit=10000")
    assert resp.status_code == 422


def test_list_products_rejects_negative_skip(client):
    resp = client.get("/products?skip=-1")
    assert resp.status_code == 422


# --- Product image upload -------------------------------------------------

_PNG_1X1 = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0"
    b"\x00\x00\x03\x01\x01\x00\x18\xdd\x8d\xb0\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _create_bare_product(client, admin_token):
    category = client.post(
        "/categories", json={"name": "Cat-Image"}, headers=auth_headers(admin_token)
    ).json()
    return client.post(
        "/products",
        json={"name": "Image Test Product", "price": 9.99, "stock_quantity": 5, "category_id": category["id"]},
        headers=auth_headers(admin_token),
    ).json()


def test_admin_can_upload_product_image(client, db_session):
    admin_token = make_admin_and_login(client, db_session, unique_email("admin"))
    product = _create_bare_product(client, admin_token)
    assert product["image_url"] is None

    resp = client.post(
        f"/products/{product['id']}/image",
        files={"file": ("photo.png", _PNG_1X1, "image/png")},
        headers=auth_headers(admin_token),
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["image_url"] is not None
    assert body["image_url"].startswith("/uploads/")


def test_normal_user_cannot_upload_product_image(client, db_session):
    admin_token = make_admin_and_login(client, db_session, unique_email("admin"))
    product = _create_bare_product(client, admin_token)

    user_token = register_and_login(client, unique_email())
    resp = client.post(
        f"/products/{product['id']}/image",
        files={"file": ("photo.png", _PNG_1X1, "image/png")},
        headers=auth_headers(user_token),
    )
    assert resp.status_code == 403


def test_upload_rejects_non_image_content(client, db_session):
    """A file that isn't actually a valid image must be rejected even if the
    Content-Type header claims otherwise (magic-byte check, not just header)."""
    admin_token = make_admin_and_login(client, db_session, unique_email("admin"))
    product = _create_bare_product(client, admin_token)

    resp = client.post(
        f"/products/{product['id']}/image",
        files={"file": ("fake.png", b"<script>alert(1)</script>", "image/png")},
        headers=auth_headers(admin_token),
    )
    assert resp.status_code == 400


def test_upload_rejects_disallowed_content_type(client, db_session):
    admin_token = make_admin_and_login(client, db_session, unique_email("admin"))
    product = _create_bare_product(client, admin_token)

    resp = client.post(
        f"/products/{product['id']}/image",
        files={"file": ("doc.pdf", b"%PDF-1.4 fake pdf content", "application/pdf")},
        headers=auth_headers(admin_token),
    )
    assert resp.status_code == 400


def test_remove_product_image(client, db_session):
    admin_token = make_admin_and_login(client, db_session, unique_email("admin"))
    product = _create_bare_product(client, admin_token)
    client.post(
        f"/products/{product['id']}/image",
        files={"file": ("photo.png", _PNG_1X1, "image/png")},
        headers=auth_headers(admin_token),
    )

    resp = client.delete(f"/products/{product['id']}/image", headers=auth_headers(admin_token))
    assert resp.status_code == 200
    assert resp.json()["image_url"] is None
