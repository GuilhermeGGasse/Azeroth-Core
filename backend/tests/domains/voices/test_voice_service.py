
from unittest.mock import MagicMock

import pytest

from app.domains.voice.schema import VoiceGenerationCreate
from app.domains.voice.service import (
    InvalidVoiceBlockError,
    VoiceAudioFileNotFoundError,
    VoiceAudioNotReadyError,
    VoiceBlockNotFoundError,
    VoiceGenerationCreationError,
    VoiceGenerationNotFoundError,
    VoiceScreenplayNotFoundError,
    VoiceService,
)

import json
from pathlib import Path
from zipfile import ZipFile
from io import BytesIO


# ---------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------


@pytest.fixture
def db():
    return MagicMock()


@pytest.fixture
def screenplay():
    return MagicMock(
        id=100,
        project_id=1,
        content={
            "blocks": [
                {
                    "index": 0,
                    "title": "Historical context",
                    "narration": (
                        "Theramore was established as a strategic "
                        "settlement in Kalimdor."
                    ),
                    "visual_direction": "Show Theramore on the map.",
                },
                {
                    "index": 1,
                    "title": "The destruction",
                    "narration": (
                        "The city was destroyed during the conflict "
                        "with Garrosh Hellscream."
                    ),
                    "visual_direction": "Show the destruction of Theramore.",
                },
            ]
        },
    )


@pytest.fixture
def generation():
    return MagicMock(
        id=200,
        screenplay_id=100,
        block_index=0,
        provider="qwen",
        model="Qwen3-TTS-12Hz-0.6B-CustomVoice",
        voice_id="Ryan",
        language="Portuguese",
        status="queued",
    )


@pytest.fixture
def service(db):
    service = VoiceService(db)

    service.screenplay_repository = MagicMock()
    service.voice_repository = MagicMock()

    return service


@pytest.fixture
def generation_data():
    return VoiceGenerationCreate(
        screenplay_id=100,
        block_index=0,
        provider="qwen",
        model="Qwen3-TTS-12Hz-0.6B-CustomVoice",
        voice_id="Ryan",
        language="Portuguese",
    )


# ---------------------------------------------------------------------
# Create
# ---------------------------------------------------------------------


def test_create_success(
    service,
    screenplay,
    generation,
    generation_data,
    db,
):
    service.screenplay_repository.get_by_id.return_value = screenplay
    service.voice_repository.create.return_value = generation

    result = service.create(
        data=generation_data,
        user_id=5,
    )

    assert result == generation

    service.screenplay_repository.get_by_id.assert_called_once_with(
        screenplay_id=100,
        user_id=5,
    )

    service.voice_repository.create.assert_called_once_with(
        screenplay_id=100,
        user_id=5,
        block_index=0,
        provider="qwen",
        model="Qwen3-TTS-12Hz-0.6B-CustomVoice",
        voice_id="Ryan",
        language="Portuguese",
        source_text=(
            "Theramore was established as a strategic "
            "settlement in Kalimdor."
        ),
    )

    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(generation)
    db.rollback.assert_not_called()


def test_create_rejects_missing_screenplay(
    service,
    generation_data,
    db,
):
    service.screenplay_repository.get_by_id.return_value = None

    with pytest.raises(VoiceScreenplayNotFoundError):
        service.create(
            data=generation_data,
            user_id=5,
        )

    service.voice_repository.create.assert_not_called()

    db.rollback.assert_called_once()
    db.commit.assert_not_called()


def test_create_rejects_invalid_content_structure(
    service,
    screenplay,
    generation_data,
    db,
):
    screenplay.content = "Invalid content"

    service.screenplay_repository.get_by_id.return_value = screenplay

    with pytest.raises(InvalidVoiceBlockError):
        service.create(
            data=generation_data,
            user_id=5,
        )

    service.voice_repository.create.assert_not_called()
    db.rollback.assert_called_once()


@pytest.mark.parametrize(
    "blocks",
    [
        None,
        {},
        "invalid",
    ],
)
def test_create_rejects_invalid_blocks_structure(
    service,
    screenplay,
    generation_data,
    db,
    blocks,
):
    screenplay.content = {"blocks": blocks}

    service.screenplay_repository.get_by_id.return_value = screenplay

    with pytest.raises(InvalidVoiceBlockError):
        service.create(
            data=generation_data,
            user_id=5,
        )

    service.voice_repository.create.assert_not_called()
    db.rollback.assert_called_once()


def test_create_rejects_missing_block(
    service,
    screenplay,
    generation_data,
    db,
):
    generation_data.block_index = 10

    service.screenplay_repository.get_by_id.return_value = screenplay

    with pytest.raises(VoiceBlockNotFoundError):
        service.create(
            data=generation_data,
            user_id=5,
        )

    service.voice_repository.create.assert_not_called()
    db.rollback.assert_called_once()


