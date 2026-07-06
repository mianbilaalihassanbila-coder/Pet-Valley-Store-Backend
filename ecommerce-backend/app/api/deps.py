"""
Shared request dependencies: authentication + role-based authorization.

WHY HTTPBearer (fixes the "too many fields in Authorize" problem):
------------------------------------------------------------------
The previous project likely used OAuth2PasswordBearer, whose "password"
flow makes Swagger UI render a full form in the Authorize popup
(username, password, client_id, client_secret, scopes...) even though
this API doesn't use OAuth2 password grants at all.

HTTPBearer makes Swagger UI show exactly ONE field ("Value") where the
admin/user pastes the JWT Access Key they received from POST /login.
Nothing else is required to authorize.
"""

import uuid

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.user import User, UserRole

# auto_error=True -> FastAPI automatically returns 401 if the header is missing/malformed
bearer_scheme = HTTPBearer(
    scheme_name="Access Key",
    description="Paste the Access Key (JWT) you received from POST /login. Example: eyJhbGciOi...",
    auto_error=True,
)


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    token = credentials.credentials
    payload = decode_access_token(token)

    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired Access Key",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if payload is None:
        raise credentials_exception

    user_id = payload.get("sub")
    if user_id is None:
        raise credentials_exception

    try:
        user_uuid = uuid.UUID(user_id)
    except (ValueError, TypeError):
        raise credentials_exception

    user = db.query(User).filter(User.id == user_uuid).first()
    if user is None:
        raise credentials_exception

    return user


def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """Use this dependency on any route that only Admins may access."""
    if current_user.role != UserRole.admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This action requires admin privileges",
        )
    return current_user
