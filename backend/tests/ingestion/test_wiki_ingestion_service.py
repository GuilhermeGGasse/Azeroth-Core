
import hashlib
import uuid
from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock
from urllib.parse import quote

import pytest

from app.database.models.source import Source
from app.database.models.source_revision import SourceRevision
from app.ingestion.collectors.page_collector import PageCollector
from app.ingestion.parsers.document_parser import DocumentParser
from app.ingestion.persistence.source_repository import SourceRepository
from app.ingestion.persistence.source_revision_repository import (
    RevisionContentConflictError,
    SourceRevisionRepository,
)
from app.ingestion.pipeline import IngestionPipeline, IngestionResult
from app.ingestion.wiki_ingestion_service import WikiIngestionService


# ---------------------------------------------------------------------------
# Fixtures and helpers
# ---------------------------------------------------------------------------


PAGE_ID = 12345
REVISION_ID = 67890
PARENT_REVISION_ID = 67889

PAGE_TITLE = "Theramore Isle"
PAGE_URL = "https://warcraft.wiki.gg/wiki/Theramore_Isle"

CONTENT = "Theramore Isle is a location in Warcraft."
CONTENT_HASH = hashlib.sha256(CONTENT.encode("utf-8")).hexdigest()

REVISION_TIMESTAMP = "2026-01-15T12:30:00Z"


@pytest.fixture
def page_response():
    return {
        "page": {
            "pageid": PAGE_ID,
            "ns": 0,
            "title": PAGE_TITLE,
            "contentmodel": "wikitext",
            "pagelanguage": "en",
            "touched": "2026-01-15T12:30:00Z",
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
            "user": "TestUser",
            "comment": "Updated page content",
            "size": len(CONTENT),
            "sha1": "a" * 40,
            "contentmodel": "wikitext",
            "content": CONTENT,
        },
    }


@pytest.fixture
def dependencies(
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
    source_revision_repository = SourceRevisionRepository(db_session)

    document_parser = Mock(spec=DocumentParser)
    parsed_document = Mock()
    document_parser.parse.return_value = parsed_document

    pipeline_result = IngestionResult(
        chunks=(),
        embeddings=(),
        persisted_count=0,
    )

    ingestion_pipeline = Mock(spec=IngestionPipeline)
    ingestion_pipeline.process = AsyncMock(
        return_value=pipeline_result
    )

    service = WikiIngestionService(
        page_collector=page_collector,
        source_repository=source_repository,
        source_revision_repository=source_revision_repository,
        document_parser=document_parser,
        ingestion_pipeline=ingestion_pipeline,
    )

    return SimpleNamespace(
        service=service,
        page_collector=page_collector,
        source_repository=source_repository,
        source_revision_repository=source_revision_repository,
        document_parser=document_parser,
        ingestion_pipeline=ingestion_pipeline,
        parsed_document=parsed_document,
        pipeline_result=pipeline_result,
    )


# ---------------------------------------------------------------------------
# Identifier resolution
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("identifier", "expected"),
    [
        ("Theramore Isle", "Theramore Isle"),
        ("Theramore_Isle", "Theramore Isle"),
        ("  Theramore Isle  ", "Theramore Isle"),
        (
            "https://warcraft.wiki.gg/wiki/Theramore_Isle",
            "Theramore Isle",
        ),
        (
            "https://warcraft.wiki.gg/wiki/Theramore%20Isle",
            "Theramore Isle",
        ),
        (
            "https://WARCRAFT.WIKI.GG/wiki/Theramore_Isle",
            "Theramore Isle",
        ),
        (
            "http://warcraft.wiki.gg/wiki/Theramore_Isle",
            "Theramore Isle",
        ),
        (
            "https://warcraft.wiki.gg/wiki/Theramore_Isle?oldid=123",
            "Theramore Isle",
        ),
    ],
)
def test_resolve_title_accepts_valid_identifiers(identifier, expected):
    result = WikiIngestionService._resolve_title(identifier)

    assert result == expected


@pytest.mark.parametrize(
    "identifier",
    [
        "",
        "   ",
        None,
        123,
    ],
)
def test_resolve_title_rejects_invalid_identifiers(identifier):
    with pytest.raises((TypeError, ValueError)):
        WikiIngestionService._resolve_title(identifier)


