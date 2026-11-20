
import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest

from app.domains.researches.research import Research
from app.workers import research_worker
from app.workers.research_worker import (
    NO_KNOWLEDGE_MESSAGE,
    ResearchWorker,
)


class FakeSession:
    """Simulated database session."""

    def __init__(self, research=None, claimed_research=None):
        self.research = research
        self.claimed_research = claimed_research
        self.committed = False
        self.rolled_back = False
        self.closed = False

    def get(self, model, research_id):
        if self.research and self.research.id == research_id:
            return self.research
        return None

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True


class FakeResearchRepository:
    """Simulated research repository."""

    def __init__(self, db):
        self.db = db

    def recover_stale_researches(
        self,
        *,
        timeout_seconds,
        max_attempts,
    ):
        return 0

    def claim_next_pending(self):
        research = self.db.claimed_research

        if research is not None:
            research.status = "processing"
            research.attempts += 1
            research.started_at = datetime.now(timezone.utc)

        return research


def create_research():
    return SimpleNamespace(
        id=1,
        query="What happened to Theramore?",
        result=None,
        status="pending",
        attempts=0,
        started_at=None,
        completed_at=None,
        error_message=None,
    )


class FakeRAGService:
    """Simulated asynchronous RAG service."""

    def __init__(
        self,
        *,
        session,
        min_similarity,
        model,
    ):
        self.session = session
        self.min_similarity = min_similarity
        self.model = model
        self.closed = False

    async def answer_with_diagnostics(self, query):
        return (
            "Theramore was destroyed during the conflict in Kalimdor.",
            [SimpleNamespace(content="Retrieved knowledge")],
        )

    async def close(self):
        self.closed = True


@pytest.fixture
def repository_mock(monkeypatch):
    monkeypatch.setattr(
        research_worker,
        "ResearchRepository",
        FakeResearchRepository,
    )


@pytest.fixture
def rag_mock(monkeypatch):
    monkeypatch.setattr(
        research_worker,
        "RAGService",
        FakeRAGService,
    )


def test_worker_rejects_invalid_poll_interval():
    with pytest.raises(ValueError, match="Poll interval"):
        ResearchWorker(poll_interval=0)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"processing_timeout_seconds": 0},
        {"processing_timeout_seconds": -1},
    ],
)
def test_worker_rejects_invalid_processing_timeout(kwargs):
    with pytest.raises(ValueError):
        ResearchWorker(**kwargs)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"max_attempts": 0},
        {"max_attempts": -1},
    ],
)
def test_worker_rejects_invalid_max_attempts(kwargs):
    with pytest.raises(ValueError):
        ResearchWorker(**kwargs)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"min_similarity": -0.1},
        {"min_similarity": 1.1},
    ],
)
def test_worker_rejects_invalid_min_similarity(kwargs):
    with pytest.raises(ValueError):
        ResearchWorker(**kwargs)


def test_process_next_returns_false_when_queue_is_empty(
    repository_mock,
):
    db = FakeSession()

    worker = ResearchWorker(
        session_factory=lambda: db,
    )

    result = asyncio.run(worker.process_next())

    assert result is False
    assert db.committed is True
    assert db.rolled_back is False
    assert db.closed is True


def test_claim_recovers_stale_researches_before_claiming(
    repository_mock,
    monkeypatch,
):
    research = create_research()
    db = FakeSession(claimed_research=research)

    class TrackingRepository(FakeResearchRepository):
        def __init__(self, session):
            super().__init__(session)
            self.events = []

        def recover_stale_researches(
            self,
            *,
            timeout_seconds,
            max_attempts,
        ):
            self.events.append("recover")
            return 2

        def claim_next_pending(self):
            self.events.append("claim")
            return super().claim_next_pending()

    repository = TrackingRepository(db)

    monkeypatch.setattr(
        research_worker,
        "ResearchRepository",
        lambda session: repository,
    )

    worker = ResearchWorker(
        session_factory=lambda: db,
        processing_timeout_seconds=600,
        max_attempts=4,
    )

    task = worker._claim_next_research()

    assert task == {
        "id": research.id,
        "query": research.query,
    }

    assert repository.events == ["recover", "claim"]
    assert research.status == "processing"
    assert research.attempts == 1
    assert db.committed is True
    assert db.closed is True


