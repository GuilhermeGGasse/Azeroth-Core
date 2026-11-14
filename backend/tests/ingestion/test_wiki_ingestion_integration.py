
import hashlib
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from sqlalchemy import func, select

from app.database.models.document_chunk import DocumentChunk
from app.database.models.source import Source
from app.database.models.source_revision import SourceRevision
from app.ingestion.collectors.page_collector import PageCollector
from app.ingestion.embeddings.embedding_models import EmbeddingResult
from app.ingestion.embeddings.embedding_generator import EmbeddingGenerator
from app.ingestion.parsers.document_parser import DocumentParser
from app.ingestion.persistence.chunk_repository import ChunkRepository
from app.ingestion.persistence.source_repository import SourceRepository
from app.ingestion.persistence.source_revision_repository import (
    SourceRevisionRepository,
)
from app.ingestion.pipeline import IngestionPipeline
from app.ingestion.processors.chunker import Chunker
from app.ingestion.wiki_ingestion_service import WikiIngestionService


# ---------------------------------------------------------------------------
# Test data
# ---------------------------------------------------------------------------

PAGE_ID = 98765
REVISION_ID = 87654
PARENT_REVISION_ID = 87653

PAGE_TITLE = "Integration Test Page"
PAGE_URL = "https://warcraft.wiki.gg/wiki/Integration_Test_Page"

REVISION_TIMESTAMP = "2026-09-15T12:30:00Z"

EMBEDDING_MODEL = "test-embedding-model"
EMBEDDING_DIMENSIONS = 1536


CONTENT = """
'''Integration Test Page''' is a fictional location in the Warcraft universe.
It contains several regions and has an important role in the history of the
world. The page provides an overview of its geography, inhabitants, and
historical significance.

== Geography ==

The region contains mountains, forests, rivers, and large open plains.
Its geographical characteristics influence the climate and the distribution
of settlements throughout the territory.

== History ==

The region has experienced several important historical events.
Its inhabitants have developed different cultures and traditions over time.
These events have influenced the political and social organization of the area.

== Inhabitants ==

Several different groups inhabit the region. Each group has its own customs,
history, and relationship with the surrounding environment.
"""


CONTENT_HASH = hashlib.sha256(
    CONTENT.encode("utf-8")
).hexdigest()


@pytest.fixture
def page_response():
    return {
        "page": {
            "pageid": PAGE_ID,
            "ns": 0,
            "title": PAGE_TITLE,
            "contentmodel": "wikitext",
            "pagelanguage": "en",
            "touched": REVISION_TIMESTAMP,
            "lastrevid": REVISION_ID,
            "length": len(CONTENT),
            "fullurl": PAGE_URL,
        },
        "revision": {
            "revid": REVISION_ID,
            "parentid": PARENT_REVISION_ID,
            "timestamp": REVISION_TIMESTAMP,
            "content": CONTENT,
        },
    }


@pytest.fixture
def revision_response():
    return {
        "page": {
            "pageid": PAGE_ID,
            "ns": 0,
            "title": PAGE_TITLE,
        },
        "revision": {
            "revid": REVISION_ID,
            "parentid": PARENT_REVISION_ID,
            "timestamp": REVISION_TIMESTAMP,
            "user": "IntegrationTest",
            "comment": "Integration test revision",
            "size": len(CONTENT),
            "sha1": "a" * 40,
            "contentmodel": "wikitext",
            "content": CONTENT,
        },
    }


# ---------------------------------------------------------------------------
# Dependency setup
# ---------------------------------------------------------------------------

@pytest.fixture
def integration_dependencies(
    db_session,
    page_response,
    revision_response,
):
    page_collector = Mock(spec=PageCollector)

    page_collector.collect_page = AsyncMock(
        return_value=page_response
    )

    page_collector.collect_revision = AsyncMock(
        return_value=revision_response
    )

    source_repository = SourceRepository(db_session)

    revision_repository = SourceRevisionRepository(
        db_session
    )

    chunk_repository = ChunkRepository(db_session)

    document_parser = DocumentParser()

    chunker = Chunker(
        max_tokens=100,
        overlap_tokens=15,
    )

    embedding_generator = Mock(spec=EmbeddingGenerator)

    async def generate_embeddings(chunks):
        return tuple(
            EmbeddingResult(
                chunk_index=chunk.chunk_index,
                embedding=(0.01,) * EMBEDDING_DIMENSIONS,
                model=EMBEDDING_MODEL,
            )
            for chunk in chunks
        )

    embedding_generator.generate = AsyncMock(
        side_effect=generate_embeddings
    )

    pipeline = IngestionPipeline(
        chunker=chunker,
        embedding_generator=embedding_generator,
        chunk_repository=chunk_repository,
    )

    service = WikiIngestionService(
        page_collector=page_collector,
        source_repository=source_repository,
        source_revision_repository=revision_repository,
        document_parser=document_parser,
        ingestion_pipeline=pipeline,
    )

    return SimpleNamespace(
        service=service,
        page_collector=page_collector,
        source_repository=source_repository,
        revision_repository=revision_repository,
        chunk_repository=chunk_repository,
        document_parser=document_parser,
        chunker=chunker,
        embedding_generator=embedding_generator,
        pipeline=pipeline,
    )


