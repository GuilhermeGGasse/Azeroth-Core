
import pytest

from app.auth.schemas import UserLogin, UserRegister
from app.auth.service import (
    AuthService,
    InvalidCredentialsError,
    UserAlreadyExistsError,
)
from app.core.security import verify_password
from app.users.user import User


class TestAuthServiceRegister:
    def test_register_creates_user(self, db_session):
        service = AuthService(db_session)

        data = UserRegister(
            email="test@example.com",
            password="StrongPassword123!",
            name="Test User",
        )

        user = service.register(data)

        assert user.id is not None
        assert user.email == "test@example.com"
        assert user.name == "Test User"

    def test_register_normalizes_email(self, db_session):
        service = AuthService(db_session)

        data = UserRegister(
            email="  TEST@EXAMPLE.COM  ",
            password="StrongPassword123!",
        )

        user = service.register(data)

        assert user.email == "test@example.com"

    def test_register_hashes_password(self, db_session):
        service = AuthService(db_session)

        password = "StrongPassword123!"

        data = UserRegister(
            email="hash@example.com",
            password=password,
        )

        user = service.register(data)

        assert user.password_hash != password
        assert verify_password(password, user.password_hash)

    def test_register_rejects_duplicate_email(self, db_session):
        service = AuthService(db_session)

        data = UserRegister(
            email="duplicate@example.com",
            password="StrongPassword123!",
        )

        service.register(data)

        with pytest.raises(UserAlreadyExistsError):
            service.register(data)

    def test_register_without_name(self, db_session):
        service = AuthService(db_session)

        data = UserRegister(
            email="noname@example.com",
            password="StrongPassword123!",
        )

        user = service.register(data)

        assert user.name is None


class TestAuthServiceLogin:
    def test_login_with_valid_credentials(self, db_session):
        service = AuthService(db_session)

        register_data = UserRegister(
            email="login@example.com",
            password="StrongPassword123!",
        )

        user = service.register(register_data)

        login_data = UserLogin(
            email="login@example.com",
            password="StrongPassword123!",
        )

        result = service.login(login_data)

        assert result.access_token
        assert result.token_type == "bearer"

    def test_login_with_wrong_password(self, db_session):
        service = AuthService(db_session)

        service.register(
            UserRegister(
                email="wrongpass@example.com",
                password="StrongPassword123!",
            )
        )

        login_data = UserLogin(
            email="wrongpass@example.com",
            password="WrongPassword123!",
        )

        with pytest.raises(InvalidCredentialsError):
            service.login(login_data)

    def test_login_with_nonexistent_email(self, db_session):
        service = AuthService(db_session)

        login_data = UserLogin(
            email="unknown@example.com",
            password="StrongPassword123!",
        )

        with pytest.raises(InvalidCredentialsError):
            service.login(login_data)

    def test_login_normalizes_email(self, db_session):
        service = AuthService(db_session)

        service.register(
            UserRegister(
                email="normalized@example.com",
                password="StrongPassword123!",
            )
        )

        login_data = UserLogin(
            email="NORMALIZED@EXAMPLE.COM",
            password="StrongPassword123!",
        )

        result = service.login(login_data)

        assert result.access_token
