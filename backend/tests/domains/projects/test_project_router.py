
from datetime import datetime, timedelta, timezone
import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.core.security import create_access_token
from app.database.connection import get_db
from app.domains.projects.project import Project
from app.domains.projects.router import router
from app.users.user import User


from app.auth.auth_session import AuthSession


# ----------------------------------------------------------------------
# Fixtures
# ----------------------------------------------------------------------


@pytest.fixture
def project_owner(db_session):
    user = User(
        email=f"project-owner-{uuid.uuid4()}@test.com",
        password_hash="test-password-hash",
        name="Project Owner",
    )

    db_session.add(user)
    db_session.flush()

    return user


@pytest.fixture
def another_user(db_session):
    user = User(
        email=f"another-user-{uuid.uuid4()}@test.com",
        password_hash="test-password-hash",
        name="Another User",
    )

    db_session.add(user)
    db_session.flush()

    return user


@pytest.fixture
def existing_project(db_session, project_owner):
    project = Project(
        name="Existing Project",
        user_id=project_owner.id,
    )

    db_session.add(project)
    db_session.flush()

    return project


@pytest.fixture
def app(db_session):
    application = FastAPI()
    application.include_router(router)

    def override_get_db():
        yield db_session

    application.dependency_overrides[get_db] = override_get_db

    yield application

    application.dependency_overrides.clear()


@pytest.fixture
def client(app):
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def auth_headers(project_owner, db_session):
    auth_session = AuthSession(
        user_id=project_owner.id,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
    )
    db_session.add(auth_session)
    db_session.flush()

    token = create_access_token(
        subject=str(project_owner.id),
        session_id=str(auth_session.id),
    )

    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def another_user_headers(another_user, db_session):
    auth_session = AuthSession(
        user_id=another_user.id,
        expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
    )
    db_session.add(auth_session)
    db_session.flush()

    token = create_access_token(
        subject=str(another_user.id),
        session_id=str(auth_session.id),
    )

    return {"Authorization": f"Bearer {token}"}


# ----------------------------------------------------------------------
# Creation
# ----------------------------------------------------------------------


def test_creates_project(client, auth_headers, project_owner):
    response = client.post(
        "/projects",
        json={"name": "New Project"},
        headers=auth_headers,
    )

    assert response.status_code == 201

    data = response.json()

    assert data["id"] is not None
    assert data["name"] == "New Project"
    assert data["user_id"] == project_owner.id
    assert data["created_at"] is not None
    assert data["updated_at"] is not None


def test_create_uses_authenticated_user_id(
    client,
    auth_headers,
    project_owner,
    another_user,
):
    response = client.post(
        "/projects",
        json={
            "name": "New Project",
            "user_id": another_user.id,
        },
        headers=auth_headers,
    )

    assert response.status_code == 201
    assert response.json()["user_id"] == project_owner.id


def test_rejects_project_creation_without_name(client, auth_headers):
    response = client.post(
        "/projects",
        json={},
        headers=auth_headers,
    )

    assert response.status_code == 422


# ----------------------------------------------------------------------
# Retrieval
# ----------------------------------------------------------------------


def test_gets_authenticated_users_projects(
    client,
    auth_headers,
    project_owner,
    another_user,
    db_session,
):
    own_project = Project(
        name="Own Project",
        user_id=project_owner.id,
    )

    foreign_project = Project(
        name="Foreign Project",
        user_id=another_user.id,
    )

    db_session.add_all([own_project, foreign_project])
    db_session.flush()

    response = client.get(
        "/projects",
        headers=auth_headers,
    )

    assert response.status_code == 200

    data = response.json()

    assert len(data) == 1
    assert data[0]["name"] == "Own Project"
    assert data[0]["user_id"] == project_owner.id


def test_gets_project_by_id(
    client,
    auth_headers,
    existing_project,
):
    response = client.get(
        f"/projects/{existing_project.id}",
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json()["id"] == existing_project.id
    assert response.json()["name"] == "Existing Project"


def test_returns_404_for_another_users_project(
    client,
    another_user_headers,
    existing_project,
):
    response = client.get(
        f"/projects/{existing_project.id}",
        headers=another_user_headers,
    )

    assert response.status_code == 404


def test_returns_404_for_unknown_project(client, auth_headers):
    response = client.get(
        "/projects/999999999",
        headers=auth_headers,
    )

    assert response.status_code == 404


# ----------------------------------------------------------------------
# Update
# ----------------------------------------------------------------------


def test_updates_project(
    client,
    auth_headers,
    existing_project,
):
    response = client.patch(
        f"/projects/{existing_project.id}",
        json={"name": "Updated Project"},
        headers=auth_headers,
    )

    assert response.status_code == 200
    assert response.json()["name"] == "Updated Project"


def test_rejects_update_of_another_users_project(
    client,
    another_user_headers,
    existing_project,
):
    response = client.patch(
        f"/projects/{existing_project.id}",
        json={"name": "Unauthorized Update"},
        headers=another_user_headers,
    )

    assert response.status_code == 404


def test_rejects_empty_project_update(client, auth_headers, existing_project):
    response = client.patch(
        f"/projects/{existing_project.id}",
        json={},
        headers=auth_headers,
    )

    assert response.status_code == 422


# ----------------------------------------------------------------------
# Deletion
# ----------------------------------------------------------------------


def test_deletes_project(
    client,
    auth_headers,
    existing_project,
    db_session,
):
    project_id = existing_project.id

    response = client.delete(
        f"/projects/{project_id}",
        headers=auth_headers,
    )

    assert response.status_code == 204
    assert response.content == b""
    assert db_session.get(Project, project_id) is None


def test_rejects_deletion_of_another_users_project(
    client,
    another_user_headers,
    existing_project,
):
    response = client.delete(
        f"/projects/{existing_project.id}",
        headers=another_user_headers,
    )

    assert response.status_code == 404


# ----------------------------------------------------------------------
# Authentication
# ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("POST", "/projects", {"name": "Unauthorized Project"}),
        ("GET", "/projects", None),
        ("GET", "/projects/1", None),
        ("PATCH", "/projects/1", {"name": "Unauthorized Update"}),
        ("DELETE", "/projects/1", None),
    ],
)
def test_rejects_requests_without_token(
    client,
    method,
    path,
    payload,
):
    response = client.request(
        method,
        path,
        json=payload,
    )

    assert response.status_code == 401


def test_rejects_invalid_token(client):
    response = client.get(
        "/projects",
        headers={
            "Authorization": "Bearer invalid-token",
        },
    )

    assert response.status_code == 401


def test_rejects_expired_token(client, project_owner):
    expired_token = create_access_token(
        subject=str(project_owner.id),
        session_id=str(uuid.uuid4()),
        expires_delta=timedelta(seconds=-1),
    )

    response = client.get(
        "/projects",
        headers={
            "Authorization": f"Bearer {expired_token}",
        },
    )

    assert response.status_code == 401