# ---------------------------------------------------------------------------
# Full integration
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_full_ingestion_persists_source_revision_and_chunks(
    integration_dependencies,
):
    dependencies = integration_dependencies

    result = await dependencies.service.ingest(PAGE_TITLE)

    # Source
    assert result.source_created is True
    assert result.source.source_key == (
        f"warcraft-wiki:page:{PAGE_ID}"
    )
    assert result.source.title == PAGE_TITLE
    assert result.source.status == "completed"

    # Revision
    assert result.revision_created is True
    assert result.revision.source_id == result.source.id
    assert result.revision.wiki_revision_id == REVISION_ID
    assert result.revision.content == CONTENT
    assert result.revision.content_hash == CONTENT_HASH

    # Pipeline
    assert result.pipeline_result is not None
    assert result.pipeline_result.persisted_count > 0

    # Persisted chunks
    stored_chunks = dependencies.chunk_repository.get_by_revision(
        result.revision.id
    )

    assert len(stored_chunks) == (
        result.pipeline_result.persisted_count
    )

    assert len(stored_chunks) == len(
        result.pipeline_result.chunks
    )

    assert [
        chunk.chunk_index for chunk in stored_chunks
    ] == list(range(len(stored_chunks)))

    for chunk in stored_chunks:
        assert chunk.revision_id == result.revision.id
        assert chunk.content.strip()
        assert chunk.embedding_model == EMBEDDING_MODEL
        assert len(chunk.embedding) == EMBEDDING_DIMENSIONS

    dependencies.page_collector.collect_page.assert_awaited_once()
    dependencies.page_collector.collect_revision.assert_awaited_once()

    dependencies.embedding_generator.generate.assert_awaited_once()


# ---------------------------------------------------------------------------
# Idempotency
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_repeated_ingestion_does_not_duplicate_records_or_chunks(
    integration_dependencies,
    db_session,
):
    dependencies = integration_dependencies

    first_result = await dependencies.service.ingest(PAGE_TITLE)

    first_chunks = dependencies.chunk_repository.get_by_revision(
        first_result.revision.id
    )

    second_result = await dependencies.service.ingest(PAGE_TITLE)

    second_chunks = dependencies.chunk_repository.get_by_revision(
        second_result.revision.id
    )

    # Same source and revision
    assert second_result.source.id == first_result.source.id
    assert second_result.revision.id == first_result.revision.id

    assert second_result.source_created is False
    assert second_result.revision_created is False

    # Pipeline was skipped
    assert second_result.pipeline_result is None

    dependencies.embedding_generator.generate.assert_awaited_once()

    # Existing chunks remain unchanged
    assert len(second_chunks) == len(first_chunks)

    assert [
        chunk.content_hash for chunk in second_chunks
    ] == [
        chunk.content_hash for chunk in first_chunks
    ]

    # Database counts
    # Database counts scoped to this integration test page.
    source_key = f"warcraft-wiki:page:{PAGE_ID}"

    source_count = db_session.scalar(
        select(func.count())
        .select_from(Source)
        .where(Source.source_key == source_key)
    )

    source_ids = select(Source.id).where(
        Source.source_key == source_key
    )

    revision_count = db_session.scalar(
        select(func.count())
        .select_from(SourceRevision)
        .where(SourceRevision.source_id.in_(source_ids))
    )

    chunk_count = db_session.scalar(
        select(func.count())
        .select_from(DocumentChunk)
        .join(
            SourceRevision,
            DocumentChunk.revision_id == SourceRevision.id,
        )
        .where(SourceRevision.source_id.in_(source_ids))
    )

    assert source_count == 1
    assert revision_count == 1
    assert chunk_count == len(first_chunks)


# ---------------------------------------------------------------------------
# Transaction rollback
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_ingestion_rolls_back_source_revision_and_chunks_on_failure(
    integration_dependencies,
    db_session,
):
    dependencies = integration_dependencies

    original_save_chunks = (
        dependencies.chunk_repository.save_chunks
    )

    def save_chunks_then_fail(**kwargs):
        # Execute the real persistence operation first.
        original_save_chunks(**kwargs)

        # Simulate a failure after chunks have been flushed.
        raise RuntimeError("Simulated persistence failure")

    dependencies.chunk_repository.save_chunks = Mock(
        side_effect=save_chunks_then_fail
    )

    # The fixture already owns an outer transaction.
    # A nested transaction allows us to verify rollback independently.
    with pytest.raises(
        RuntimeError,
        match="Simulated persistence failure",
    ):
        with db_session.begin_nested():
            await dependencies.service.ingest(PAGE_TITLE)

    # Verify rollback only for records belonging to this test page.
    source_key = f"warcraft-wiki:page:{PAGE_ID}"

    source_count = db_session.scalar(
        select(func.count())
        .select_from(Source)
        .where(Source.source_key == source_key)
    )

    source_ids = select(Source.id).where(
        Source.source_key == source_key
    )

    revision_count = db_session.scalar(
        select(func.count())
        .select_from(SourceRevision)
        .where(SourceRevision.source_id.in_(source_ids))
    )

    chunk_count = db_session.scalar(
        select(func.count())
        .select_from(DocumentChunk)
        .join(
            SourceRevision,
            DocumentChunk.revision_id == SourceRevision.id,
        )
        .where(SourceRevision.source_id.in_(source_ids))
    )

    assert source_count == 0
    assert revision_count == 0
    assert chunk_count == 0
