
import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.auth.dependencies import get_current_user
from app.core.security import create_access_token
from app.database.connection import get_db
from app.domains.projects.project import Project
from app.domains.researches.research import Research
from app.domains.researches.router import router
from app.users.user import User

from datetime import datetime, timedelta, timezone

from app.auth.auth_session import AuthSession


@pytest.fixture
def project_owner(db_session):
    user = User(
        email=f"owner-{uuid.uuid4()}@test.com",
        password_hash="test-password-hash",
        name="Project Owner",
    )
    db_session.add(user)
    db_session.flush()
    return user


@pytest.fixture
def another_user(db_session):
    user = User(
        email=f"another-{uuid.uuid4()}@test.com",
        password_hash="test-password-hash",
        name="Another User",
    )
    db_session.add(user)
    db_session.flush()
    return user


@pytest.fixture
def project(db_session, project_owner):
    project = Project(
        name="Test Project",
        user_id=project_owner.id,
    )
    db_session.add(project)
    db_session.flush()
    return project


@pytest.fixture
def client(db_session):
    app = FastAPI()
    app.include_router(router)

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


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


def make_research(
    db_session,
    project_id,
    query="Test research query",
    result=None,
    status="pending",
):
    research = Research(
        project_id=project_id,
        query=query,
        result=result,
        status=status,
    )
    db_session.add(research)
    db_session.flush()
    return research


# ----------------------------------------------------------------------
# Authentication
# ----------------------------------------------------------------------


class TestResearchRouterAuthentication:

    def test_rejects_request_without_token(self, client):
        response = client.get("/researches/1")

        assert response.status_code == 401

    def test_rejects_request_with_invalid_token(self, client):
        response = client.get(
            "/researches/1",
            headers={
                "Authorization": "Bearer invalid-token",
            },
        )

        assert response.status_code == 401


# ----------------------------------------------------------------------
# Creation
# ----------------------------------------------------------------------


class TestResearchRouterCreation:

    def test_create_research(
        self,
        client,
        auth_headers,
        project,
    ):
        response = client.post(
            "/researches",
            headers=auth_headers,
            json={
                "project_id": project.id,
                "query": "Who is Arthas Menethil?",
            },
        )

        assert response.status_code == 201

        data = response.json()

        assert data["id"] is not None
        assert data["project_id"] == project.id
        assert data["query"] == "Who is Arthas Menethil?"
        assert data["result"] is None
        assert data["status"] == "pending"

    def test_create_research_with_another_users_project(
        self,
        client,
        another_user_headers,
        project,
    ):
        response = client.post(
            "/researches",
            headers=another_user_headers,
            json={
                "project_id": project.id,
                "query": "Unauthorized research",
            },
        )

        assert response.status_code == 404
        assert response.json()["detail"] == "Project not found."

    def test_create_research_with_nonexistent_project(
        self,
        client,
        auth_headers,
    ):
        response = client.post(
            "/researches",
            headers=auth_headers,
            json={
                "project_id": 999999,
                "query": "Research without project",
            },
        )

        assert response.status_code == 404

    def test_create_research_with_invalid_payload(
        self,
        client,
        auth_headers,
        project,
    ):
        response = client.post(
            "/researches",
            headers=auth_headers,
            json={
                "project_id": project.id,
                "query": "",
            },
        )

        assert response.status_code == 422


# ----------------------------------------------------------------------
# Retrieval
# ----------------------------------------------------------------------


class TestResearchRouterRetrieval:

    def test_get_research(
        self,
        db_session,
        client,
        auth_headers,
        project,
    ):
        research = make_research(
            db_session,
            project.id,
        )

        response = client.get(
            f"/researches/{research.id}",
            headers=auth_headers,
        )

        assert response.status_code == 200

        data = response.json()

        assert data["id"] == research.id
        assert data["project_id"] == project.id
        assert data["query"] == research.query
        assert data["status"] == "pending"

    def test_get_research_with_another_users_access(
        self,
        db_session,
        client,
        another_user_headers,
        project,
    ):
        research = make_research(
            db_session,
            project.id,
        )

        response = client.get(
            f"/researches/{research.id}",
            headers=another_user_headers,
        )

        assert response.status_code == 404

    def test_get_nonexistent_research(
        self,
        client,
        auth_headers,
    ):
        response = client.get(
            "/researches/999999",
            headers=auth_headers,
        )

        assert response.status_code == 404

    def test_get_researches_by_project(
        self,
        db_session,
        client,
        auth_headers,
        project,
    ):
        first = make_research(
            db_session,
            project.id,
            query="First research",
        )

        second = make_research(
            db_session,
            project.id,
            query="Second research",
        )

        response = client.get(
            f"/researches/project/{project.id}",
            headers=auth_headers,
        )

        assert response.status_code == 200

        data = response.json()

        assert len(data) == 2
        assert {item["id"] for item in data} == {
            first.id,
            second.id,
        }

    def test_get_researches_with_another_users_access(
        self,
        db_session,
        client,
        another_user_headers,
        project,
    ):
        make_research(db_session, project.id)

        response = client.get(
            f"/researches/project/{project.id}",
            headers=another_user_headers,
        )

        assert response.status_code == 200
        assert response.json() == []

    def test_get_researches_without_results(
        self,
        client,
        auth_headers,
        project,
    ):
        response = client.get(
            f"/researches/project/{project.id}",
            headers=auth_headers,
        )

        assert response.status_code == 200
        assert response.json() == []


