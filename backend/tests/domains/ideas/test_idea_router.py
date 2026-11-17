
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.auth.dependencies import get_current_user
from app.database.connection import get_db
from app.domains.ideas import router as idea_router
from app.domains.ideas.service import (
    IdeaNotFoundError,
    ProjectNotFoundError,
    ResearchNotCompletedError,
    ResearchNotFoundError,
)


# ----------------------------------------------------------------------
# Test application and fixtures
# ----------------------------------------------------------------------


@pytest.fixture
def app():
    application = FastAPI()
    application.include_router(idea_router.router)

    application.dependency_overrides[get_db] = lambda: None
    application.dependency_overrides[get_current_user] = (
        lambda: SimpleNamespace(id=1)
    )

    yield application

    application.dependency_overrides.clear()


@pytest.fixture
def client(app):
    return TestClient(app)


@pytest.fixture
def mock_service(monkeypatch):
    service = MagicMock()
    service.generate = AsyncMock()

    monkeypatch.setattr(
        idea_router,
        "IdeaService",
        lambda db: service,
    )

    return service


@pytest.fixture
def idea_response():
    return {
        "id": 1,
        "project_id": 10,
        "research_id": None,
        "title": "The Fall of Lordaeron",
        "description": "An explanatory video about the fall of Lordaeron.",
        "duration_minutes": 30,
        "editorial_rationale": "A relevant historical topic.",
        "sections": [
            {
                "title": "Introduction",
                "summary": "Introduces the historical context of Lordaeron.",
            },
            {
                "title": "The Fall of Lordaeron",
                "summary": "Explains the events that led to the kingdom's fall.",
            },
            {
                "title": "Conclusion",
                "summary": "Summarizes the historical consequences.",
            },
        ],
        "generation_source": "project_based",
        "status": "generated",
        "created_at": datetime(
            2026, 1, 1, tzinfo=timezone.utc
        ).isoformat(),
        "updated_at": datetime(
            2026, 1, 1, tzinfo=timezone.utc
        ).isoformat(),
    }


# ----------------------------------------------------------------------
# Generation
# ----------------------------------------------------------------------


class TestIdeaRouterGeneration:

    def test_generate_idea(self, client, mock_service, idea_response):
        mock_service.generate.return_value = idea_response

        response = client.post(
            "/ideas/generate",
            json={
                "project_id": 10,
                "generation_prompt": "Focus on historical context.",
            },
        )

        assert response.status_code == 201
        assert response.json()["id"] == idea_response["id"]
        assert response.json()["title"] == idea_response["title"]

        mock_service.generate.assert_awaited_once()

        call = mock_service.generate.await_args
        assert call.kwargs["data"].project_id == 10
        assert call.kwargs["data"].generation_prompt == (
            "Focus on historical context."
        )
        assert call.kwargs["user_id"] == 1
        assert response.json()["sections"] == idea_response["sections"]

    def test_generate_idea_with_research(
        self,
        client,
        mock_service,
        idea_response,
    ):
        idea_response["research_id"] = 20
        idea_response["generation_source"] = "research_based"

        mock_service.generate.return_value = idea_response

        response = client.post(
            "/ideas/generate",
            json={
                "project_id": 10,
                "research_id": 20,
            },
        )

        assert response.status_code == 201
        assert response.json()["research_id"] == 20
        assert response.json()["generation_source"] == "research_based"

    def test_generate_idea_with_nonexistent_project(
        self,
        client,
        mock_service,
    ):
        mock_service.generate.side_effect = ProjectNotFoundError(
            "Project not found."
        )

        response = client.post(
            "/ideas/generate",
            json={"project_id": 999999},
        )

        assert response.status_code == 404
        assert response.json()["detail"] == "Project not found."

    def test_generate_idea_with_nonexistent_research(
        self,
        client,
        mock_service,
    ):
        mock_service.generate.side_effect = ResearchNotFoundError(
            "Research not found."
        )

        response = client.post(
            "/ideas/generate",
            json={
                "project_id": 10,
                "research_id": 999999,
            },
        )

        assert response.status_code == 404
        assert response.json()["detail"] == "Research not found."

    def test_generate_idea_with_incomplete_research(
        self,
        client,
        mock_service,
    ):
        mock_service.generate.side_effect = ResearchNotCompletedError(
            "Research must be completed."
        )

        response = client.post(
            "/ideas/generate",
            json={
                "project_id": 10,
                "research_id": 20,
            },
        )

        assert response.status_code == 409
        assert response.json()["detail"] == (
            "Research must be completed."
        )

    def test_generate_idea_with_invalid_payload(self, client):
        response = client.post(
            "/ideas/generate",
            json={"project_id": 0},
        )

        assert response.status_code == 422


