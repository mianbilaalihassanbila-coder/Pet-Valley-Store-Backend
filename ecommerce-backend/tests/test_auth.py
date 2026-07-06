from tests.conftest import auth_headers, register_and_login, unique_email


def test_register_creates_user(client):
    email = unique_email()
    resp = client.post(
        "/register",
        json={"full_name": "Ali Khan", "email": email, "password": "StrongPass123!"},
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["email"] == email
    assert body["role"] == "user"
    assert "password" not in body
    assert "password_hash" not in body


def test_register_duplicate_email_rejected(client):
    email = unique_email()
    payload = {"full_name": "Ali Khan", "email": email, "password": "StrongPass123!"}
    client.post("/register", json=payload)
    resp = client.post("/register", json=payload)
    assert resp.status_code == 409


def test_register_weak_password_rejected(client):
    """No uppercase / digit -> should be rejected by the Pydantic validator, not a 500."""
    resp = client.post(
        "/register",
        json={"full_name": "Ali Khan", "email": unique_email(), "password": "weakpassword"},
    )
    assert resp.status_code == 422


def test_register_long_password_does_not_crash(client):
    """
    Regression test for the old bcrypt "72 bytes" bug.
    A long (but within the 128-char schema limit) password must hash and
    register successfully — Argon2 has no byte-length restriction.
    """
    long_password = "A1" + "b" * 100  # 102 chars, well over bcrypt's 72-byte limit
    resp = client.post(
        "/register",
        json={"full_name": "Ali Khan", "email": unique_email(), "password": long_password},
    )
    assert resp.status_code == 201


def test_login_success_returns_access_token(client):
    email = unique_email()
    client.post(
        "/register",
        json={"full_name": "Ali Khan", "email": email, "password": "StrongPass123!"},
    )
    resp = client.post("/login", json={"email": email, "password": "StrongPass123!"})
    assert resp.status_code == 200
    body = resp.json()
    assert "access_token" in body
    assert body["token_type"] == "bearer"


def test_login_wrong_password_rejected(client):
    email = unique_email()
    client.post(
        "/register",
        json={"full_name": "Ali Khan", "email": email, "password": "StrongPass123!"},
    )
    resp = client.post("/login", json={"email": email, "password": "WrongPassword123!"})
    assert resp.status_code == 401


def test_login_nonexistent_user_rejected(client):
    resp = client.post("/login", json={"email": unique_email(), "password": "whatever123"})
    assert resp.status_code == 401


def test_profile_requires_access_key(client):
    resp = client.get("/profile")
    assert resp.status_code == 403 or resp.status_code == 401


def test_profile_returns_current_user(client):
    email = unique_email()
    token = register_and_login(client, email)
    resp = client.get("/profile", headers=auth_headers(token))
    assert resp.status_code == 200
    assert resp.json()["email"] == email


def test_invalid_access_key_rejected(client):
    resp = client.get("/profile", headers=auth_headers("this.is.not.a.valid.jwt"))
    assert resp.status_code == 401


def test_register_duplicate_email_different_case_rejected(client):
    """
    Regression test: "User@Example.com" and "user@example.com" must be
    treated as the same account, not two different ones.
    """
    email = unique_email()
    client.post(
        "/register",
        json={"full_name": "Ali Khan", "email": email, "password": "StrongPass123!"},
    )
    resp = client.post(
        "/register",
        json={"full_name": "Ali Khan", "email": email.upper(), "password": "StrongPass123!"},
    )
    assert resp.status_code == 409


def test_login_with_different_email_case_succeeds(client):
    """Regression test: a user must be able to log in regardless of the
    letter casing they type, as long as it matches ignoring case."""
    email = unique_email()
    client.post(
        "/register",
        json={"full_name": "Ali Khan", "email": email, "password": "StrongPass123!"},
    )
    resp = client.post("/login", json={"email": email.upper(), "password": "StrongPass123!"})
    assert resp.status_code == 200
    assert "access_token" in resp.json()
