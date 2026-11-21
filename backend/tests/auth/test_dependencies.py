
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.auth.repository import AuthRepository
from app.auth.session_repository import SessionRepository
from app.core.config import settings
from app.core.security import (
    create_access_token,
    hash_password,
    hash_refresh_token,
)
from app.database.connection import get_db
from app.users.user import User


@pytest.fixture
def app():
    application = FastAPI()

    @application.get("/protected")
    def protected_route(
        current_user: User = Depends(get_current_user),
    ):
        return {
            "id": current_user.id,
            "email": current_user.email,
            "name": current_user.name,
        }

    return application


@pytest.fixture
def client(app, db_session):
    app.dependency_overrides[get_db] = lambda: db_session

    yield TestClient(app)

    app.dependency_overrides.clear()


@pytest.fixture
def test_user(db_session: Session) -> User:
    repository = AuthRepository(db_session)

    user = repository.create(
        email="auth-test@example.com",
        password_hash=hash_password("StrongPassword123!"),
        name="Auth Test",
    )

    db_session.commit()
    db_session.refresh(user)

    return user


@pytest.fixture
def test_session(db_session: Session, test_user: User):
    repository = SessionRepository(db_session)

    auth_session = repository.create(
        user_id=test_user.id,
        token_hash=hash_refresh_token("test-refresh-token"),
        expires_at=datetime.now(timezone.utc) + timedelta(days=7),
    )

    db_session.commit()
    db_session.refresh(auth_session)

    return auth_session


class TestGetCurrentUser:
    def test_returns_user_with_valid_token(
        self,
        client,
        test_user,
        test_session,
    ):
        token = create_access_token(
            subject=str(test_user.id),
            session_id=str(test_session.id),
        )

        response = client.get(
            "/protected",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        assert response.json()["id"] == test_user.id
        assert response.json()["email"] == test_user.email

    def test_rejects_request_without_token(self, client):
        response = client.get("/protected")

        assert response.status_code == 401

    def test_rejects_expired_token(
        self,
        client,
        test_user,
        test_session,
    ):
        token = create_access_token(
            subject=str(test_user.id),
            session_id=str(test_session.id),
            expires_delta=timedelta(seconds=-1),
        )

        response = client.get(
            "/protected",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 401

    def test_rejects_invalid_token(self, client):
        response = client.get(
            "/protected",
            headers={"Authorization": "Bearer invalid.token.value"},
        )

        assert response.status_code == 401

    def test_rejects_token_with_wrong_signature(
        self,
        client,
        test_user,
        test_session,
    ):
        token = jwt.encode(
            {
                "sub": str(test_user.id),
                "sid": str(test_session.id),
                "exp": 9999999999,
            },
            "wrong-secret-key-that-is-at-least-32-bytes",
            algorithm=settings.JWT_ALGORITHM,
        )

        response = client.get(
            "/protected",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 401

    def test_rejects_token_without_subject(
        self,
        client,
        test_session,
    ):
        token = create_access_token(
            subject="",
            session_id=str(test_session.id),
        )

        response = client.get(
            "/protected",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 401

    def test_rejects_token_with_user_id_not_matching_session(
        self,
        client,
        test_session,
    ):
        token = create_access_token(
            subject="999999999",
            session_id=str(test_session.id),
        )

        response = client.get(
            "/protected",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 401

    def test_rejects_non_numeric_subject(
        self,
        client,
        test_session,
    ):
        token = create_access_token(
            subject="invalid-user-id",
            session_id=str(test_session.id),
        )

        response = client.get(
            "/protected",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 401
