from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.auth.dependencies import get_current_user
from app.database.connection import get_db
from app.domains.caption import router as caption_router
from app.domains.caption.service import (
    CaptionAudioFileNotFoundError,
    CaptionGenerationCreationError,
    CaptionGenerationNotFoundError,
    CaptionVoiceGenerationNotFoundError,
    CaptionVoiceNotCompletedError,
)


# ----------------------------------------------------------------------
# Test application and fixtures
# ----------------------------------------------------------------------


@pytest.fixture
def app():
    application = FastAPI()
    application.include_router(caption_router.router)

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

    monkeypatch.setattr(
        caption_router,
        "CaptionService",
        lambda db: service,
    )

    return service


@pytest.fixture
def caption_response():
    return {
        "id": 1,
        "voice_generation_id": 10,
        "segments": [
            {
                "index": 0,
                "text": "The fall of Lordaeron.",
                "start": 0.0,
                "end": 2.5,
            },
            {
                "index": 1,
                "text": "Marked a turning point.",
                "start": 2.5,
                "end": 5.0,
            },
        ],
        "status": "queued",
        "attempts": 0,
        "started_at": None,
        "error_message": None,
        "created_at": datetime(
            2026, 1, 1, tzinfo=timezone.utc
        ).isoformat(),
        "completed_at": None,
    }


# ----------------------------------------------------------------------
# Generation
# ----------------------------------------------------------------------


class TestCaptionRouterGeneration:

    def test_create_caption_generation(
        self,
        client,
        mock_service,
        caption_response,
    ):
        mock_service.create.return_value = {
            **caption_response,
            "internal_data": "should_not_be_exposed",
        }

        response = client.post(
            "/caption/generate",
            json={"voice_generation_id": 10},
        )

        assert response.status_code == 201
        assert response.json()["id"] == 1
        assert response.json()["voice_generation_id"] == 10
        assert response.json()["status"] == "queued"
        assert len(response.json()["segments"]) == 2
        assert "internal_data" not in response.json()

        mock_service.create.assert_called_once()

        call = mock_service.create.call_args
        assert call.kwargs["data"].voice_generation_id == 10
        assert call.kwargs["user_id"] == 1

    def test_create_caption_generation_with_nonexistent_voice_generation(
        self,
        client,
        mock_service,
    ):
        mock_service.create.side_effect = (
            CaptionVoiceGenerationNotFoundError(
                "Voice generation not found."
            )
        )

        response = client.post(
            "/caption/generate",
            json={"voice_generation_id": 999999},
        )

        assert response.status_code == 404
        assert response.json()["detail"] == "Voice generation not found."

    def test_create_caption_generation_when_voice_is_not_completed(
        self,
        client,
        mock_service,
    ):
        mock_service.create.side_effect = CaptionVoiceNotCompletedError(
            "Voice generation is not completed."
        )

        response = client.post(
            "/caption/generate",
            json={"voice_generation_id": 10},
        )

        assert response.status_code == 409
        assert response.json()["detail"] == (
            "Voice generation is not completed."
        )

    def test_create_caption_generation_when_audio_file_is_not_found(
        self,
        client,
        mock_service,
    ):
        mock_service.create.side_effect = CaptionAudioFileNotFoundError(
            "Generated audio file is unavailable."
        )

        response = client.post(
            "/caption/generate",
            json={"voice_generation_id": 10},
        )

        assert response.status_code == 404
        assert response.json()["detail"] == (
            "Generated audio file not found."
        )

    def test_create_caption_generation_with_invalid_payload(
        self,
        client,
    ):
        response = client.post(
            "/caption/generate",
            json={"voice_generation_id": 0},
        )

        assert response.status_code == 422

    def test_create_caption_generation_without_authentication(
        self,
        app,
        client,
    ):
        app.dependency_overrides.pop(get_current_user)

        response = client.post(
            "/caption/generate",
            json={"voice_generation_id": 10},
        )

        assert response.status_code == 401

    def test_create_caption_generation_with_creation_error(
        self,
        client,
        mock_service,
    ):
        mock_service.create.side_effect = CaptionGenerationCreationError(
            "Database persistence failed."
        )

        response = client.post(
            "/caption/generate",
            json={"voice_generation_id": 10},
        )

        assert response.status_code == 500
        assert response.json()["detail"] == (
            "Failed to create caption generation."
        )


# ----------------------------------------------------------------------
# Retrieval
# ----------------------------------------------------------------------


class TestCaptionRouterRetrieval:

    def test_get_caption_generation(
        self,
        client,
        mock_service,
        caption_response,
    ):
        mock_service.get_by_id.return_value = caption_response

        response = client.get("/caption/1")

        assert response.status_code == 200
        assert response.json()["id"] == 1
        assert response.json()["voice_generation_id"] == 10
        assert response.json()["status"] == "queued"
        assert len(response.json()["segments"]) == 2

        mock_service.get_by_id.assert_called_once_with(
            generation_id=1,
            user_id=1,
        )

    def test_get_nonexistent_caption_generation(
        self,
        client,
        mock_service,
    ):
        mock_service.get_by_id.side_effect = (
            CaptionGenerationNotFoundError(
                "Caption generation not found."
            )
        )

        response = client.get("/caption/999999")

        assert response.status_code == 404
        assert response.json()["detail"] == (
            "Caption generation not found."
        )

    def test_get_caption_generations_by_voice(
        self,
        client,
        mock_service,
        caption_response,
    ):
        second_generation = {
            **caption_response,
            "id": 2,
            "segments": [
                {
                    "index": 0,
                    "text": "A second caption segment.",
                    "start": 0.0,
                    "end": 3.0,
                },
            ],
        }

        mock_service.get_by_voice_generation_id.return_value = [
            caption_response,
            second_generation,
        ]

        response = client.get("/caption/voice/10")

        assert response.status_code == 200
        assert len(response.json()["generations"]) == 2
        assert response.json()["generations"][0]["id"] == 1
        assert response.json()["generations"][1]["id"] == 2

        mock_service.get_by_voice_generation_id.assert_called_once_with(
            voice_generation_id=10,
            user_id=1,
        )

    def test_get_caption_generations_by_voice_returns_empty_list(
        self,
        client,
        mock_service,
    ):
        mock_service.get_by_voice_generation_id.return_value = []

        response = client.get("/caption/voice/10")

        assert response.status_code == 200
        assert response.json() == {"generations": []}

    def test_get_caption_generations_with_nonexistent_voice_generation(
        self,
        client,
        mock_service,
    ):
        mock_service.get_by_voice_generation_id.side_effect = (
            CaptionVoiceGenerationNotFoundError(
                "Voice generation not found."
            )
        )

        response = client.get("/caption/voice/999999")

        assert response.status_code == 404
        assert response.json()["detail"] == "Voice generation not found."

    def test_get_caption_generation_without_authentication(
        self,
        app,
        client,
        mock_service,
    ):
        app.dependency_overrides.pop(get_current_user)

        response = client.get("/caption/1")

        assert response.status_code == 401
        mock_service.get_by_id.assert_not_called()
