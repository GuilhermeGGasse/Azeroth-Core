
from datetime import datetime, timedelta, timezone
import uuid

import pytest

from app.auth.schemas import UserLogin, UserRegister
from app.auth.service import (
    AuthService,
    InvalidCredentialsError,
    InvalidRefreshTokenError,
    UserAlreadyExistsError,
)
from app.auth.session_repository import SessionRepository
from app.core.security import (
    decode_access_token,
    hash_refresh_token,
    verify_password,
)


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
            email="TEST@example.com",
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

        service.register(
            UserRegister(
                email="login@example.com",
                password="StrongPassword123!",
            )
        )

        login_data = UserLogin(
            email="login@example.com",
            password="StrongPassword123!",
        )

        result = service.login(login_data)

        assert result.access_token
        assert result.refresh_token
        assert result.token_type == "bearer"

    def test_login_creates_session(self, db_session):
        service = AuthService(db_session)

        user = service.register(
            UserRegister(
                email="session@example.com",
                password="StrongPassword123!",
            )
        )

        result = service.login(
            UserLogin(
                email="session@example.com",
                password="StrongPassword123!",
            )
        )

        token_hash = hash_refresh_token(result.refresh_token)

        repository = SessionRepository(db_session)
        stored_token = repository.get_token_by_hash(token_hash)

        assert stored_token is not None
        assert stored_token.session.user_id == user.id
        assert stored_token.session.revoked_at is None

    def test_login_access_token_contains_session_id(self, db_session):
        service = AuthService(db_session)

        user = service.register(
            UserRegister(
                email="sid@example.com",
                password="StrongPassword123!",
            )
        )

        result = service.login(
            UserLogin(
                email="sid@example.com",
                password="StrongPassword123!",
            )
        )

        payload = decode_access_token(result.access_token)

        repository = SessionRepository(db_session)
        stored_token = repository.get_token_by_hash(
            hash_refresh_token(result.refresh_token)
        )

        assert payload["sub"] == str(user.id)
        assert payload["sid"] == str(stored_token.session_id)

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
            email="NORMALIZED@example.com",
            password="StrongPassword123!",
        )

        result = service.login(login_data)

        assert result.access_token
        assert result.refresh_token