@pytest.mark.parametrize(
    "identifier",
    [
        "https://example.com/wiki/Theramore_Isle",
        "https://warcraft.wiki.gg.evil.com/wiki/Theramore_Isle",
        "https://evilwarcraft.wiki.gg/wiki/Theramore_Isle",
        "ftp://warcraft.wiki.gg/wiki/Theramore_Isle",
        "https://warcraft.wiki.gg:8443/wiki/Theramore_Isle",
        "https://warcraft.wiki.gg/",
        "https://warcraft.wiki.gg/w/index.php",
        "https://user:password@warcraft.wiki.gg/wiki/Theramore_Isle",
    ],
)
def test_resolve_title_rejects_invalid_urls(identifier):
    with pytest.raises(ValueError):
        WikiIngestionService._resolve_title(identifier)


def test_resolve_title_rejects_control_characters():
    with pytest.raises(ValueError, match="invalid characters"):
        WikiIngestionService._resolve_title("Theramore\nIsle")


# ---------------------------------------------------------------------------
# Successful ingestion
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_ingest_creates_source_and_revision(dependencies):
    result = await dependencies.service.ingest(PAGE_TITLE)

    assert result.source_created is True
    assert result.revision_created is True

    assert isinstance(result.source, Source)
    assert isinstance(result.revision, SourceRevision)

    assert result.source.source_key == (
        f"warcraft-wiki:page:{PAGE_ID}"
    )
    assert result.source.title == PAGE_TITLE
    assert result.source.url == PAGE_URL
    assert result.source.status == "completed"

    assert result.revision.source_id == result.source.id
    assert result.revision.wiki_revision_id == REVISION_ID
    assert result.revision.parent_revision_id == PARENT_REVISION_ID
    assert result.revision.revision_user == "TestUser"
    assert result.revision.comment == "Updated page content"
    assert result.revision.content_size == len(CONTENT)
    assert result.revision.wiki_sha1 == "a" * 40
    assert result.revision.content_hash == CONTENT_HASH
    assert result.revision.content_model == "wikitext"
    assert result.revision.content_format == "text/x-wiki"
    assert result.revision.content == CONTENT


@pytest.mark.asyncio
async def test_ingest_calls_collector_twice(dependencies):
    await dependencies.service.ingest(PAGE_TITLE)

    dependencies.page_collector.collect_page.assert_awaited_once_with(
        PAGE_TITLE
    )

    dependencies.page_collector.collect_revision.assert_awaited_once_with(
        REVISION_ID
    )


@pytest.mark.asyncio
async def test_ingest_passes_revision_content_to_parser(dependencies):
    await dependencies.service.ingest(PAGE_TITLE)

    dependencies.document_parser.parse.assert_called_once_with(
        content=CONTENT,
        content_model="wikitext",
        content_format="text/x-wiki",
    )


@pytest.mark.asyncio
async def test_ingest_passes_parsed_document_to_pipeline(dependencies):
    result = await dependencies.service.ingest(PAGE_TITLE)

    dependencies.ingestion_pipeline.process.assert_awaited_once_with(
        revision_id=result.revision.id,
        document=dependencies.parsed_document,
    )

    assert result.pipeline_result is dependencies.pipeline_result


@pytest.mark.asyncio
async def test_ingest_accepts_page_url(dependencies):
    result = await dependencies.service.ingest(PAGE_URL)

    dependencies.page_collector.collect_page.assert_awaited_once_with(
        PAGE_TITLE
    )

    assert result.source.title == PAGE_TITLE


@pytest.mark.asyncio
async def test_ingest_normalizes_mediawiki_parent_id_zero(
    dependencies,
    revision_response,
):
    revision_response["revision"]["parentid"] = 0

    result = await dependencies.service.ingest(PAGE_TITLE)

    assert result.revision.parent_revision_id is None


@pytest.mark.asyncio
async def test_ingest_returns_created_flags_and_pipeline_result(
    dependencies,
):
    result = await dependencies.service.ingest(PAGE_TITLE)

    assert result.source_created is True
    assert result.revision_created is True
    assert result.pipeline_result is dependencies.pipeline_result


