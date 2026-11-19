
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.orchestrate.voice.providers.base import (
    TTSResult,
    TTSTemporaryError,
)
from app.orchestrate.voice.voice_generator import VoiceGenerator
from app.workers import voice_maker
from app.workers.voice_maker import VoiceMaker


class FakeSession:
    """Simulated database session."""

    def __init__(self, generation=None):
        self.generation = generation
        self.claimed_generation = None
        self.committed = False
        self.rolled_back = False
        self.closed = False
        self.recovery_calls = []
        self.recovery_result = 0
        self.recovery_error = None
        self.events = []

    def get(self, model, generation_id):
        if self.generation and self.generation.id == generation_id:
            return self.generation

        return None

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True


class FakeVoiceRepository:
    """Simulated voice repository."""

    def __init__(self, db):
        self.db = db

    def claim_next_queued(self):
        self.db.events.append("claim")
        generation = self.db.claimed_generation

        if generation is not None:
            generation.status = "processing"
            generation.attempts += 1
            generation.started_at = "processing"

        return generation

    def update(self, generation, **kwargs):
        for key, value in kwargs.items():
            setattr(generation, key, value)

    def recover_stale_generations(
        self,
        *,
        timeout_seconds: int,
        max_attempts: int,
    ) -> int:
        self.db.events.append("recover")
        self.db.recovery_calls.append(
            {
                "timeout_seconds": timeout_seconds,
                "max_attempts": max_attempts,
            }
        )
        if self.db.recovery_error is not None:
            raise self.db.recovery_error
        return self.db.recovery_result


def create_generation():
    return SimpleNamespace(
        id=1,
        provider="qwen",
        model="Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice",
        voice_id="Ryan",
        language="Portuguese",
        source_text="Theramore foi uma cidade importante de Kalimdor.",
        status="queued",
        audio_path=None,
        audio_format="wav",
        sample_rate=None,
        duration=None,
        error_message=None,
        completed_at=None,
        attempts=0,
        started_at=None,
    )


@pytest.fixture
def repository_mock(monkeypatch):
    monkeypatch.setattr(
        voice_maker,
        "VoiceRepository",
        FakeVoiceRepository,
    )


def test_worker_rejects_invalid_poll_interval():
    with pytest.raises(ValueError, match="Poll interval"):
        VoiceMaker(poll_interval=0)


def test_process_next_returns_false_when_queue_is_empty(
    repository_mock,
):
    db = FakeSession()

    worker = VoiceMaker(
        session_factory=lambda: db,
        generator=Mock(spec=VoiceGenerator),
    )

    result = worker.process_next()

    assert result is False
    assert db.committed is True
    assert db.rolled_back is False
    assert db.closed is True


def test_claim_next_generation_commits_processing_status(
    repository_mock,
):
    generation = create_generation()
    db = FakeSession()
    db.claimed_generation = generation

    worker = VoiceMaker(
        session_factory=lambda: db,
    )

    task = worker._claim_next_generation()

    assert task is not None
    assert task["id"] == generation.id
    assert task["provider"] == "qwen"
    assert task["source_text"] == generation.source_text

    assert generation.status == "processing"
    assert db.committed is True
    assert db.closed is True


def test_process_next_completes_generation(
    repository_mock,
    tmp_path,
):
    generation = create_generation()

    claim_db = FakeSession()
    claim_db.claimed_generation = generation

    update_db = FakeSession(generation)

    sessions = iter([claim_db, update_db])

    generator = Mock(spec=VoiceGenerator)

    audio_path = tmp_path / "1.wav"

    generator.generate.return_value = TTSResult(
        audio_path=audio_path,
        audio_format="wav",
        sample_rate=24000,
        duration=5.0,
    )

    worker = VoiceMaker(
        session_factory=lambda: next(sessions),
        generator=generator,
        output_dir=tmp_path,
    )

    result = worker.process_next()

    assert result is True

    generator.generate.assert_called_once()

    request = generator.generate.call_args.args[0]

    assert request.text == generation.source_text
    assert request.voice_id == "Ryan"
    assert request.language == "Portuguese"
    assert request.output_path == audio_path

    assert generator.generate.call_args.kwargs == {
        "provider_name": "qwen",
    }

    assert generation.status == "completed"
    assert generation.audio_path == str(audio_path)
    assert generation.audio_format == "wav"
    assert generation.sample_rate == 24000
    assert generation.duration == 5.0
    assert generation.completed_at is not None

    assert claim_db.committed is True
    assert update_db.committed is True
    assert claim_db.closed is True
    assert update_db.closed is True


