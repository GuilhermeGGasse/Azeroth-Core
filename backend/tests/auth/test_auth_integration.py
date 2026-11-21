
from datetime import datetime, timedelta, timezone
import uuid

from app.auth.session_repository import SessionRepository
from app.auth.service import AuthService
from app.core.config import settings
from app.core.security import hash_refresh_token


PASSWORD = "StrongPassword123!"


def get_allowed_origin():
    return (
        settings.FRONTEND_ORIGINS
        .split(",")[0]
        .strip()
        .rstrip("/")
    )


def register_and_login(client):
    email = f"integration-{uuid.uuid4()}@example.com"

    register_response = client.post(
        "/auth/register",
        json={
            "email": email,
            "password": PASSWORD,
        },
    )

    assert register_response.status_code == 201

    login_response = client.post(
        "/auth/login",
        json={
            "email": email,
            "password": PASSWORD,
        },
    )

    assert login_response.status_code == 200

    return login_response


class TestAuthenticationIntegration:

    def test_refresh_token_reuse_revokes_rotated_token(
        self,
        client,
    ):
        login_response = register_and_login(client)

        original_token = login_response.cookies.get(
            "refresh_token"
        )

        headers = {"Origin": get_allowed_origin()}

        # Primeira renovação: deve funcionar.
        refresh_response = client.post(
            "/auth/refresh",
            headers=headers,
        )

        assert refresh_response.status_code == 200

        rotated_token = refresh_response.cookies.get(
            "refresh_token"
        )

        assert rotated_token
        assert rotated_token != original_token

        # Reutilização do token anterior.
        client.cookies.clear()

        client.cookies.set(
            "refresh_token",
            original_token,
            path="/auth",
        )

        replay_response = client.post(
            "/auth/refresh",
            headers=headers,
        )

        assert replay_response.status_code == 401

        # A reutilização deve revogar toda a sessão,
        # inclusive o token que havia sido recém-emitido.
        client.cookies.set(
            "refresh_token",
            rotated_token,
            path="/auth",
        )

        revoked_response = client.post(
            "/auth/refresh",
            headers=headers,
        )

        assert revoked_response.status_code == 401

    def test_logout_invalidates_existing_access_token(
        self,
        client,
    ):
        login_response = register_and_login(client)

        access_token = login_response.json()["access_token"]

        logout_response = client.post(
            "/auth/logout",
            headers={"Origin": get_allowed_origin()},
        )

        assert logout_response.status_code == 204

        # O JWT ainda não expirou, mas sua sessão foi revogada.
        response = client.get(
            "/auth/me",
            headers={
                "Authorization": f"Bearer {access_token}"
            },
        )

        assert response.status_code == 401

    def test_expired_session_rejects_refresh(
        self,
        client,
        db_session,
    ):
        login_response = register_and_login(client)

        refresh_token = login_response.cookies.get(
            "refresh_token"
        )

        repository = SessionRepository(db_session)

        stored_token = repository.get_token_by_hash(
            hash_refresh_token(refresh_token)
        )

        assert stored_token is not None

        stored_token.session.expires_at = (
            datetime.now(timezone.utc) - timedelta(minutes=1)
        )

        db_session.commit()

        response = client.post(
            "/auth/refresh",
            headers={"Origin": get_allowed_origin()},
        )

        assert response.status_code == 401

    def test_revoking_one_session_does_not_revoke_another(
        self,
        client,
        db_session,
    ):
        # Primeiro usuário e sua sessão.
        first_login = register_and_login(client)

        first_access_token = first_login.json()["access_token"]
        first_refresh_token = first_login.cookies.get(
            "refresh_token"
        )

        # Segundo usuário e sua sessão.
        second_login = register_and_login(client)

        second_access_token = second_login.json()["access_token"]

        # Revoga somente a primeira sessão.
        service = AuthService(db_session)
        service.logout(first_refresh_token)

        # Primeira sessão deve ser rejeitada.
        first_response = client.get(
            "/auth/me",
            headers={
                "Authorization": f"Bearer {first_access_token}"
            },
        )

        # Segunda sessão deve continuar válida.
        second_response = client.get(
            "/auth/me",
            headers={
                "Authorization": f"Bearer {second_access_token}"
            },
        )

        assert first_response.status_code == 401
        assert second_response.status_code == 200
