import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.user import UserRole


class UserRegister(BaseModel):
    """
    Payload for POST /register.

    Password rules are validated ONCE here, with clear error messages,
    so invalid input is rejected before it ever reaches the hashing layer.
    Min/max length is a sane usability + basic anti-DoS guard — it is NOT
    related to the old bcrypt 72-byte bug, since Argon2 (used for hashing)
    has no such byte-length restriction.
    """

    full_name: str = Field(..., min_length=2, max_length=150, examples=["Ali Khan"])
    email: EmailStr = Field(..., examples=["ali@example.com"])
    password: str = Field(..., min_length=8, max_length=128, examples=["StrongPass123!"])

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        # Emails are case-insensitive per the domain part, and in practice
        # almost always treated as fully case-insensitive. Without this,
        # "User@Example.com" and "user@example.com" would be treated as two
        # different accounts (bypassing the unique-email check) and the user
        # could lock themselves out by logging in with different casing than
        # they registered with.
        return v.strip().lower()

    @field_validator("password")
    @classmethod
    def password_strength(cls, v: str) -> str:
        if not any(c.isupper() for c in v):
            raise ValueError("Password must contain at least one uppercase letter")
        if not any(c.islower() for c in v):
            raise ValueError("Password must contain at least one lowercase letter")
        if not any(c.isdigit() for c in v):
            raise ValueError("Password must contain at least one digit")
        return v


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        return v.strip().lower()


class UserProfile(BaseModel):
    id: uuid.UUID
    full_name: str
    email: EmailStr
    role: UserRole
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
