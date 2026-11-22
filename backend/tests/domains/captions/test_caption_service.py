from unittest.mock import MagicMock

import pytest

from app.domains.caption.schema import CaptionGenerationCreate
from app.domains.caption.service import (
    CaptionAudioFileNotFoundError,
    CaptionGenerationCreationError,
    CaptionGenerationNotFoundError,
    CaptionService,
    CaptionVoiceGenerationNotFoundError,
    CaptionVoiceNotCompletedError,
)


# ---------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------


@pytest.fixture
def db():
    return MagicMock()


@pytest.fixture
def voice_generation(tmp_path):
    audio_file = tmp_path / "voice_200.wav"
    audio_file.write_bytes(b"fake wav content")

    return MagicMock(
        id=200,
        status="completed",
        audio_path=str(audio_file),
    )


@pytest.fixture
def caption_generation():
    return MagicMock(
        id=300,
        voice_generation_id=200,
        segments=[],
        status="queued",
        attempts=0,
    )


@pytest.fixture
def service(db):
    service = CaptionService(db)
    service.voice_repository = MagicMock()
    service.caption_repository = MagicMock()
    return service


@pytest.fixture
def generation_data():
    return CaptionGenerationCreate(voice_generation_id=200)


# ---------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------


def test_create_success(
    service,
    voice_generation,
    generation_data,
    caption_generation,
    db,
):
    service.voice_repository.get_by_id.return_value = voice_generation
    service.caption_repository.create.return_value = caption_generation

    result = service.create(data=generation_data, user_id=5)

    assert result == caption_generation

    service.voice_repository.get_by_id.assert_called_once_with(
        generation_id=200,
        user_id=5,
    )
    service.caption_repository.create.assert_called_once_with(
        voice_generation_id=200,
        user_id=5,
    )

    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(caption_generation)
    db.rollback.assert_not_called()


def test_create_rejects_missing_voice_generation(
    service,
    generation_data,
    db,
):
    service.voice_repository.get_by_id.return_value = None

    with pytest.raises(CaptionVoiceGenerationNotFoundError):
        service.create(data=generation_data, user_id=5)

    service.caption_repository.create.assert_not_called()
    db.rollback.assert_called_once()
    db.commit.assert_not_called()


@pytest.mark.parametrize("status", ["queued", "processing", "failed"])
def test_create_rejects_voice_generation_not_completed(
    service,
    voice_generation,
    generation_data,
    db,
    status,
):
    voice_generation.status = status
    service.voice_repository.get_by_id.return_value = voice_generation

    with pytest.raises(CaptionVoiceNotCompletedError):
        service.create(data=generation_data, user_id=5)

    service.caption_repository.create.assert_not_called()
    db.rollback.assert_called_once()
    db.commit.assert_not_called()


def test_create_rejects_missing_audio_path(
    service,
    voice_generation,
    generation_data,
    db,
):
    voice_generation.audio_path = None
    service.voice_repository.get_by_id.return_value = voice_generation

    with pytest.raises(CaptionAudioFileNotFoundError):
        service.create(data=generation_data, user_id=5)

    service.caption_repository.create.assert_not_called()
    db.rollback.assert_called_once()


def test_create_rejects_nonexistent_audio_file(
    service,
    voice_generation,
    generation_data,
    tmp_path,
    db,
):
    voice_generation.audio_path = str(tmp_path / "missing.wav")
    service.voice_repository.get_by_id.return_value = voice_generation

    with pytest.raises(CaptionAudioFileNotFoundError):
        service.create(data=generation_data, user_id=5)

    service.caption_repository.create.assert_not_called()
    db.rollback.assert_called_once()


def test_create_rolls_back_when_persistence_returns_none(
    service,
    voice_generation,
    generation_data,
    db,
):
    service.voice_repository.get_by_id.return_value = voice_generation
    service.caption_repository.create.return_value = None

    with pytest.raises(CaptionGenerationCreationError):
        service.create(data=generation_data, user_id=5)

    db.rollback.assert_called_once()
    db.commit.assert_not_called()


def test_create_rolls_back_when_repository_fails(
    service,
    voice_generation,
    generation_data,
    db,
):
    service.voice_repository.get_by_id.return_value = voice_generation
    service.caption_repository.create.side_effect = RuntimeError(
        "Database persistence failed."
    )

    with pytest.raises(RuntimeError, match="Database persistence failed."):
        service.create(data=generation_data, user_id=5)

    db.rollback.assert_called_once()
    db.commit.assert_not_called()


# ---------------------------------------------------------------------
# Get by ID
# ---------------------------------------------------------------------


def test_get_by_id_success(service, caption_generation):
    service.caption_repository.get_by_id.return_value = caption_generation

    result = service.get_by_id(generation_id=300, user_id=5)

    assert result == caption_generation
    service.caption_repository.get_by_id.assert_called_once_with(
        generation_id=300,
        user_id=5,
    )


def test_get_by_id_raises_when_not_found(service):
    service.caption_repository.get_by_id.return_value = None

    with pytest.raises(CaptionGenerationNotFoundError):
        service.get_by_id(generation_id=300, user_id=5)


# ---------------------------------------------------------------------
# Get by Voice Generation
# ---------------------------------------------------------------------


def test_get_by_voice_generation_id_success(
    service,
    voice_generation,
    caption_generation,
):
    service.voice_repository.get_by_id.return_value = voice_generation
    service.caption_repository.get_by_voice_generation_id.return_value = [
        caption_generation
    ]

    result = service.get_by_voice_generation_id(
        voice_generation_id=200,
        user_id=5,
    )

    assert result == [caption_generation]

    service.voice_repository.get_by_id.assert_called_once_with(
        generation_id=200,
        user_id=5,
    )
    service.caption_repository.get_by_voice_generation_id.assert_called_once_with(
        voice_generation_id=200,
        user_id=5,
    )


def test_get_by_voice_generation_id_raises_when_voice_not_found(service):
    service.voice_repository.get_by_id.return_value = None

    with pytest.raises(CaptionVoiceGenerationNotFoundError):
        service.get_by_voice_generation_id(
            voice_generation_id=200,
            user_id=5,
        )

    service.caption_repository.get_by_voice_generation_id.assert_not_called()
