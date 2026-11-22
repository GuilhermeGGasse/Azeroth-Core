
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.auth.dependencies import get_current_user
from app.database.connection import get_db
from app.domains.voice import router as voice_router
from app.domains.voice.service import (
    InvalidVoiceBlockError,
    VoiceBlockNotFoundError,
    VoiceGenerationCreationError,
    VoiceAudioFileNotFoundError,
    VoiceAudioNotReadyError,
    VoiceGenerationNotFoundError,
    VoiceScreenplayNotFoundError,
)
from io import BytesIO


# ----------------------------------------------------------------------
# Test application and fixtures
# ----------------------------------------------------------------------


@pytest.fixture
def app():
    application = FastAPI()
    application.include_router(voice_router.router)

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
        voice_router,
        "VoiceService",
        lambda db: service,
    )

    return service


@pytest.fixture
def voice_response():
    return {
        "id": 1,
        "screenplay_id": 10,
        "block_index": 0,
        "provider": "qwen",
        "model": "Qwen3-TTS-12Hz-0.6B-CustomVoice",
        "voice_id": "Ryan",
        "language": "Portuguese",
        "source_text": "The fall of Lordaeron marked a turning point.",
        "status": "queued",
        "audio_path": None,
        "audio_format": "wav",
        "sample_rate": None,
        "duration": None,
        "error_message": None,
        "created_at": datetime(
            2026, 1, 1, tzinfo=timezone.utc
        ).isoformat(),
        "completed_at": None,
    }


# ----------------------------------------------------------------------
# Generation
# ----------------------------------------------------------------------


class TestVoiceRouterGeneration:

    def test_create_voice_generation(
        self,
        client,
        mock_service,
        voice_response,
    ):
        mock_service.create.return_value = {
            **voice_response,
            "internal_data": "should_not_be_exposed",
        }

        response = client.post(
            "/voice/generate",
            json={
                "screenplay_id": 10,
                "block_index": 0,
                "provider": "qwen",
                "model": "Qwen3-TTS-12Hz-0.6B-CustomVoice",
                "voice_id": "Ryan",
                "language": "Portuguese",
            },
        )

        assert response.status_code == 201
        assert response.json()["id"] == 1
        assert response.json()["status"] == "queued"
        assert response.json()["source_text"] == (
            voice_response["source_text"]
        )
        assert "internal_data" not in response.json()

        mock_service.create.assert_called_once()

        call = mock_service.create.call_args

        assert call.kwargs["data"].screenplay_id == 10
        assert call.kwargs["data"].block_index == 0
        assert call.kwargs["data"].provider == "qwen"
        assert call.kwargs["data"].voice_id == "Ryan"
        assert call.kwargs["user_id"] == 1

    def test_create_voice_generation_with_nonexistent_screenplay(
        self,
        client,
        mock_service,
    ):
        mock_service.create.side_effect = VoiceScreenplayNotFoundError(
            "Screenplay not found."
        )

        response = client.post(
            "/voice/generate",
            json={
                "screenplay_id": 999999,
                "block_index": 0,
                "provider": "qwen",
                "model": "Qwen3-TTS-12Hz-0.6B-CustomVoice",
                "voice_id": "Ryan",
                "language":"English",
            },
        )

        assert response.status_code == 404
        assert response.json()["detail"] == "Screenplay not found."

    def test_create_voice_generation_with_nonexistent_block(
        self,
        client,
        mock_service,
    ):
        mock_service.create.side_effect = VoiceBlockNotFoundError(
            "Selected screenplay block does not exist."
        )

        response = client.post(
            "/voice/generate",
            json={
                "screenplay_id": 10,
                "block_index": 999,
                "provider": "qwen",
                "model": "Qwen3-TTS-12Hz-0.6B-CustomVoice",
                "voice_id": "Ryan",
                "language":"English",
            },
        )

        assert response.status_code == 404
        assert response.json()["detail"] == (
            "Selected screenplay block does not exist."
        )

    def test_create_voice_generation_with_invalid_block(
        self,
        client,
        mock_service,
    ):
        mock_service.create.side_effect = InvalidVoiceBlockError(
            "Selected screenplay block has invalid narration."
        )

        response = client.post(
            "/voice/generate",
            json={
                "screenplay_id": 10,
                "block_index": 0,
                "provider": "qwen",
                "model": "Qwen3-TTS-12Hz-0.6B-CustomVoice",
                "voice_id": "Ryan",
                "language":"English",
            },
        )

        assert response.status_code == 422
        assert response.json()["detail"] == (
            "Selected screenplay block has invalid narration."
        )

    def test_create_voice_generation_with_invalid_payload(
        self,
        client,
    ):
        response = client.post(
            "/voice/generate",
            json={
                "screenplay_id": 0,
                "block_index": -1,
                "provider": "qwen",
                "model": "Qwen3-TTS-12Hz-0.6B-CustomVoice",
                "voice_id": "Ryan",
            },
        )

        assert response.status_code == 422
    
    def test_create_voice_generation_without_authentication(
        self,
        app,
        client,
    ):
        app.dependency_overrides.pop(get_current_user)

        response = client.post(
            "/voice/generate",
            json={
                "screenplay_id": 10,
                "block_index": 0,
                "provider": "qwen",
                "model": "Qwen3-TTS-12Hz-0.6B-CustomVoice",
                "voice_id": "Ryan",
                "language": "Portuguese",
            },
        )

        assert response.status_code == 401

    def test_create_voice_generation_with_creation_error(
        self,
        client,
        mock_service,
    ):
        mock_service.create.side_effect = VoiceGenerationCreationError(
            "Database persistence failed."
        )

        response = client.post(
            "/voice/generate",
            json={
                "screenplay_id": 10,
                "block_index": 0,
                "provider": "qwen",
                "model": "Qwen3-TTS-12Hz-0.6B-CustomVoice",
                "voice_id": "Ryan",
                "language": "Portuguese",
            },
        )

        assert response.status_code == 500
        assert response.json()["detail"] == (
            "Failed to create voice generation."
        )