@pytest.mark.parametrize(
    "narration",
    [
        None,
        "",
        "   ",
        123,
    ],
)
def test_create_rejects_invalid_narration(
    service,
    screenplay,
    generation_data,
    db,
    narration,
):
    screenplay.content["blocks"][0]["narration"] = narration

    service.screenplay_repository.get_by_id.return_value = screenplay

    with pytest.raises(InvalidVoiceBlockError):
        service.create(
            data=generation_data,
            user_id=5,
        )

    service.voice_repository.create.assert_not_called()
    db.rollback.assert_called_once()


def test_create_rejects_missing_block_index(
    service,
    screenplay,
    generation_data,
    db,
):
    screenplay.content["blocks"][0].pop("index")

    service.screenplay_repository.get_by_id.return_value = screenplay

    with pytest.raises(VoiceBlockNotFoundError):
        service.create(
            data=generation_data,
            user_id=5,
        )

    service.voice_repository.create.assert_not_called()
    db.rollback.assert_called_once()


def test_create_rolls_back_when_persistence_fails(
    service,
    screenplay,
    generation_data,
    db,
):
    service.screenplay_repository.get_by_id.return_value = screenplay
    service.voice_repository.create.return_value = None

    with pytest.raises(VoiceGenerationCreationError):
        service.create(
            data=generation_data,
            user_id=5,
        )

    db.rollback.assert_called_once()
    db.commit.assert_not_called()


def test_create_rolls_back_when_repository_fails(
    service,
    screenplay,
    generation_data,
    db,
):
    service.screenplay_repository.get_by_id.return_value = screenplay

    service.voice_repository.create.side_effect = RuntimeError(
        "Database persistence failed."
    )

    with pytest.raises(RuntimeError, match="Database persistence failed."):
        service.create(
            data=generation_data,
            user_id=5,
        )

    db.rollback.assert_called_once()
    db.commit.assert_not_called()


# ---------------------------------------------------------------------
# Get by ID
# ---------------------------------------------------------------------


def test_get_by_id_success(
    service,
    generation,
):
    service.voice_repository.get_by_id.return_value = generation

    result = service.get_by_id(
        generation_id=200,
        user_id=5,
    )

    assert result == generation

    service.voice_repository.get_by_id.assert_called_once_with(
        generation_id=200,
        user_id=5,
    )


def test_get_by_id_raises_when_not_found(service):
    service.voice_repository.get_by_id.return_value = None

    with pytest.raises(VoiceGenerationNotFoundError):
        service.get_by_id(
            generation_id=200,
            user_id=5,
        )


# ---------------------------------------------------------------------
# Get by Screenplay
# ---------------------------------------------------------------------


def test_get_by_screenplay_id_success(
    service,
    screenplay,
    generation,
):
    service.screenplay_repository.get_by_id.return_value = screenplay
    service.voice_repository.get_by_screenplay_id.return_value = [
        generation
    ]

    result = service.get_by_screenplay_id(
        screenplay_id=100,
        user_id=5,
    )

    assert result == [generation]

    service.screenplay_repository.get_by_id.assert_called_once_with(
        screenplay_id=100,
        user_id=5,
    )

    service.voice_repository.get_by_screenplay_id.assert_called_once_with(
        screenplay_id=100,
        user_id=5,
    )


def test_get_by_screenplay_id_raises_when_screenplay_not_found(
    service,
):
    service.screenplay_repository.get_by_id.return_value = None

    with pytest.raises(VoiceScreenplayNotFoundError):
        service.get_by_screenplay_id(
            screenplay_id=100,
            user_id=5,
        )

    service.voice_repository.get_by_screenplay_id.assert_not_called()


# ---------------------------------------------------------------------
# Get audio path
# ---------------------------------------------------------------------


def test_get_audio_path_success(service, generation, tmp_path):
    audio_file = tmp_path / "200.wav"
    audio_file.write_bytes(b"fake wav content")

    generation.status = "completed"
    generation.audio_path = str(audio_file)
    service.voice_repository.get_by_id.return_value = generation

    result = service.get_audio_path(
        generation_id=200,
        user_id=5,
    )

    assert result == audio_file
    service.voice_repository.get_by_id.assert_called_once_with(
        generation_id=200,
        user_id=5,
    )


def test_get_audio_path_raises_when_generation_not_found(service):
    service.voice_repository.get_by_id.return_value = None

    with pytest.raises(VoiceGenerationNotFoundError):
        service.get_audio_path(
            generation_id=200,
            user_id=5,
        )


@pytest.mark.parametrize("generation_status", ["queued", "processing", "failed"])
def test_get_audio_path_rejects_generation_not_completed(
    service,
    generation,
    generation_status,
):
    generation.status = generation_status
    generation.audio_path = "storage/voice/200.wav"
    service.voice_repository.get_by_id.return_value = generation

    with pytest.raises(VoiceAudioNotReadyError):
        service.get_audio_path(
            generation_id=200,
            user_id=5,
        )