class TestAuthServiceRefresh:
    def create_authenticated_session(self, db_session):
        service = AuthService(db_session)

        email = f"refresh-{uuid.uuid4()}@example.com"

        service.register(
            UserRegister(
                email=email,
                password="StrongPassword123!",
            )
        )

        tokens = service.login(
            UserLogin(
                email=email,
                password="StrongPassword123!",
            )
        )

        repository = SessionRepository(db_session)

        stored_token = repository.get_token_by_hash(
            hash_refresh_token(tokens.refresh_token)
        )

        return service, repository, tokens, stored_token

    def test_refresh_rotates_refresh_token(self, db_session):
        service, repository, tokens, stored_token = (
            self.create_authenticated_session(db_session)
        )

        original_hash = hash_refresh_token(tokens.refresh_token)

        result = service.refresh(tokens.refresh_token)

        new_hash = hash_refresh_token(result.refresh_token)

        assert result.access_token
        assert result.refresh_token
        assert result.refresh_token != tokens.refresh_token

        old_token = repository.get_token_by_hash(original_hash)
        new_token = repository.get_token_by_hash(new_hash)

        assert old_token.used_at is not None
        assert new_token is not None
        assert new_token.used_at is None
        assert new_token.session_id == stored_token.session_id

    def test_refresh_preserves_session_id(self, db_session):
        service, repository, tokens, stored_token = (
            self.create_authenticated_session(db_session)
        )

        result = service.refresh(tokens.refresh_token)

        payload = decode_access_token(result.access_token)

        assert payload["sid"] == str(stored_token.session_id)

    def test_refresh_preserves_original_session_expiration(
        self,
        db_session,
    ):
        service, repository, tokens, stored_token = (
            self.create_authenticated_session(db_session)
        )

        original_expiration = stored_token.session.expires_at

        result = service.refresh(tokens.refresh_token)

        new_token = repository.get_token_by_hash(
            hash_refresh_token(result.refresh_token)
        )

        assert new_token.expires_at == original_expiration

    def test_refresh_rejects_unknown_token(self, db_session):
        service = AuthService(db_session)

        with pytest.raises(InvalidRefreshTokenError):
            service.refresh("invalid-refresh-token")

    def test_refresh_rejects_expired_token(self, db_session):
        service, repository, tokens, stored_token = (
            self.create_authenticated_session(db_session)
        )

        stored_token.expires_at = (
            datetime.now(timezone.utc) - timedelta(minutes=1)
        )

        db_session.commit()

        with pytest.raises(InvalidRefreshTokenError):
            service.refresh(tokens.refresh_token)

    def test_refresh_rejects_revoked_session(self, db_session):
        service, repository, tokens, stored_token = (
            self.create_authenticated_session(db_session)
        )

        stored_token.session.revoked_at = datetime.now(timezone.utc)
        db_session.commit()

        with pytest.raises(InvalidRefreshTokenError):
            service.refresh(tokens.refresh_token)

    def test_refresh_reuse_revokes_entire_session(self, db_session):
        service, repository, tokens, stored_token = (
            self.create_authenticated_session(db_session)
        )

        session_id = stored_token.session_id

        # Primeiro uso: renovação válida.
        service.refresh(tokens.refresh_token)

        # Segundo uso do mesmo token: deve detectar reutilização.
        with pytest.raises(
            InvalidRefreshTokenError,
            match="reuse detected",
        ):
            service.refresh(tokens.refresh_token)

        db_session.expire_all()

        session = repository.get_by_id(session_id)

        assert session.revoked_at is not None

        active_tokens = [
            token
            for token in session.tokens
            if token.revoked_at is None
        ]

        assert active_tokens == []


class TestAuthServiceLogout:
    def create_authenticated_session(self, db_session):
        service = AuthService(db_session)

        email = f"logout-{uuid.uuid4()}@example.com"

        service.register(
            UserRegister(
                email=email,
                password="StrongPassword123!",
            )
        )

        tokens = service.login(
            UserLogin(
                email=email,
                password="StrongPassword123!",
            )
        )

        repository = SessionRepository(db_session)

        stored_token = repository.get_token_by_hash(
            hash_refresh_token(tokens.refresh_token)
        )

        return service, repository, tokens, stored_token

    def test_logout_revokes_session(self, db_session):
        service, repository, tokens, stored_token = (
            self.create_authenticated_session(db_session)
        )

        session_id = stored_token.session_id

        service.logout(tokens.refresh_token)

        db_session.expire_all()

        session = repository.get_by_id(session_id)

        assert session.revoked_at is not None

    def test_logout_revokes_all_session_tokens(self, db_session):
        service, repository, tokens, stored_token = (
            self.create_authenticated_session(db_session)
        )

        session_id = stored_token.session_id

        refreshed_tokens = service.refresh(tokens.refresh_token)

        service.logout(refreshed_tokens.refresh_token)

        db_session.expire_all()

        session = repository.get_by_id(session_id)

        assert all(
            token.revoked_at is not None
            for token in session.tokens
        )

    def test_logout_rejects_unknown_token(self, db_session):
        service = AuthService(db_session)

        with pytest.raises(InvalidRefreshTokenError):
            service.logout("invalid-refresh-token")

    def test_logout_is_idempotent(self, db_session):
        service, repository, tokens, stored_token = (
            self.create_authenticated_session(db_session)
        )

        service.logout(tokens.refresh_token)

        # Uma segunda tentativa não deve gerar erro.
        service.logout(tokens.refresh_token)

        db_session.expire_all()

        session = repository.get_by_id(stored_token.session_id)

        assert session.revoked_at is not None