# ----------------------------------------------------------------------
# Retrieval
# ----------------------------------------------------------------------


class TestVoiceRouterRetrieval:

    def test_get_voice_generation(
        self,
        client,
        mock_service,
        voice_response,
    ):
        mock_service.get_by_id.return_value = voice_response

        response = client.get("/voice/1")

        assert response.status_code == 200
        assert response.json()["id"] == 1
        assert response.json()["screenplay_id"] == 10
        assert response.json()["status"] == "queued"

        mock_service.get_by_id.assert_called_once_with(
            generation_id=1,
            user_id=1,
        )

    def test_get_nonexistent_voice_generation(
        self,
        client,
        mock_service,
    ):
        mock_service.get_by_id.side_effect = (
            VoiceGenerationNotFoundError(
                "Voice generation not found."
            )
        )

        response = client.get("/voice/999999")

        assert response.status_code == 404
        assert response.json()["detail"] == (
            "Voice generation not found."
        )

    def test_get_voice_generations_by_screenplay(
        self,
        client,
        mock_service,
        voice_response,
    ):
        second_generation = {
            **voice_response,
            "id": 2,
            "block_index": 1,
            "source_text": "A second narration block.",
        }

        mock_service.get_by_screenplay_id.return_value = [
            voice_response,
            second_generation,
        ]

        response = client.get("/voice/screenplay/10")

        assert response.status_code == 200
        assert len(response.json()["generations"]) == 2
        assert response.json()["generations"][0]["block_index"] == 0
        assert response.json()["generations"][1]["block_index"] == 1

        mock_service.get_by_screenplay_id.assert_called_once_with(
            screenplay_id=10,
            user_id=1,
        )

    def test_get_voice_generations_by_screenplay_returns_empty_list(
        self,
        client,
        mock_service,
    ):
        mock_service.get_by_screenplay_id.return_value = []

        response = client.get("/voice/screenplay/10")

        assert response.status_code == 200
        assert response.json() == {"generations": []}

    def test_get_voice_generations_with_nonexistent_screenplay(
        self,
        client,
        mock_service,
    ):
        mock_service.get_by_screenplay_id.side_effect = (
            VoiceScreenplayNotFoundError(
                "Screenplay not found."
            )
        )

        response = client.get("/voice/screenplay/999999")

        assert response.status_code == 404
        assert response.json()["detail"] == "Screenplay not found."

    def test_get_voice_generation_audio(
        self,
        client,
        mock_service,
        tmp_path,
    ):
        audio_path = tmp_path / "voice-1.wav"
        audio_content = b"fake wav audio content"
        audio_path.write_bytes(audio_content)

        mock_service.get_audio_path.return_value = audio_path

        response = client.get("/voice/1/audio")

        assert response.status_code == 200
        assert response.content == audio_content
        assert response.headers["content-type"] == "audio/wav"
        assert "voice-1.wav" in response.headers["content-disposition"]

        mock_service.get_audio_path.assert_called_once_with(
            generation_id=1,
            user_id=1,
        )

    def test_get_voice_generation_audio_without_authentication(
        self,
        app,
        client,
        mock_service,
    ):
        app.dependency_overrides.pop(get_current_user)

        response = client.get("/voice/1/audio")

        assert response.status_code == 401
        mock_service.get_audio_path.assert_not_called()

    def test_get_voice_generation_audio_when_generation_not_found(
        self,
        client,
        mock_service,
    ):
        mock_service.get_audio_path.side_effect = (
            VoiceGenerationNotFoundError(
                "Voice generation not found."
            )
        )

        response = client.get("/voice/999999/audio")

        assert response.status_code == 404
        assert response.json()["detail"] == (
            "Voice generation not found."
        )

    def test_get_voice_generation_audio_when_not_completed(
        self,
        client,
        mock_service,
    ):
        mock_service.get_audio_path.side_effect = (
            VoiceAudioNotReadyError(
                "Voice generation is not completed."
            )
        )

        response = client.get("/voice/1/audio")

        assert response.status_code == 409
        assert response.json()["detail"] == (
            "Voice generation is not completed."
        )

    def test_get_voice_generation_audio_when_file_not_found(
        self,
        client,
        mock_service,
    ):
        mock_service.get_audio_path.side_effect = (
            VoiceAudioFileNotFoundError(
                "Generated audio file is unavailable."
            )
        )

        response = client.get("/voice/1/audio")

        assert response.status_code == 404
        assert response.json()["detail"] == (
            "Generated audio file not found."
        )