# ----------------------------------------------------------------------
# Retrieval
# ----------------------------------------------------------------------


class TestIdeaRouterRetrieval:

    def test_get_idea(
        self,
        client,
        mock_service,
        idea_response,
    ):
        mock_service.get_by_id.return_value = idea_response

        response = client.get("/ideas/1")

        assert response.status_code == 200
        assert response.json()["id"] == 1
        assert response.json()["title"] == idea_response["title"]
        assert response.json()["sections"] == idea_response["sections"]

        mock_service.get_by_id.assert_called_once_with(
            idea_id=1,
            user_id=1,
        )

    def test_get_nonexistent_idea(self, client, mock_service):
        mock_service.get_by_id.side_effect = IdeaNotFoundError(
            "Idea not found."
        )

        response = client.get("/ideas/999999")

        assert response.status_code == 404
        assert response.json()["detail"] == "Idea not found."

    def test_get_ideas_by_project(
        self,
        client,
        mock_service,
        idea_response,
    ):
        mock_service.get_by_project_id.return_value = [
            idea_response
        ]

        response = client.get("/projects/10/ideas")

        assert response.status_code == 200
        assert len(response.json()) == 1
        assert response.json()[0]["project_id"] == 10
        assert response.json()[0]["sections"] == idea_response["sections"]

        mock_service.get_by_project_id.assert_called_once_with(
            project_id=10,
            user_id=1,
        )

    def test_get_ideas_by_project_returns_empty_list(
        self,
        client,
        mock_service,
    ):
        mock_service.get_by_project_id.return_value = []

        response = client.get("/projects/10/ideas")

        assert response.status_code == 200
        assert response.json() == []


# ----------------------------------------------------------------------
# Update
# ----------------------------------------------------------------------


class TestIdeaRouterUpdate:

    def test_update_idea(
        self,
        client,
        mock_service,
        idea_response,
    ):
        updated_idea = {
            **idea_response,
            "title": "The Fall of Lordaeron: A Deeper Analysis",
            "duration_minutes": 10,
            "status": "saved",
        }

        mock_service.update.return_value = updated_idea

        response = client.patch(
            "/ideas/1",
            json={
                "title": updated_idea["title"],
                "duration_minutes": 10,
                "status": "saved",
            },
        )

        assert response.status_code == 200
        assert response.json()["title"] == updated_idea["title"]
        assert response.json()["duration_minutes"] == 10
        assert response.json()["status"] == "saved"

        mock_service.update.assert_called_once()

        call = mock_service.update.call_args
        assert call.kwargs["idea_id"] == 1
        assert call.kwargs["user_id"] == 1
        assert call.kwargs["data"].duration_minutes == 10

    def test_update_nonexistent_idea(self, client, mock_service):
        mock_service.update.side_effect = IdeaNotFoundError(
            "Idea not found."
        )

        response = client.patch(
            "/ideas/999999",
            json={"title": "Updated title"},
        )

        assert response.status_code == 404
        assert response.json()["detail"] == "Idea not found."

    def test_update_idea_with_empty_payload(self, client):
        response = client.patch(
            "/ideas/1",
            json={},
        )

        assert response.status_code == 422

    def test_update_idea_with_null_field(self, client):
        response = client.patch(
            "/ideas/1",
            json={"title": None},
        )

        assert response.status_code == 422

    def test_update_idea_with_invalid_duration(self, client):
        response = client.patch(
            "/ideas/1",
            json={"duration_minutes": 20},
        )

        assert response.status_code == 422


# ----------------------------------------------------------------------
# Deletion
# ----------------------------------------------------------------------


class TestIdeaRouterDeletion:

    def test_delete_idea(
        self,
        client,
        mock_service,
    ):
        response = client.delete("/ideas/1")

        assert response.status_code == 204
        assert response.content == b""

        mock_service.delete.assert_called_once_with(
            idea_id=1,
            user_id=1,
        )

    def test_delete_nonexistent_idea(
        self,
        client,
        mock_service,
    ):
        mock_service.delete.side_effect = IdeaNotFoundError(
            "Idea not found."
        )

        response = client.delete("/ideas/999999")

        assert response.status_code == 404
        assert response.json()["detail"] == "Idea not found."