def test_process_next_marks_generation_as_failed(
    repository_mock,
    tmp_path,
):
    generation = create_generation()

    claim_db = FakeSession()
    claim_db.claimed_generation = generation

    update_db = FakeSession(generation)

    sessions = iter([claim_db, update_db])

    generator = Mock(spec=VoiceGenerator)
    generator.generate.side_effect = RuntimeError(
        "Qwen generation failed."
    )

    worker = VoiceMaker(
        session_factory=lambda: next(sessions),
        generator=generator,
        output_dir=tmp_path,
    )

    result = worker.process_next()

    assert result is True

    generator.generate.assert_called_once()

    assert generation.status == "failed"
    assert generation.error_message == "Qwen generation failed."

    assert generation.audio_path is None
    assert generation.completed_at is None

    assert claim_db.committed is True
    assert update_db.committed is True
    assert claim_db.closed is True
    assert update_db.closed is True


def test_process_next_raises_when_failure_cannot_be_persisted(
    repository_mock,
    tmp_path,
    monkeypatch,
):
    generation = create_generation()

    claim_db = FakeSession()
    claim_db.claimed_generation = generation

    update_db = FakeSession(generation)

    sessions = iter([claim_db, update_db])

    generator = Mock(spec=VoiceGenerator)
    generator.generate.side_effect = RuntimeError(
        "Qwen generation failed."
    )

    class FailingRepository(FakeVoiceRepository):
        def update(self, generation, **kwargs):
            raise RuntimeError("Database update failed.")

    monkeypatch.setattr(
        voice_maker,
        "VoiceRepository",
        FailingRepository,
    )

    worker = VoiceMaker(
        session_factory=lambda: next(sessions),
        generator=generator,
        output_dir=tmp_path,
    )

    with pytest.raises(
        RuntimeError,
        match="Database update failed.",
    ):
        worker.process_next()

    assert update_db.rolled_back is True
    assert update_db.closed is True


def test_worker_preserves_session_after_claim_error(
    repository_mock,
):
    db = FakeSession()

    class FailingRepository(FakeVoiceRepository):
        def claim_next_queued(self):
            raise RuntimeError("Database query failed.")

    # Replace the repository only for this test.
    original_repository = voice_maker.VoiceRepository

    try:
        voice_maker.VoiceRepository = FailingRepository

        worker = VoiceMaker(
            session_factory=lambda: db,
        )

        with pytest.raises(
            RuntimeError,
            match="Database query failed.",
        ):
            worker._claim_next_generation()

        assert db.rolled_back is True
        assert db.closed is True

    finally:
        voice_maker.VoiceRepository = original_repository

def test_claim_recovers_stale_generations_before_claiming(repository_mock):
    db = FakeSession()
    db.recovery_result = 2
    db.claimed_generation = create_generation()

    worker = VoiceMaker(
        session_factory=lambda: db,
        processing_timeout_seconds=600,
        max_attempts=4,
    )

    task = worker._claim_next_generation()

    assert task is not None
    assert db.events == ["recover", "claim"]
    assert db.recovery_calls == [
        {"timeout_seconds": 600, "max_attempts": 4}
    ]
    assert db.committed is True
    assert db.closed is True