def test_claim_rolls_back_when_repository_fails(
    monkeypatch,
):
    db = FakeSession()

    class FailingRepository:
        def __init__(self, session):
            pass

        def recover_stale_researches(self, **kwargs):
            raise RuntimeError("Recovery failed.")

    monkeypatch.setattr(
        research_worker,
        "ResearchRepository",
        FailingRepository,
    )

    worker = ResearchWorker(
        session_factory=lambda: db,
    )

    with pytest.raises(RuntimeError, match="Recovery failed."):
        worker._claim_next_research()

    assert db.committed is False
    assert db.rolled_back is True
    assert db.closed is True


def test_process_research_returns_rag_response(
    rag_mock,
):
    db = FakeSession()

    worker = ResearchWorker(
        session_factory=lambda: db,
    )

    result = asyncio.run(
        worker._process_research("What happened to Theramore?")
    )

    assert "Theramore" in result
    assert db.closed is True


def test_process_research_returns_no_knowledge_message(
    monkeypatch,
):
    db = FakeSession()

    class EmptyRAGService(FakeRAGService):
        async def answer_with_diagnostics(self, query):
            return ("Generated response", [])

    monkeypatch.setattr(
        research_worker,
        "RAGService",
        EmptyRAGService,
    )

    worker = ResearchWorker(
        session_factory=lambda: db,
    )

    result = asyncio.run(
        worker._process_research("Unknown subject")
    )

    assert result == NO_KNOWLEDGE_MESSAGE
    assert db.closed is True


def test_process_next_completes_research(
    repository_mock,
    rag_mock,
):
    research = create_research()

    claim_db = FakeSession(claimed_research=research)
    process_db = FakeSession()
    update_db = FakeSession(research)

    sessions = iter([claim_db, process_db, update_db])

    worker = ResearchWorker(
        session_factory=lambda: next(sessions),
    )

    result = asyncio.run(worker.process_next())

    assert result is True

    assert research.status == "completed"
    assert research.result is not None
    assert research.completed_at is not None
    assert research.started_at is None
    assert research.error_message is None

    assert claim_db.committed is True
    assert process_db.closed is True
    assert update_db.committed is True

    assert claim_db.closed is True
    assert update_db.closed is True


def test_process_next_requeues_failed_research(
    repository_mock,
    monkeypatch,
):
    research = create_research()

    claim_db = FakeSession(claimed_research=research)
    process_db = FakeSession()
    update_db = FakeSession(research)

    sessions = iter([claim_db, process_db, update_db])

    class FailingRAGService(FakeRAGService):
        async def answer_with_diagnostics(self, query):
            raise RuntimeError("RAG generation failed.")

    monkeypatch.setattr(
        research_worker,
        "RAGService",
        FailingRAGService,
    )

    worker = ResearchWorker(
        session_factory=lambda: next(sessions),
        max_attempts=3,
    )

    result = asyncio.run(worker.process_next())

    assert result is True
    assert research.status == "pending"
    assert research.attempts == 1
    assert research.error_message == "RAG generation failed."
    assert research.started_at is None

    assert claim_db.committed is True
    assert process_db.closed is True
    assert update_db.committed is True


def test_process_next_fails_after_max_attempts(
    repository_mock,
    monkeypatch,
):
    research = create_research()
    research.attempts = 2

    claim_db = FakeSession(claimed_research=research)
    process_db = FakeSession()
    update_db = FakeSession(research)

    sessions = iter([claim_db, process_db, update_db])

    class FailingRAGService(FakeRAGService):
        async def answer_with_diagnostics(self, query):
            raise RuntimeError("Permanent RAG failure.")

    monkeypatch.setattr(
        research_worker,
        "RAGService",
        FailingRAGService,
    )

    worker = ResearchWorker(
        session_factory=lambda: next(sessions),
        max_attempts=3,
    )

    result = asyncio.run(worker.process_next())

    assert result is True
    assert research.status == "failed"
    assert research.attempts == 3
    assert research.error_message == "Permanent RAG failure."
    assert research.started_at is None

    assert update_db.committed is True
    assert update_db.closed is True


def test_mark_completed_raises_when_research_does_not_exist():
    db = FakeSession()

    worker = ResearchWorker(
        session_factory=lambda: db,
    )

    with pytest.raises(RuntimeError, match="Research 1 was not found"):
        worker._mark_completed(1, "Result")

    assert db.rolled_back is True
    assert db.closed is True


def test_mark_failed_raises_when_research_does_not_exist():
    db = FakeSession()

    worker = ResearchWorker(
        session_factory=lambda: db,
    )

    with pytest.raises(RuntimeError, match="Research 1 was not found"):
        worker._mark_failed(1, RuntimeError("Failure"))

    assert db.rolled_back is True
    assert db.closed is True
