from app.auth.session_repository import SessionRepository
from app.core.config import settings
from app.core.security import hash_refresh_token


def get_allowed_origin():
    return settings.FRONTEND_ORIGINS.split(",")[0].strip().rstrip("/")

def login_client(client, email="session@example.com"):
    client.post(
        "/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
        },
    )

    return client.post(
        "/auth/login",
        json={
            "email": email,
            "password": "StrongPassword123!",
        },
    )


class TestRegisterRoute:
    def test_register_returns_201(self, client):
        response = client.post(
            "/auth/register",
            json={
                "email": "register@example.com",
                "password": "StrongPassword123!",
                "name": "Test User",
            },
        )

        assert response.status_code == 201

    def test_register_returns_user_data(self, client):
        response = client.post(
            "/auth/register",
            json={
                "email": "userdata@example.com",
                "password": "StrongPassword123!",
                "name": "Test User",
            },
        )

        data = response.json()

        assert data["email"] == "userdata@example.com"
        assert data["name"] == "Test User"
        assert "id" in data
        assert "created_at" in data
        assert "password_hash" not in data
        assert "password" not in data

    def test_register_without_name(self, client):
        response = client.post(
            "/auth/register",
            json={
                "email": "noname@example.com",
                "password": "StrongPassword123!",
            },
        )

        assert response.status_code == 201
        assert response.json()["name"] is None

    def test_register_rejects_duplicate_email(self, client):
        payload = {
            "email": "duplicate@example.com",
            "password": "StrongPassword123!",
        }

        first_response = client.post(
            "/auth/register",
            json=payload,
        )

        second_response = client.post(
            "/auth/register",
            json=payload,
        )

        assert first_response.status_code == 201
        assert second_response.status_code == 409

    def test_register_rejects_invalid_email(self, client):
        response = client.post(
            "/auth/register",
            json={
                "email": "invalid-email",
                "password": "StrongPassword123!",
            },
        )

        assert response.status_code == 422

    def test_register_rejects_short_password(self, client):
        response = client.post(
            "/auth/register",
            json={
                "email": "short@example.com",
                "password": "123",
            },
        )

        assert response.status_code == 422


class TestLoginRoute:
    def test_login_returns_access_token(self, client):
        client.post(
            "/auth/register",
            json={
                "email": "login@example.com",
                "password": "StrongPassword123!",
            },
        )

        response = client.post(
            "/auth/login",
            json={
                "email": "login@example.com",
                "password": "StrongPassword123!",
            },
        )

        assert response.status_code == 200

        data = response.json()

        assert "access_token" in data
        assert data["token_type"] == "bearer"

    def test_login_rejects_wrong_password(self, client):
        client.post(
            "/auth/register",
            json={
                "email": "wrongpass@example.com",
                "password": "StrongPassword123!",
            },
        )

        response = client.post(
            "/auth/login",
            json={
                "email": "wrongpass@example.com",
                "password": "WrongPassword123!",
            },
        )

        assert response.status_code == 401

    def test_login_rejects_nonexistent_email(self, client):
        response = client.post(
            "/auth/login",
            json={
                "email": "unknown@example.com",
                "password": "StrongPassword123!",
            },
        )

        assert response.status_code == 401

    def test_login_rejects_invalid_email(self, client):
        response = client.post(
            "/auth/login",
            json={
                "email": "invalid-email",
                "password": "StrongPassword123!",
            },
        )

        assert response.status_code == 422

    def test_login_rejects_missing_password(self, client):
        response = client.post(
            "/auth/login",
            json={
                "email": "missing@example.com",
            },
        )

        assert response.status_code == 422


class TestRefreshRoute:
    def test_refresh_returns_new_access_token(self, client):
        login_response = login_client(client)

        assert login_response.status_code == 200

        old_refresh_token = login_response.cookies.get(
            "refresh_token"
        )

        response = client.post(
            "/auth/refresh",
            headers={"Origin": get_allowed_origin()},
        )

        assert response.status_code == 200
        assert response.json()["access_token"]
        assert response.json()["token_type"] == "bearer"
        assert "refresh_token" not in response.json()

        new_refresh_token = response.cookies.get(
            "refresh_token"
        )

        assert new_refresh_token
        assert new_refresh_token != old_refresh_token

    def test_refresh_rejects_missing_cookie(self, client):
        response = client.post(
            "/auth/refresh",
            headers={"Origin": get_allowed_origin()},
        )

        assert response.status_code == 401

    def test_refresh_rejects_invalid_token(self, client):
        client.cookies.set(
            "refresh_token",
            "invalid-refresh-token",
            path="/auth",
        )

        response = client.post(
            "/auth/refresh",
            headers={"Origin": get_allowed_origin()},
        )

        assert response.status_code == 401

    def test_refresh_rejects_invalid_origin(self, client):
        response = client.post(
            "/auth/refresh",
            headers={"Origin": "https://malicious.example"},
        )

        assert response.status_code == 403


class TestLogoutRoute:
    def test_logout_revokes_session(self, client, db_session):
        login_response = login_client(client)

        refresh_token = login_response.cookies.get(
            "refresh_token"
        )

        repository = SessionRepository(db_session)

        stored_token = repository.get_token_by_hash(
            hash_refresh_token(refresh_token)
        )

        session_id = stored_token.session_id

        response = client.post(
            "/auth/logout",
            headers={"Origin": get_allowed_origin()},
        )

        assert response.status_code == 204

        db_session.expire_all()

        session = repository.get_by_id(session_id)

        assert session.revoked_at is not None

    def test_logout_clears_refresh_cookie(self, client):
        login_response = login_client(client)

        assert login_response.cookies.get("refresh_token")

        response = client.post(
            "/auth/logout",
            headers={"Origin": get_allowed_origin()},
        )

        assert response.status_code == 204

        set_cookie = response.headers.get("set-cookie", "")

        assert "refresh_token=" in set_cookie
        assert "Max-Age=0" in set_cookie

    def test_logout_without_cookie(self, client):
        response = client.post(
            "/auth/logout",
            headers={"Origin": get_allowed_origin()},
        )

        assert response.status_code == 204

    def test_logout_rejects_invalid_origin(self, client):
        response = client.post(
            "/auth/logout",
            headers={"Origin": "https://malicious.example"},
        )

        assert response.status_code == 403