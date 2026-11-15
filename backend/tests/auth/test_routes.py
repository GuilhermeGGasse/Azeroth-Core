
import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.auth.routes import router
from app.database.connection import get_db


@pytest.fixture
def app():
    application = FastAPI()
    application.include_router(router)

    return application


@pytest.fixture
def client(app, db_session):
    app.dependency_overrides[get_db] = lambda: db_session

    yield TestClient(app)

    app.dependency_overrides.clear()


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
