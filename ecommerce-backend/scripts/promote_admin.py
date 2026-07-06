"""
One-off maintenance script: promote an existing registered user to admin.

There is deliberately NO public API endpoint for this (an endpoint that
lets anyone grant themselves admin would be a serious security hole).
Run this directly against the database instead.

Usage:
    python -m scripts.promote_admin user@example.com
"""

import sys

from app.db.session import SessionLocal
from app.models.user import User, UserRole


def promote_to_admin(email: str) -> None:
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == email).first()
        if not user:
            print(f"No user found with email: {email}")
            sys.exit(1)

        if user.role == UserRole.admin:
            print(f"'{email}' is already an admin.")
            return

        user.role = UserRole.admin
        db.commit()
        print(f"'{email}' has been promoted to admin.")
    finally:
        db.close()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python -m scripts.promote_admin <email>")
        sys.exit(1)

    promote_to_admin(sys.argv[1])