# ---------------------------------------------------------------------------
# Idempotency
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_ingest_does_not_duplicate_existing_source(dependencies):
    first_result = await dependencies.service.ingest(PAGE_TITLE)

    second_result = await dependencies.service.ingest(PAGE_TITLE)

    assert first_result.source.id == second_result.source.id
    assert second_result.source_created is False


@pytest.mark.asyncio
async def test_ingest_does_not_duplicate_existing_revision(dependencies):
    first_result = await dependencies.service.ingest(PAGE_TITLE)

    second_result = await dependencies.service.ingest(PAGE_TITLE)

    assert first_result.revision.id == second_result.revision.id
    assert second_result.revision_created is False


@pytest.mark.asyncio
async def test_ingest_skips_parser_for_existing_revision(dependencies):
    await dependencies.service.ingest(PAGE_TITLE)

    dependencies.document_parser.parse.reset_mock()

    await dependencies.service.ingest(PAGE_TITLE)

    dependencies.document_parser.parse.assert_not_called()


@pytest.mark.asyncio
async def test_ingest_skips_pipeline_for_existing_revision(dependencies):
    await dependencies.service.ingest(PAGE_TITLE)

    dependencies.ingestion_pipeline.process.reset_mock()

    result = await dependencies.service.ingest(PAGE_TITLE)

    dependencies.ingestion_pipeline.process.assert_not_awaited()
    assert result.pipeline_result is None
    
@pytest.mark.asyncio
async def test_ingest_reprocesses_existing_revision_when_forced(
    dependencies,
):
    first_result = await dependencies.service.ingest(PAGE_TITLE)

    dependencies.document_parser.parse.reset_mock()
    dependencies.ingestion_pipeline.process.reset_mock()

    result = await dependencies.service.ingest(
        PAGE_TITLE,
        force_reprocess=True,
    )

    assert result.revision.id == first_result.revision.id
    assert result.revision_created is False

    dependencies.document_parser.parse.assert_called_once_with(
        content=CONTENT,
        content_model="wikitext",
        content_format="text/x-wiki",
    )

    dependencies.ingestion_pipeline.process.assert_awaited_once_with(
        revision_id=first_result.revision.id,
        document=dependencies.parsed_document,
    )

    assert result.pipeline_result is dependencies.pipeline_result
    
@pytest.mark.asyncio
async def test_ingest_force_reprocess_does_not_duplicate_revision(
    dependencies,
):
    first_result = await dependencies.service.ingest(PAGE_TITLE)

    second_result = await dependencies.service.ingest(
        PAGE_TITLE,
        force_reprocess=True,
    )

    assert second_result.revision.id == first_result.revision.id
    assert second_result.revision_created is False

@pytest.mark.asyncio
async def test_ingest_returns_existing_revision_without_modifying_content(
    dependencies,
):
    first_result = await dependencies.service.ingest(PAGE_TITLE)
    original_content = first_result.revision.content

    second_result = await dependencies.service.ingest(PAGE_TITLE)

    assert second_result.revision.content == original_content


# ---------------------------------------------------------------------------
# Revision identity validation
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_ingest_rejects_mismatched_last_revision(
    dependencies,
    page_response,
):
    page_response["page"]["lastrevid"] = REVISION_ID + 1

    with pytest.raises(ValueError, match="lastrevid"):
        await dependencies.service.ingest(PAGE_TITLE)

    dependencies.page_collector.collect_revision.assert_not_awaited()


@pytest.mark.asyncio
async def test_ingest_rejects_revision_from_another_page(
    dependencies,
    revision_response,
):
    revision_response["page"]["pageid"] = PAGE_ID + 1

    with pytest.raises(ValueError, match="different Wiki page"):
        await dependencies.service.ingest(PAGE_TITLE)


@pytest.mark.asyncio
async def test_ingest_rejects_different_revision_id(
    dependencies,
    revision_response,
):
    revision_response["revision"]["revid"] = REVISION_ID + 1

    with pytest.raises(ValueError, match="revision ID"):
        await dependencies.service.ingest(PAGE_TITLE)


