
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.repository import AuthRepository
from app.auth.schemas import TokenResponse, UserLogin, UserRegister
from app.core.security import (
    create_access_token,
    hash_password,
    verify_password,
)
from app.users.user import User


class UserAlreadyExistsError(Exception):
    """Raised when an email is already registered."""


class InvalidCredentialsError(Exception):
    """Raised when login credentials are invalid."""


class AuthService:
    def __init__(self, db: Session):
        self.db = db
        self.repository = AuthRepository(db)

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

    def login(self, data: UserLogin) -> TokenResponse:
        email = str(data.email).strip().lower()

        user = self.repository.get_by_email(email)

        if user is None:
            raise InvalidCredentialsError("Invalid email or password.")

        if not verify_password(data.password, user.password_hash):
            raise InvalidCredentialsError("Invalid email or password.")

        access_token = create_access_token(
            subject=str(user.id),
        )

        return TokenResponse(
            access_token=access_token,
        )
