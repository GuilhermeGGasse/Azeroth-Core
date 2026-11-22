"""Tests for the CaptionMaker background worker."""

from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from app.orchestrate.caption.caption_generator import CaptionGenerator
from app.workers import caption_maker
from app.workers.caption_maker import CaptionMaker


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


class FakeCaptionRepository:
    """Simulated caption repository."""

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
            if value is not None:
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


def create_generation(audio_path="storage/voice/1.wav"):
    return SimpleNamespace(
        id=1,
        voice_generation_id=10,
        voice_generation=SimpleNamespace(audio_path=audio_path),
        segments=[],
        status="queued",
        error_message=None,
        completed_at=None,
        attempts=0,
        started_at=None,
    )


@pytest.fixture
def repository_mock(monkeypatch):
    monkeypatch.setattr(
        caption_maker,
        "CaptionRepository",
        FakeCaptionRepository,
    )


def test_worker_rejects_invalid_poll_interval():
    with pytest.raises(ValueError, match="Poll interval"):
        CaptionMaker(poll_interval=0)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"processing_timeout_seconds": 0},
        {"processing_timeout_seconds": -1},
    ],
)
def test_worker_rejects_invalid_processing_timeout(kwargs):
    with pytest.raises(ValueError, match="Processing timeout"):
        CaptionMaker(**kwargs)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"max_attempts": 0},
        {"max_attempts": -1},
    ],
)
def test_worker_rejects_invalid_max_attempts(kwargs):
    with pytest.raises(ValueError, match="Maximum attempts"):
        CaptionMaker(**kwargs)


def test_process_next_returns_false_when_queue_is_empty(repository_mock):
    db = FakeSession()
    worker = CaptionMaker(
        session_factory=lambda: db,
        generator=Mock(spec=CaptionGenerator),
    )

    result = worker.process_next()

    assert result is False
    assert db.committed is True
    assert db.rolled_back is False
    assert db.closed is True


def test_claim_next_generation_commits_processing_status(repository_mock):
    generation = create_generation()
    db = FakeSession()
    db.claimed_generation = generation

    worker = CaptionMaker(session_factory=lambda: db)
    task = worker._claim_next_generation()

    assert task == {
        "id": generation.id,
        "audio_path": generation.voice_generation.audio_path,
    }
    assert generation.status == "processing"
    assert generation.attempts == 1
    assert db.committed is True
    assert db.closed is True


