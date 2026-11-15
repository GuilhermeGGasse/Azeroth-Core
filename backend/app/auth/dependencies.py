
import jwt

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.auth.repository import AuthRepository
from app.core.security import decode_access_token
from app.database.connection import get_db
from app.users.user import User


bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Retrieve the authenticated user from a JWT access token."""

    unauthorized_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired authentication credentials.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    if credentials is None:
        raise unauthorized_exception

    try:
        payload = decode_access_token(credentials.credentials)
        subject = payload.get("sub")

        if not isinstance(subject, str):
            raise unauthorized_exception

        user_id = int(subject)

        if user_id <= 0 or str(user_id) != subject:
            raise unauthorized_exception

    except (jwt.InvalidTokenError, ValueError):
        raise unauthorized_exception from None

    repository = AuthRepository(db)
    user = repository.get_by_id(user_id)

    if user is None:
        raise unauthorized_exception

    return user
