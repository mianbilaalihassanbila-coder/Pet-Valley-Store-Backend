"""
Security utilities: password hashing and JWT token handling.

IMPORTANT — Why Argon2 instead of bcrypt:
------------------------------------------------
The previous project used bcrypt, which throws:
    "ValueError: password cannot be longer than 72 bytes"
This happens because bcrypt silently truncates/rejects any password whose
UTF-8 byte length exceeds 72 bytes (long passwords, or short passwords
that contain multi-byte characters like Urdu/Arabic/emoji, can trigger it).

Argon2 (winner of the Password Hashing Competition) has NO such length
restriction, is memory-hard (more resistant to GPU cracking than bcrypt),
and is the modern recommended default. Switching to it removes this
entire class of error permanently — there is no length check to fail.

We additionally enforce a *sane* max length (128 chars) at the Pydantic
schema layer (see app/schemas/user.py) purely to prevent someone from
submitting a multi-megabyte string as a "password" (a basic DoS guard),
NOT because Argon2 requires it.
"""

from datetime import datetime, timedelta, timezone
from typing import Any

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import settings

# Argon2 is used exclusively — no bcrypt fallback, so the old 72-byte
# error class cannot resurface even if a dependency changes behavior.
pwd_context = CryptContext(schemes=["argon2"], deprecated="auto")


def hash_password(plain_password: str) -> str:
    """Hash a plain-text password using Argon2."""
    return pwd_context.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain-text password against its Argon2 hash."""
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(subject: str, role: str, expires_minutes: int | None = None) -> str:
    """
    Create a signed JWT access token ("Access Key").

    The token payload deliberately stays minimal (sub, role, exp) so the
    token itself remains short and easy to paste into Swagger's single
    Authorize field.
    """
    expire = datetime.now(timezone.utc) + timedelta(
        minutes=expires_minutes if expires_minutes is not None else settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    to_encode: dict[str, Any] = {"sub": subject, "role": role, "exp": expire}
    return jwt.encode(to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any] | None:
    """Decode and validate a JWT access token. Returns None if invalid/expired."""
    try:
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
        return payload
    except JWTError:
        return None