def test_claim_recovers_stale_generations_before_claiming(repository_mock):
    db = FakeSession()
    db.recovery_result = 2
    db.claimed_generation = create_generation()

    worker = CaptionMaker(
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

    worker = CaptionMaker(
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


def test_claim_rolls_back_when_recovery_fails(repository_mock):
    db = FakeSession()
    db.recovery_error = RuntimeError("Recovery failed.")

    worker = CaptionMaker(session_factory=lambda: db)

    with pytest.raises(RuntimeError, match="Recovery failed."):
        worker._claim_next_generation()

    assert db.events == ["recover"]
    assert db.committed is False
    assert db.rolled_back is True
    assert db.closed is True


def test_process_next_completes_generation(repository_mock, tmp_path):
    audio_path = tmp_path / "voice.wav"
    audio_path.touch()
    generation = create_generation(str(audio_path))

    claim_db = FakeSession()
    claim_db.claimed_generation = generation
    update_db = FakeSession(generation)
    sessions = iter([claim_db, update_db])

    segments = [
        {"index": 0, "text": "Hello world.", "start": 0.0, "end": 1.25}
    ]
    generator = Mock(spec=CaptionGenerator)
    generator.generate.return_value = segments

    worker = CaptionMaker(
        session_factory=lambda: next(sessions),
        generator=generator,
        language="en",
    )

    result = worker.process_next()

    assert result is True
    generator.generate.assert_called_once_with(
        audio_path=Path(audio_path),
        language="en",
    )

    assert generation.status == "completed"
    assert generation.segments == segments
    assert generation.completed_at is not None

    assert claim_db.committed is True
    assert update_db.committed is True
    assert claim_db.closed is True
    assert update_db.closed is True


def test_process_next_uses_automatic_language_detection(repository_mock, tmp_path):
    audio_path = tmp_path / "voice.wav"
    audio_path.touch()
    generation = create_generation(str(audio_path))

    claim_db = FakeSession()
    claim_db.claimed_generation = generation
    update_db = FakeSession(generation)
    sessions = iter([claim_db, update_db])

    generator = Mock(spec=CaptionGenerator)
    generator.generate.return_value = []

    worker = CaptionMaker(
        session_factory=lambda: next(sessions),
        generator=generator,
    )

    assert worker.process_next() is True
    generator.generate.assert_called_once_with(
        audio_path=Path(audio_path),
        language=None,
    )


def test_process_next_marks_generation_as_failed(repository_mock, tmp_path):
    generation = create_generation(str(tmp_path / "voice.wav"))
    claim_db = FakeSession()
    claim_db.claimed_generation = generation
    update_db = FakeSession(generation)
    sessions = iter([claim_db, update_db])

    generator = Mock(spec=CaptionGenerator)
    generator.generate.side_effect = RuntimeError("Transcription failed.")

    worker = CaptionMaker(
        session_factory=lambda: next(sessions),
        generator=generator,
        max_attempts=1,
    )

    result = worker.process_next()

    assert result is True
    assert generation.status == "failed"
    assert generation.error_message == "Transcription failed."
    assert generation.segments == []
    assert claim_db.committed is True
    assert update_db.committed is True
    assert update_db.closed is True


def test_process_next_requeues_failure_when_attempts_remain(repository_mock):
    generation = create_generation()
    claim_db = FakeSession()
    claim_db.claimed_generation = generation
    update_db = FakeSession(generation)
    sessions = iter([claim_db, update_db])

    generator = Mock(spec=CaptionGenerator)
    generator.generate.side_effect = RuntimeError("Temporary transcription error.")

    worker = CaptionMaker(
        session_factory=lambda: next(sessions),
        generator=generator,
        max_attempts=3,
    )

    assert worker.process_next() is True
    assert generation.attempts == 1
    assert generation.status == "queued"
    assert generation.error_message == "Temporary transcription error."
    assert generation.started_at is None
    assert update_db.committed is True


def test_process_next_fails_after_max_attempts(repository_mock):
    generation = create_generation()
    generation.attempts = 2

    claim_db = FakeSession()
    claim_db.claimed_generation = generation
    update_db = FakeSession(generation)
    sessions = iter([claim_db, update_db])

    generator = Mock(spec=CaptionGenerator)
    generator.generate.side_effect = RuntimeError("Transcription failed.")

    worker = CaptionMaker(
        session_factory=lambda: next(sessions),
        generator=generator,
        max_attempts=3,
    )

    assert worker.process_next() is True
    assert generation.attempts == 3
    assert generation.status == "failed"
    assert generation.error_message == "Transcription failed."


def test_process_next_fails_when_audio_path_is_missing(repository_mock):
    generation = create_generation(audio_path=None)
    claim_db = FakeSession()
    claim_db.claimed_generation = generation
    update_db = FakeSession(generation)
    sessions = iter([claim_db, update_db])

    generator = Mock(spec=CaptionGenerator)

    worker = CaptionMaker(
        session_factory=lambda: next(sessions),
        generator=generator,
        max_attempts=1,
    )

    assert worker.process_next() is True
    generator.generate.assert_not_called()
    assert generation.status == "failed"
    assert "Audio path is missing" in generation.error_message


def test_process_next_raises_when_failure_cannot_be_persisted(
    repository_mock,
    monkeypatch,
):
    generation = create_generation()
    claim_db = FakeSession()
    claim_db.claimed_generation = generation
    update_db = FakeSession(generation)
    sessions = iter([claim_db, update_db])

    generator = Mock(spec=CaptionGenerator)
    generator.generate.side_effect = RuntimeError("Transcription failed.")

    class FailingRepository(FakeCaptionRepository):
        def update(self, generation, **kwargs):
            raise RuntimeError("Database update failed.")

    monkeypatch.setattr(
        caption_maker,
        "CaptionRepository",
        FailingRepository,
    )

    worker = CaptionMaker(
        session_factory=lambda: next(sessions),
        generator=generator,
    )

    with pytest.raises(RuntimeError, match="Database update failed."):
        worker.process_next()

    assert update_db.rolled_back is True
    assert update_db.closed is True


def test_worker_rolls_back_and_closes_session_after_claim_error(
    repository_mock,
    monkeypatch,
):
    db = FakeSession()

    class FailingRepository(FakeCaptionRepository):
        def claim_next_queued(self):
            raise RuntimeError("Database query failed.")

    monkeypatch.setattr(
        caption_maker,
        "CaptionRepository",
        FailingRepository,
    )

    worker = CaptionMaker(session_factory=lambda: db)

    with pytest.raises(RuntimeError, match="Database query failed."):
        worker._claim_next_generation()

    assert db.rolled_back is True
    assert db.closed is True
