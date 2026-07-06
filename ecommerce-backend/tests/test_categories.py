from tests.conftest import auth_headers, make_admin_and_login, register_and_login, unique_email


def test_admin_can_create_category(client, db_session):
    token = make_admin_and_login(client, db_session, unique_email("admin"))
    resp = client.post(
        "/categories",
        json={"name": "Electronics", "description": "Gadgets and devices"},
        headers=auth_headers(token),
    )
    assert resp.status_code == 201
    assert resp.json()["name"] == "Electronics"


def test_normal_user_cannot_create_category(client):
    token = register_and_login(client, unique_email())
    resp = client.post(
        "/categories",
        json={"name": "Electronics"},
        headers=auth_headers(token),
    )
    assert resp.status_code == 403


def test_unauthenticated_cannot_create_category(client):
    resp = client.post("/categories", json={"name": "Electronics"})
    assert resp.status_code in (401, 403)


def test_list_categories_is_public(client, db_session):
    token = make_admin_and_login(client, db_session, unique_email("admin"))
    client.post("/categories", json={"name": "Books"}, headers=auth_headers(token))

    resp = client.get("/categories")
    assert resp.status_code == 200
    names = [c["name"] for c in resp.json()]
    assert "Books" in names


def test_get_single_category(client, db_session):
    token = make_admin_and_login(client, db_session, unique_email("admin"))
    created = client.post(
        "/categories", json={"name": "Toys"}, headers=auth_headers(token)
    ).json()

    resp = client.get(f"/categories/{created['id']}")
    assert resp.status_code == 200
    assert resp.json()["name"] == "Toys"


def test_get_nonexistent_category_returns_404(client):
    resp = client.get("/categories/00000000-0000-0000-0000-000000000000")
    assert resp.status_code == 404


def test_duplicate_category_name_rejected(client, db_session):
    token = make_admin_and_login(client, db_session, unique_email("admin"))
    client.post("/categories", json={"name": "Shoes"}, headers=auth_headers(token))
    resp = client.post("/categories", json={"name": "Shoes"}, headers=auth_headers(token))
    assert resp.status_code == 409


def test_admin_can_update_category(client, db_session):
    token = make_admin_and_login(client, db_session, unique_email("admin"))
    created = client.post(
        "/categories", json={"name": "Garden"}, headers=auth_headers(token)
    ).json()

    resp = client.put(
        f"/categories/{created['id']}",
        json={"description": "Outdoor & garden supplies"},
        headers=auth_headers(token),
    )
    assert resp.status_code == 200
    assert resp.json()["description"] == "Outdoor & garden supplies"
    assert resp.json()["name"] == "Garden"  # untouched field stays the same


def test_admin_can_delete_category(client, db_session):
    token = make_admin_and_login(client, db_session, unique_email("admin"))
    created = client.post(
        "/categories", json={"name": "Temp Category"}, headers=auth_headers(token)
    ).json()

    resp = client.delete(f"/categories/{created['id']}", headers=auth_headers(token))
    assert resp.status_code == 204

    resp = client.get(f"/categories/{created['id']}")
    assert resp.status_code == 404