# ----------------------------------------------------------------------
# Export
# ----------------------------------------------------------------------


class TestVoiceRouterExport:

    def test_export_voice_generations_by_screenplay(
        self,
        client,
        mock_service,
    ):
        archive = BytesIO(b"fake zip archive")

        mock_service.export_by_screenplay_id.return_value = archive

        response = client.get("/voice/screenplay/10/export")

        assert response.status_code == 200
        assert response.content == b"fake zip archive"
        assert response.headers["content-type"] == "application/zip"
        assert (
            response.headers["content-disposition"]
            == 'attachment; filename="screenplay-10-voice.zip"'
        )

        mock_service.export_by_screenplay_id.assert_called_once_with(
            screenplay_id=10,
            user_id=1,
        )

    def test_export_voice_generations_without_authentication(
        self,
        app,
        client,
        mock_service,
    ):
        app.dependency_overrides.pop(get_current_user)

        response = client.get("/voice/screenplay/10/export")

        assert response.status_code == 401
        mock_service.export_by_screenplay_id.assert_not_called()

    def test_export_voice_generations_with_nonexistent_screenplay(
        self,
        client,
        mock_service,
    ):
        mock_service.export_by_screenplay_id.side_effect = (
            VoiceScreenplayNotFoundError(
                "Screenplay not found."
            )
        )

        response = client.get("/voice/screenplay/999999/export")

        assert response.status_code == 404
        assert response.json()["detail"] == "Screenplay not found."

    def test_export_voice_generations_without_completed_audio(
        self,
        client,
        mock_service,
    ):
        mock_service.export_by_screenplay_id.side_effect = (
            VoiceAudioNotReadyError(
                "No completed voice generations available for export."
            )
        )

        response = client.get("/voice/screenplay/10/export")

        assert response.status_code == 409

    def test_export_voice_generations_with_missing_audio_file(
        self,
        client,
        mock_service,
    ):
        mock_service.export_by_screenplay_id.side_effect = (
            VoiceAudioFileNotFoundError(
                "Audio file unavailable."
            )
        )

        response = client.get("/voice/screenplay/10/export")

        assert response.status_code == 404
        assert response.json()["detail"] == "Audio file unavailable."
