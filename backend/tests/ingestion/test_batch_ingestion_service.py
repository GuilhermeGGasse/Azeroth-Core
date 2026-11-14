import asyncio
from typing import cast

import pytest
from sqlalchemy.orm import Session, sessionmaker

from app.ingestion.batch.batch_ingestion_service import BatchIngestionService
from app.ingestion.wiki_ingestion_service import WikiIngestionService


class FakeTransaction:
    def __init__(self):
        self.committed = False
        self.rolled_back = False

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        if exc_type is None:
            self.committed = True
        else:
            self.rolled_back = True
        return False


class FakeSession:
    def __init__(self):
        self.transaction = FakeTransaction()
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, traceback):
        self.closed = True
        return False

    def begin(self):
        return self.transaction


class FakeIngestionService:
    def __init__(self, handler):
        self.handler = handler

    async def ingest(self, identifier):
        return await self.handler(identifier)


def build_service(handler, *, max_concurrency=1):
    sessions = []
    factory_sessions = []

    def session_factory():
        session = FakeSession()
        sessions.append(session)
        return session

    def ingestion_service_factory(session):
        factory_sessions.append(session)
        return FakeIngestionService(handler)

    service = BatchIngestionService(
        cast(sessionmaker[Session], session_factory),
        cast(object, ingestion_service_factory),
        max_concurrency=max_concurrency,
    )
    return service, sessions, factory_sessions


@pytest.mark.asyncio
async def test_empty_batch_returns_zero_counts_without_opening_sessions():
    async def handler(identifier):
        return identifier

    service, sessions, _ = build_service(handler)
    result = await service.ingest([])

    assert (result.total, result.succeeded, result.failed) == (0, 0, 0)
    assert result.items == ()
    assert sessions == []


@pytest.mark.asyncio
async def test_single_item_succeeds_and_commits_transaction():
    async def handler(identifier):
        return {"identifier": identifier}

    service, sessions, _ = build_service(handler)
    result = await service.ingest(["Stormwind"])

    assert result.total == result.succeeded == 1
    assert result.failed == 0
    assert result.items[0].success is True
    assert result.items[0].result == {"identifier": "Stormwind"}
    assert result.items[0].error is None
    assert sessions[0].transaction.committed is True
    assert sessions[0].closed is True


@pytest.mark.asyncio
async def test_multiple_items_preserve_input_order_even_when_completion_differs():
    async def handler(identifier):
        await asyncio.sleep({"A": 0.03, "B": 0.02, "C": 0.01}[identifier])
        return identifier

    service, sessions, _ = build_service(handler, max_concurrency=3)
    result = await service.ingest(["A", "B", "C"])

    assert [item.identifier for item in result.items] == ["A", "B", "C"]
    assert [item.result for item in result.items] == ["A", "B", "C"]
    assert result.succeeded == 3
    assert len(sessions) == 3
    assert all(session.transaction.committed for session in sessions)


@pytest.mark.asyncio
async def test_failure_is_recorded_and_remaining_items_continue():
    async def handler(identifier):
        if identifier == "Broken":
            raise RuntimeError("simulated failure")
        return identifier

    service, sessions, _ = build_service(handler)
    result = await service.ingest(["First", "Broken", "Last"])

    assert (result.total, result.succeeded, result.failed) == (3, 2, 1)
    assert [item.success for item in result.items] == [True, False, True]
    assert result.items[1].error == "RuntimeError: simulated failure"
    assert sessions[0].transaction.committed is True
    assert sessions[1].transaction.rolled_back is True
    assert sessions[2].transaction.committed is True
    assert all(session.closed for session in sessions)


@pytest.mark.asyncio
async def test_all_failures_are_returned_without_raising():
    async def handler(identifier):
        raise ValueError(f"invalid page: {identifier}")

    service, sessions, _ = build_service(handler)
    result = await service.ingest(["A", "B"])

    assert result.succeeded == 0
    assert result.failed == 2
    assert all(not item.success for item in result.items)
    assert all(session.transaction.rolled_back for session in sessions)


@pytest.mark.asyncio
async def test_duplicate_identifiers_are_removed_preserving_first_occurrence():
    async def handler(identifier):
        return identifier

    service, sessions, _ = build_service(handler)
    result = await service.ingest(
        ["Stormwind", "stormwind", "Stormwind", "Ironforge"]
    )

    assert [item.identifier for item in result.items] == [
        "Stormwind", "Ironforge"
    ]
    assert result.total == 2
    assert len(sessions) == 2


@pytest.mark.asyncio
async def test_title_underscore_and_space_variants_are_duplicates():
    async def handler(identifier):
        return identifier

    service, sessions, _ = build_service(handler)
    result = await service.ingest(["Theramore_Isle", "Theramore Isle"])

    assert result.total == 1
    assert result.items[0].identifier == "Theramore_Isle"
    assert len(sessions) == 1


@pytest.mark.parametrize("value", [0, -1])
def test_rejects_non_positive_concurrency(value):
    with pytest.raises(ValueError, match="greater than zero"):
        BatchIngestionService(
            cast(sessionmaker[Session], lambda: None),
            cast(object, lambda session: None),
            max_concurrency=value,
        )


@pytest.mark.parametrize("value", [True, 1.5, "2", None])
def test_rejects_non_integer_concurrency(value):
    with pytest.raises(TypeError, match="must be an integer"):
        BatchIngestionService(
            cast(sessionmaker[Session], lambda: None),
            cast(object, lambda session: None),
            max_concurrency=value,
        )


@pytest.mark.parametrize("identifiers", ["Stormwind", b"Stormwind", None, 123])
@pytest.mark.asyncio
async def test_rejects_invalid_identifier_sequences(identifiers):
    async def handler(identifier):
        return identifier

    service, _, _ = build_service(handler)
    with pytest.raises(TypeError, match="sequence of strings"):
        await service.ingest(identifiers)


@pytest.mark.asyncio
async def test_rejects_non_string_item():
    async def handler(identifier):
        return identifier

    service, _, _ = build_service(handler)
    with pytest.raises(TypeError, match="every identifier"):
        await service.ingest(["Stormwind", 123])


@pytest.mark.asyncio
async def test_each_item_receives_a_distinct_session():
    async def handler(identifier):
        return identifier

    service, sessions, factory_sessions = build_service(handler)
    await service.ingest(["A", "B", "C"])

    assert len({id(session) for session in factory_sessions}) == 3
    assert factory_sessions == sessions


@pytest.mark.asyncio
async def test_max_concurrency_limits_simultaneous_ingestions():
    active = 0
    maximum_active = 0

    async def handler(identifier):
        nonlocal active, maximum_active
        active += 1
        maximum_active = max(maximum_active, active)
        await asyncio.sleep(0.01)
        active -= 1
        return identifier

    service, _, _ = build_service(handler, max_concurrency=2)
    result = await service.ingest(["A", "B", "C", "D"])

    assert result.succeeded == 4
    assert maximum_active == 2
