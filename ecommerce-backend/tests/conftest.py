"""
Shared pytest fixtures.

IMPORTANT: environment variables MUST be set before `app.main` (and
therefore `app.core.config`) is imported anywhere, since Settings() reads
them at import time. Each test function gets a fresh in-memory SQLite
database so tests never leak state into one another.
"""

import os
import uuid

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-pytest-only-do-not-use-in-prod")
os.environ.setdefault("APP_ENV", "testing")
os.environ.setdefault("ACCESS_TOKEN_EXPIRE_MINUTES", "60")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

import app.models  # noqa: E402, F401  (ensures every model is registered on Base.metadata)
from app.db.base import Base  # noqa: E402
from app.db.session import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models.user import User, UserRole  # noqa: E402
from app.core.security import hash_password  # noqa: E402

engine = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def _override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = _override_get_db


@pytest.fixture(autouse=True)
def _fresh_database():
    """Create all tables before each test and drop them after — full isolation."""
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture
def db_session():
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


def register_and_login(client: TestClient, email: str, password: str = "StrongPass123!") -> str:
    """Helper: register a normal user and return their Access Key."""
    client.post(
        "/register",
        json={"full_name": "Test User", "email": email, "password": password},
    )
    resp = client.post("/login", json={"email": email, "password": password})
    return resp.json()["access_token"]


def make_admin_and_login(client: TestClient, db_session, email: str, password: str = "AdminPass123!") -> str:
    """
    Helper: create a user via the real /register endpoint (so password
    hashing goes through the real code path), then promote them to admin
    directly in the DB (there is no public promote-to-admin endpoint by
    design), then log in and return their Access Key.
    """
    client.post(
        "/register",
        json={"full_name": "Admin User", "email": email, "password": password},
    )
    user = db_session.query(User).filter(User.email == email).first()
    user.role = UserRole.admin
    db_session.commit()

    resp = client.post("/login", json={"email": email, "password": password})
    return resp.json()["access_token"]


def auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def unique_email(prefix: str = "user") -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}@example.com"