# ---------------------------------------------------------------------------
# Hash conflicts
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_ingest_propagates_revision_content_conflict(
    dependencies,
    revision_response,
):
    await dependencies.service.ingest(PAGE_TITLE)

    dependencies.ingestion_pipeline.process.reset_mock()
    dependencies.document_parser.parse.reset_mock()

    revision_response["revision"]["content"] = "Different content"
    revision_response["revision"]["size"] = len("Different content")

    with pytest.raises(RevisionContentConflictError):
        await dependencies.service.ingest(PAGE_TITLE)

    dependencies.ingestion_pipeline.process.assert_not_awaited()
    dependencies.document_parser.parse.assert_not_called()


# ---------------------------------------------------------------------------
# Collection and parsing failures
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_ingest_propagates_page_collection_error(dependencies):
    dependencies.page_collector.collect_page.side_effect = RuntimeError(
        "Wiki API unavailable"
    )

    with pytest.raises(RuntimeError, match="Wiki API unavailable"):
        await dependencies.service.ingest(PAGE_TITLE)

    dependencies.page_collector.collect_revision.assert_not_awaited()


@pytest.mark.asyncio
async def test_ingest_propagates_revision_collection_error(dependencies):
    dependencies.page_collector.collect_revision.side_effect = RuntimeError(
        "Revision API unavailable"
    )

    with pytest.raises(RuntimeError, match="Revision API unavailable"):
        await dependencies.service.ingest(PAGE_TITLE)

    dependencies.document_parser.parse.assert_not_called()


@pytest.mark.asyncio
async def test_ingest_propagates_parser_error(dependencies):
    dependencies.document_parser.parse.side_effect = ValueError(
        "Unsupported document format"
    )

    with pytest.raises(ValueError, match="Unsupported document format"):
        await dependencies.service.ingest(PAGE_TITLE)

    dependencies.ingestion_pipeline.process.assert_not_awaited()


@pytest.mark.asyncio
async def test_ingest_propagates_pipeline_error(dependencies):
    dependencies.ingestion_pipeline.process.side_effect = RuntimeError(
        "Embedding generation failed"
    )

    with pytest.raises(RuntimeError, match="Embedding generation failed"):
        await dependencies.service.ingest(PAGE_TITLE)


# ---------------------------------------------------------------------------
# Response validation
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_ingest_rejects_missing_page_id(
    dependencies,
    page_response,
):
    page_response["page"]["pageid"] = None

    with pytest.raises(ValueError, match="pageid"):
        await dependencies.service.ingest(PAGE_TITLE)


@pytest.mark.asyncio
async def test_ingest_rejects_missing_revision_content(
    dependencies,
    revision_response,
):
    revision_response["revision"]["content"] = None

    with pytest.raises(TypeError, match="content"):
        await dependencies.service.ingest(PAGE_TITLE)


@pytest.mark.asyncio
async def test_ingest_rejects_missing_content_model(
    dependencies,
    revision_response,
):
    revision_response["revision"]["contentmodel"] = None

    with pytest.raises(TypeError, match="contentmodel"):
        await dependencies.service.ingest(PAGE_TITLE)


@pytest.mark.asyncio
async def test_ingest_rejects_invalid_content_size(
    dependencies,
    revision_response,
):
    revision_response["revision"]["size"] = -1

    with pytest.raises(ValueError, match="size"):
        await dependencies.service.ingest(PAGE_TITLE)


@pytest.mark.asyncio
async def test_ingest_rejects_invalid_timestamp(
    dependencies,
    revision_response,
):
    revision_response["revision"]["timestamp"] = "invalid-timestamp"

    with pytest.raises(ValueError, match="timestamp"):
        await dependencies.service.ingest(PAGE_TITLE)


# ---------------------------------------------------------------------------
# Persistence and transaction behavior
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_ingest_does_not_commit_transaction(
    dependencies,
    db_session,
):
    result = await dependencies.service.ingest(PAGE_TITLE)

    assert result.source in db_session
    assert result.revision in db_session
    assert db_session.in_transaction()


@pytest.mark.asyncio
async def test_ingest_persists_source_and_revision_in_session(
    dependencies,
    db_session,
):
    result = await dependencies.service.ingest(PAGE_TITLE)

    persisted_source = dependencies.source_repository.get_by_id(
        result.source.id
    )

    persisted_revision = (
        dependencies.source_revision_repository.get_by_id(
            result.revision.id
        )
    )

    assert persisted_source is not None
    assert persisted_revision is not None

    assert persisted_source.id == result.source.id
    assert persisted_revision.id == result.revision.id