# ----------------------------------------------------------------------
# Update
# ----------------------------------------------------------------------


class TestResearchRouterUpdate:

    def test_update_research_result_and_status(
        self,
        db_session,
        client,
        auth_headers,
        project,
    ):
        research = make_research(
            db_session,
            project.id,
        )

        response = client.patch(
            f"/researches/{research.id}",
            headers=auth_headers,
            json={
                "result": "Arthas was the prince of Lordaeron.",
                "status": "processing",
            },
        )

        assert response.status_code == 200

        data = response.json()

        assert data["result"] == "Arthas was the prince of Lordaeron."
        assert data["status"] == "processing"

    def test_update_research_result_only(
        self,
        db_session,
        client,
        auth_headers,
        project,
    ):
        research = make_research(
            db_session,
            project.id,
            status="processing",
        )

        response = client.patch(
            f"/researches/{research.id}",
            headers=auth_headers,
            json={
                "result": "Research result",
            },
        )

        assert response.status_code == 200

        data = response.json()

        assert data["result"] == "Research result"
        assert data["status"] == "processing"

    def test_update_research_with_invalid_transition(
        self,
        db_session,
        client,
        auth_headers,
        project,
    ):
        research = make_research(
            db_session,
            project.id,
            status="completed",
        )

        response = client.patch(
            f"/researches/{research.id}",
            headers=auth_headers,
            json={
                "status": "processing",
            },
        )

        assert response.status_code == 409

    def test_update_research_with_null_status(
        self,
        db_session,
        client,
        auth_headers,
        project,
    ):
        research = make_research(
            db_session,
            project.id,
        )

        response = client.patch(
            f"/researches/{research.id}",
            headers=auth_headers,
            json={
                "status": None,
            },
        )

        assert response.status_code == 422

    def test_update_research_with_another_users_access(
        self,
        db_session,
        client,
        another_user_headers,
        project,
    ):
        research = make_research(
            db_session,
            project.id,
        )

        response = client.patch(
            f"/researches/{research.id}",
            headers=another_user_headers,
            json={
                "result": "Unauthorized update",
            },
        )

        assert response.status_code == 404

    def test_update_nonexistent_research(
        self,
        client,
        auth_headers,
    ):
        response = client.patch(
            "/researches/999999",
            headers=auth_headers,
            json={
                "result": "Unknown research",
            },
        )

        assert response.status_code == 404


# ----------------------------------------------------------------------
# Deletion
# ----------------------------------------------------------------------


class TestResearchRouterDeletion:

    def test_delete_research(
        self,
        db_session,
        client,
        auth_headers,
        project,
    ):
        research = make_research(
            db_session,
            project.id,
        )

        research_id = research.id

        response = client.delete(
            f"/researches/{research_id}",
            headers=auth_headers,
        )

        assert response.status_code == 204
        assert response.content == b""
        assert db_session.get(Research, research_id) is None

    def test_delete_research_with_another_users_access(
        self,
        db_session,
        client,
        another_user_headers,
        project,
    ):
        research = make_research(
            db_session,
            project.id,
        )

        db_session.commit()

        research_id = research.id

        response = client.delete(
            f"/researches/{research_id}",
            headers=another_user_headers,
        )

        assert response.status_code == 404
        assert db_session.get(Research, research_id) is not None

    def test_delete_nonexistent_research(
        self,
        client,
        auth_headers,
    ):
        response = client.delete(
            "/researches/999999",
            headers=auth_headers,
        )

        assert response.status_code == 404