def test_recovery_is_committed_when_queue_is_empty(repository_mock):
    db = FakeSession()
    db.recovery_result = 3

    worker = VoiceMaker(
        session_factory=lambda: db,
        processing_timeout_seconds=900,
        max_attempts=2,
    )

    task = worker._claim_next_generation()

    assert task is None
    assert db.recovery_calls == [
        {"timeout_seconds": 900, "max_attempts": 2}
    ]
    assert db.committed is True
    assert db.rolled_back is False
    assert db.closed is True


def test_claim_rolls_back_when_stale_recovery_fails(repository_mock):
    db = FakeSession()
    db.recovery_error = RuntimeError("Recovery failed.")

    worker = VoiceMaker(session_factory=lambda: db)

    with pytest.raises(RuntimeError, match="Recovery failed."):
        worker._claim_next_generation()

    assert db.events == ["recover"]
    assert db.committed is False
    assert db.rolled_back is True
    assert db.closed is True


@pytest.mark.parametrize(
    "kwargs",
    [
        {"processing_timeout_seconds": 0},
        {"processing_timeout_seconds": -1},
    ],
)
def test_worker_rejects_invalid_processing_timeout(kwargs):
    with pytest.raises(ValueError):
        VoiceMaker(**kwargs)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"max_attempts": 0},
        {"max_attempts": -1},
    ],
)
def test_worker_rejects_invalid_max_attempts(kwargs):
    with pytest.raises(ValueError):
        VoiceMaker(**kwargs)

def test_process_next_requeues_temporary_failure(
    repository_mock,
    tmp_path,
):
    generation = create_generation()

    claim_db = FakeSession()
    claim_db.claimed_generation = generation

    update_db = FakeSession(generation)
    sessions = iter([claim_db, update_db])

    generator = Mock(spec=VoiceGenerator)
    generator.generate.side_effect = TTSTemporaryError(
        "Temporary connection failure."
    )

    worker = VoiceMaker(
        session_factory=lambda: next(sessions),
        generator=generator,
        output_dir=tmp_path,
        max_attempts=3,
    )

    result = worker.process_next()

    assert result is True
    assert generation.status == "queued"
    assert generation.attempts == 1
    assert generation.error_message == "Temporary connection failure."
    assert generation.started_at is None

    assert claim_db.committed is True
    assert update_db.committed is True


def test_process_next_fails_after_max_attempts(
    repository_mock,
    tmp_path,
):
    generation = create_generation()
    generation.attempts = 2

    claim_db = FakeSession()
    claim_db.claimed_generation = generation

    update_db = FakeSession(generation)
    sessions = iter([claim_db, update_db])

    generator = Mock(spec=VoiceGenerator)
    generator.generate.side_effect = TTSTemporaryError(
        "Temporary generation failure."
    )

    worker = VoiceMaker(
        session_factory=lambda: next(sessions),
        generator=generator,
        output_dir=tmp_path,
        max_attempts=3,
    )

    result = worker.process_next()

    assert result is True
    assert generation.attempts == 3
    assert generation.status == "failed"
    assert generation.error_message == "Temporary generation failure."
    assert generation.started_at is None


def test_process_next_does_not_retry_permanent_failure(
    repository_mock,
    tmp_path,
):
    generation = create_generation()

    claim_db = FakeSession()
    claim_db.claimed_generation = generation

    update_db = FakeSession(generation)
    sessions = iter([claim_db, update_db])

    generator = Mock(spec=VoiceGenerator)
    generator.generate.side_effect = ValueError(
        "Invalid synthesis configuration."
    )

    worker = VoiceMaker(
        session_factory=lambda: next(sessions),
        generator=generator,
        output_dir=tmp_path,
        max_attempts=3,
    )

    result = worker.process_next()

    assert result is True
    assert generation.attempts == 1
    assert generation.status == "failed"
    assert generation.error_message == "Invalid synthesis configuration."
    assert generation.started_at is None
