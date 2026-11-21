
from datetime import datetime, timedelta, timezone

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.repository import AuthRepository
from app.auth.schemas import (
    AuthTokenPair,
    UserLogin,
    UserRegister,
)
from app.auth.session_repository import SessionRepository
from app.core.config import settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)
from app.users.user import User


class UserAlreadyExistsError(Exception):
    """Raised when an email is already registered."""


class InvalidCredentialsError(Exception):
    """Raised when login credentials are invalid."""


class InvalidRefreshTokenError(Exception):
    """Raised when a refresh token is invalid or expired."""


class AuthService:
    def __init__(self, db: Session):
        self.db = db
        self.repository = AuthRepository(db)
        self.session_repository = SessionRepository(db)

    def register(self, data: UserRegister) -> User:
        email = str(data.email).strip().lower()

        if self.repository.get_by_email(email) is not None:
            raise UserAlreadyExistsError("Email already registered.")

        hashed_password = hash_password(data.password)

        try:
            user = self.repository.create(
                email=email,
                password_hash=hashed_password,
                name=data.name,
            )

            self.db.commit()
            self.db.refresh(user)

            return user

        except IntegrityError as exc:
            self.db.rollback()
            raise UserAlreadyExistsError(
                "Email already registered."
            ) from exc

        except Exception:
            self.db.rollback()
            raise

    def login(self, data: UserLogin) -> AuthTokenPair:
        email = str(data.email).strip().lower()

        user = self.repository.get_by_email(email)

        if user is None:
            raise InvalidCredentialsError("Invalid email or password.")

        if not verify_password(data.password, user.password_hash):
            raise InvalidCredentialsError("Invalid email or password.")

        now = datetime.now(timezone.utc)

        session_expires_at = now + timedelta(
            days=settings.REFRESH_TOKEN_EXPIRE_DAYS
        )

        refresh_token = create_refresh_token()
        refresh_token_hash = hash_refresh_token(refresh_token)

        try:
            session = self.session_repository.create(
                user_id=user.id,
                token_hash=refresh_token_hash,
                expires_at=session_expires_at,
            )

            access_token = create_access_token(
                subject=str(user.id),
                session_id=str(session.id),
            )

            self.db.commit()

            return AuthTokenPair(
                access_token=access_token,
                refresh_token=refresh_token,
            )

        except Exception:
            self.db.rollback()
            raise

    def refresh(self, refresh_token: str) -> AuthTokenPair:
        token_hash = hash_refresh_token(refresh_token)

        token = self.session_repository.get_token_by_hash(
            token_hash,
            for_update=True,
        )

        if token is None:
            raise InvalidRefreshTokenError("Invalid refresh token.")

        reuse_detected = False

        try:
            session = self.session_repository.get_by_id(
                token.session_id,
                for_update=True,
            )

            if session is None:
                raise InvalidRefreshTokenError(
                    "Invalid refresh token."
                )

            now = datetime.now(timezone.utc)

            if (
                session.revoked_at is not None
                or session.expires_at <= now
            ):
                raise InvalidRefreshTokenError(
                    "Session is expired or revoked."
                )

            if (
                token.used_at is not None
                or token.revoked_at is not None
            ):
                self.session_repository.revoke_session(
                    session,
                    now,
                )

                self.db.commit()
                reuse_detected = True

            elif token.expires_at <= now:
                raise InvalidRefreshTokenError(
                    "Refresh token expired."
                )

            else:
                new_refresh_token = create_refresh_token()
                new_refresh_token_hash = hash_refresh_token(
                    new_refresh_token
                )

                self.session_repository.mark_token_used(
                    token,
                    now,
                )

                self.session_repository.create_token(
                    session_id=session.id,
                    token_hash=new_refresh_token_hash,
                    expires_at=session.expires_at,
                )

                session.last_used_at = now

                access_token = create_access_token(
                    subject=str(session.user_id),
                    session_id=str(session.id),
                )

                self.db.commit()

                return AuthTokenPair(
                    access_token=access_token,
                    refresh_token=new_refresh_token,
                )

        except Exception:
            self.db.rollback()
            raise

        if reuse_detected:
            raise InvalidRefreshTokenError(
                "Refresh token reuse detected. Session revoked."
            )

        raise InvalidRefreshTokenError("Invalid refresh token.")

    def logout(self, refresh_token: str) -> None:
        """Revoke the session associated with a refresh token."""

        token_hash = hash_refresh_token(refresh_token)

        try:
            token = self.session_repository.get_token_by_hash(
                token_hash,
                for_update=True,
            )

            if token is None:
                raise InvalidRefreshTokenError(
                    "Invalid refresh token."
                )

            session = self.session_repository.get_by_id(
                token.session_id,
                for_update=True,
            )

            if session is None:
                raise InvalidRefreshTokenError(
                    "Invalid refresh token."
                )

            if session.revoked_at is None:
                now = datetime.now(timezone.utc)

                self.session_repository.revoke_session(
                    session,
                    now,
                )

                self.db.commit()

        except Exception:
            self.db.rollback()
            raise