def test_get_audio_path_rejects_missing_audio_path(service, generation):
    generation.status = "completed"
    generation.audio_path = None
    service.voice_repository.get_by_id.return_value = generation

    with pytest.raises(VoiceAudioFileNotFoundError):
        service.get_audio_path(
            generation_id=200,
            user_id=5,
        )


def test_get_audio_path_rejects_nonexistent_file(
    service,
    generation,
    tmp_path,
):
    generation.status = "completed"
    generation.audio_path = str(tmp_path / "missing.wav")
    service.voice_repository.get_by_id.return_value = generation

    with pytest.raises(VoiceAudioFileNotFoundError):
        service.get_audio_path(
            generation_id=200,
            user_id=5,
        )


# ---------------------------------------------------------------------
# Export by Screenplay
# ---------------------------------------------------------------------


def test_export_by_screenplay_id_success(
    service,
    screenplay,
    generation,
    tmp_path,
):
    first_audio = tmp_path / "voice-200.wav"
    first_audio.write_bytes(b"first audio content")

    second_audio = tmp_path / "voice-201.wav"
    second_audio.write_bytes(b"second audio content")

    generation.id = 200
    generation.block_index = 0
    generation.status = "completed"
    generation.audio_path = str(first_audio)
    generation.audio_format = "wav"
    generation.sample_rate = 24000
    generation.duration = 10.5
    generation.source_text = "First narration."

    second_generation = MagicMock(
        id=201,
        screenplay_id=100,
        block_index=1,
        status="completed",
        audio_path=str(second_audio),
        audio_format="wav",
        sample_rate=24000,
        duration=12.0,
        source_text="Second narration.",
    )

    service.screenplay_repository.get_by_id.return_value = screenplay

    service.voice_repository.get_by_screenplay_id.return_value = [
        second_generation,
        generation,
    ]

    result = service.export_by_screenplay_id(
        screenplay_id=100,
        user_id=5,
    )

    assert isinstance(result, BytesIO)

    with ZipFile(result, "r") as archive:
        assert archive.namelist() == [
            "audio/block_000.wav",
            "audio/block_001.wav",
            "manifest.json",
        ]

        assert archive.read(
            "audio/block_000.wav"
        ) == b"first audio content"

        assert archive.read(
            "audio/block_001.wav"
        ) == b"second audio content"

        manifest = json.loads(
            archive.read("manifest.json")
        )

        assert manifest["screenplay_id"] == 100
        assert manifest["total_audio_files"] == 2

        assert manifest["generations"][0]["generation_id"] == 200
        assert manifest["generations"][1]["generation_id"] == 201


def test_export_by_screenplay_id_excludes_incomplete_generations(
    service,
    screenplay,
    generation,
    tmp_path,
):
    audio_file = tmp_path / "voice-200.wav"
    audio_file.write_bytes(b"completed audio")

    generation.status = "completed"
    generation.audio_path = str(audio_file)
    generation.id = 200
    generation.block_index = 0
    generation.audio_format = "wav"
    generation.sample_rate = 24000
    generation.duration = 10.5
    generation.source_text = "Completed narration."

    incomplete_generation = MagicMock(
        id=201,
        block_index=1,
        status="processing",
        audio_path=None,
    )

    service.screenplay_repository.get_by_id.return_value = screenplay

    service.voice_repository.get_by_screenplay_id.return_value = [
        generation,
        incomplete_generation,
    ]

    result = service.export_by_screenplay_id(
        screenplay_id=100,
        user_id=5,
    )

    with ZipFile(result, "r") as archive:
        assert archive.namelist() == [
            "audio/block_000.wav",
            "manifest.json",
        ]


def test_export_by_screenplay_id_rejects_empty_generations(
    service,
    screenplay,
):
    service.screenplay_repository.get_by_id.return_value = screenplay
    service.voice_repository.get_by_screenplay_id.return_value = []

    with pytest.raises(VoiceAudioNotReadyError):
        service.export_by_screenplay_id(
            screenplay_id=100,
            user_id=5,
        )


def test_export_by_screenplay_id_rejects_missing_audio_file(
    service,
    screenplay,
    generation,
    tmp_path,
):
    generation.status = "completed"
    generation.audio_path = str(tmp_path / "missing.wav")

    service.screenplay_repository.get_by_id.return_value = screenplay
    service.voice_repository.get_by_screenplay_id.return_value = [
        generation
    ]

    with pytest.raises(VoiceAudioFileNotFoundError):
        service.export_by_screenplay_id(
            screenplay_id=100,
            user_id=5,
        )

def test_export_by_screenplay_id_rejects_missing_screenplay(
    service,
):
    service.screenplay_repository.get_by_id.return_value = None

    with pytest.raises(VoiceScreenplayNotFoundError):
        service.export_by_screenplay_id(
            screenplay_id=100,
            user_id=5,
        )

    service.voice_repository.get_by_screenplay_id.assert_not_called()
