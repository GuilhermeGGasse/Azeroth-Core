
import jwt

from datetime import datetime, timezone
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.auth.repository import AuthRepository
from app.auth.session_repository import SessionRepository
from app.core.security import decode_access_token
from app.database.connection import get_db
from app.users.user import User


bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Retrieve the authenticated user from an active session."""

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
        session_id = payload.get("sid")

        if not isinstance(subject, str):
            raise unauthorized_exception

        if not isinstance(session_id, str):
            raise unauthorized_exception

        user_id = int(subject)
        session_uuid = UUID(session_id)

        if user_id <= 0 or str(user_id) != subject:
            raise unauthorized_exception

    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise unauthorized_exception from None

    session_repository = SessionRepository(db)

    auth_session = session_repository.get_by_id(session_uuid)

    if auth_session is None:
        raise unauthorized_exception

    now = datetime.now(timezone.utc)

    if (
        auth_session.user_id != user_id
        or auth_session.revoked_at is not None
        or auth_session.expires_at <= now
    ):
        raise unauthorized_exception

    user_repository = AuthRepository(db)
    user = user_repository.get_by_id(user_id)

    if user is None:
        raise unauthorized_exception

    return user
