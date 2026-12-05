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
    CaptionScreenplayNotFoundError,
    CaptionExportNotReadyError,
)

import json
from datetime import datetime, timezone
from io import BytesIO
from types import SimpleNamespace
from zipfile import ZipFile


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
def generation_data():
    return CaptionGenerationCreate(voice_generation_id=200)


@pytest.fixture
def service(db):
    service = CaptionService(db)
    service.voice_repository = MagicMock()
    service.caption_repository = MagicMock()
    service.screenplay_repository = MagicMock()
    return service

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


# ---------------------------------------------------------------------
# SRT Formatting
# ---------------------------------------------------------------------


def test_format_srt_timestamp(service):
    assert service._format_srt_timestamp(0) == "00:00:00,000"
    assert service._format_srt_timestamp(65.125) == "00:01:05,125"
    assert service._format_srt_timestamp(3661.5) == "01:01:01,500"


def test_segments_to_srt(service):
    segments = [
        {"index": 0, "text": "Hello world.", "start": 0.0, "end": 1.25},
        {"index": 1, "text": "Welcome back.", "start": 1.5, "end": 3.0},
    ]

    result = service._segments_to_srt(segments)

    assert result == (
        "1\n"
        "00:00:00,000 --> 00:00:01,250\n"
        "Hello world.\n\n"
        "2\n"
        "00:00:01,500 --> 00:00:03,000\n"
        "Welcome back.\n"
    )


def test_segments_to_srt_ignores_invalid_segments(service):
    segments = [
        {"text": "Valid.", "start": 0.0, "end": 1.0},
        {"text": "", "start": 1.0, "end": 2.0},
        {"text": "Invalid time.", "start": 2.0, "end": 1.0},
        {"text": "Missing end.", "start": 3.0},
        "invalid segment",
    ]

    result = service._segments_to_srt(segments)

    assert result == (
        "1\n"
        "00:00:00,000 --> 00:00:01,000\n"
        "Valid.\n"
    )


# ---------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------


def make_export_caption(
    caption_id,
    segments,
    created_at=None,
    status="completed",
):
    return SimpleNamespace(
        id=caption_id,
        segments=segments,
        status=status,
        created_at=created_at or datetime.now(timezone.utc),
    )


def make_export_voice(
    voice_id,
    block_index,
    captions,
    created_at=None,
):
    return SimpleNamespace(
        id=voice_id,
        block_index=block_index,
        caption_generations=captions,
        created_at=created_at or datetime.now(timezone.utc),
    )


def test_export_rejects_nonexistent_screenplay(service):
    service.screenplay_repository.get_by_id.return_value = None

    with pytest.raises(CaptionScreenplayNotFoundError):
        service.export_by_screenplay_id(
            screenplay_id=358,
            user_id=5,
        )

    service.caption_repository.get_completed_voices_by_screenplay_id.assert_not_called()


def test_export_rejects_when_no_captions_are_available(service):
    service.screenplay_repository.get_by_id.return_value = MagicMock()
    service.caption_repository.get_completed_voices_by_screenplay_id.return_value = []

    with pytest.raises(CaptionExportNotReadyError):
        service.export_by_screenplay_id(
            screenplay_id=358,
            user_id=5,
        )


def test_export_creates_zip_with_srt_and_manifest(service):
    service.screenplay_repository.get_by_id.return_value = MagicMock()

    caption = make_export_caption(
        caption_id=300,
        segments=[
            {"text": "First sentence.", "start": 0.0, "end": 1.0},
            {"text": "Second sentence.", "start": 1.2, "end": 2.5},
        ],
    )

    voice = make_export_voice(
        voice_id=200,
        block_index=0,
        captions=[caption],
    )

    service.caption_repository.get_completed_voices_by_screenplay_id.return_value = [
        voice
    ]

    result = service.export_by_screenplay_id(
        screenplay_id=358,
        user_id=5,
    )

    assert isinstance(result, BytesIO)

    with ZipFile(result) as archive:
        assert archive.namelist() == [
            "captions/block_000.srt",
            "manifest.json",
        ]

        srt_content = archive.read(
            "captions/block_000.srt"
        ).decode("utf-8")

        manifest = json.loads(
            archive.read("manifest.json").decode("utf-8")
        )

    assert "First sentence." in srt_content
    assert "Second sentence." in srt_content

    assert manifest["screenplay_id"] == 358
    assert manifest["total_caption_files"] == 1
    assert manifest["captions"] == [
        {
            "caption_generation_id": 300,
            "voice_generation_id": 200,
            "block_index": 0,
            "filename": "block_000.srt",
            "total_segments": 2,
        }
    ]


def test_export_uses_latest_voice_and_latest_caption(service):
    service.screenplay_repository.get_by_id.return_value = MagicMock()

    old_caption = make_export_caption(
        300,
        [{"text": "Old caption.", "start": 0.0, "end": 1.0}],
        datetime(2026, 1, 1, tzinfo=timezone.utc),
    )

    latest_caption = make_export_caption(
        301,
        [{"text": "Latest caption.", "start": 0.0, "end": 1.0}],
        datetime(2026, 2, 1, tzinfo=timezone.utc),
    )

    old_voice = make_export_voice(
        200,
        0,
        [old_caption],
        datetime(2026, 1, 1, tzinfo=timezone.utc),
    )

    latest_voice = make_export_voice(
        201,
        0,
        [old_caption, latest_caption],
        datetime(2026, 2, 1, tzinfo=timezone.utc),
    )

    service.caption_repository.get_completed_voices_by_screenplay_id.return_value = [
        latest_voice,
        old_voice,
    ]

    result = service.export_by_screenplay_id(358, 5)

    with ZipFile(result) as archive:
        srt_content = archive.read(
            "captions/block_000.srt"
        ).decode("utf-8")

        manifest = json.loads(
            archive.read("manifest.json").decode("utf-8")
        )

    assert "Latest caption." in srt_content
    assert "Old caption." not in srt_content

    assert manifest["captions"][0]["voice_generation_id"] == 201
    assert manifest["captions"][0]["caption_generation_id"] == 301


def test_export_does_not_fallback_to_older_voice(service):
    service.screenplay_repository.get_by_id.return_value = MagicMock()

    old_caption = make_export_caption(
        300,
        [{"text": "Old voice caption.", "start": 0.0, "end": 1.0}],
    )

    latest_voice_caption = make_export_caption(
        301,
        [{"text": "Processing caption.", "start": 0.0, "end": 1.0}],
        status="processing",
    )

    old_voice = make_export_voice(200, 0, [old_caption])
    latest_voice = make_export_voice(201, 0, [latest_voice_caption])

    service.caption_repository.get_completed_voices_by_screenplay_id.return_value = [
        latest_voice,
        old_voice,
    ]

    with pytest.raises(CaptionExportNotReadyError):
        service.export_by_screenplay_id(358, 5)
