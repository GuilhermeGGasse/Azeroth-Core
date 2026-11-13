import uuid
from unittest.mock import AsyncMock, Mock, call

import pytest

from app.ingestion.embeddings.embedding_models import EmbeddingResult
from app.ingestion.parsers.document_models import ParsedDocument
from app.ingestion.pipeline import IngestionPipeline
from app.ingestion.processors.chunker import Chunker, TextChunk
from app.ingestion.embeddings.embedding_generator import EmbeddingGenerator
from app.ingestion.persistence.chunk_repository import ChunkRepository


@pytest.fixture
def revision_id() -> uuid.UUID:
    return uuid.uuid4()


@pytest.fixture
def document() -> ParsedDocument:
    # The pipeline only checks the document's type and passes it to the
    # injected chunker. The mocked chunker does not inspect its contents.
    return ParsedDocument.__new__(ParsedDocument)


@pytest.fixture
def chunks() -> tuple[TextChunk, ...]:
    return (
        TextChunk(
            content="Arthas was the prince of Lordaeron.",
            chunk_index=0,
            section_path=("Characters", "Arthas"),
            token_count=10,
            metadata={"chunking_version": "1.0", "source_format": "wikitext"},
        ),
        TextChunk(
            content="He later became the Lich King.",
            chunk_index=1,
            section_path=("Characters", "Arthas"),
            token_count=9,
            metadata={"chunking_version": "1.0", "source_format": "wikitext"},
        ),
    )


@pytest.fixture
def embeddings() -> tuple[EmbeddingResult, ...]:
    vector = tuple(0.1 for _ in range(1536))
    return (
        EmbeddingResult(chunk_index=0, embedding=vector, model="text-embedding-3-small"),
        EmbeddingResult(chunk_index=1, embedding=vector, model="text-embedding-3-small"),
    )


@pytest.fixture
def dependencies(chunks, embeddings):
    chunker = Mock(spec=Chunker)
    chunker.chunk_document.return_value = chunks

    embedding_generator = Mock(spec=EmbeddingGenerator)
    embedding_generator.generate = AsyncMock(return_value=embeddings)

    chunk_repository = Mock(spec=ChunkRepository)

    pipeline = IngestionPipeline(
        chunker=chunker,
        embedding_generator=embedding_generator,
        chunk_repository=chunk_repository,
    )

    return pipeline, chunker, embedding_generator, chunk_repository


@pytest.mark.asyncio
async def test_process_chunks_generates_embeddings_and_persists(
    revision_id,
    document,
    chunks,
    embeddings,
    dependencies,
):
    pipeline, chunker, embedding_generator, chunk_repository = dependencies

    result = await pipeline.process(revision_id, document)

    chunker.chunk_document.assert_called_once_with(document)
    embedding_generator.generate.assert_awaited_once_with(chunks)
    chunk_repository.save_chunks.assert_called_once_with(
        revision_id=revision_id,
        chunks=chunks,
        embeddings=embeddings,
    )

    assert result.chunks == chunks
    assert result.embeddings == embeddings
    assert result.persisted_count == len(chunks)


@pytest.mark.asyncio
async def test_empty_chunks_preserve_previous_persisted_chunks(
    revision_id,
    document,
    dependencies,
):
    pipeline, chunker, embedding_generator, chunk_repository = dependencies
    chunker.chunk_document.return_value = ()

    result = await pipeline.process(revision_id, document)

    assert result.chunks == ()
    assert result.embeddings == ()
    assert result.persisted_count == 0
    embedding_generator.generate.assert_not_awaited()
    chunk_repository.save_chunks.assert_not_called()


@pytest.mark.asyncio
async def test_embedding_failure_does_not_persist_chunks(
    revision_id,
    document,
    dependencies,
):
    pipeline, _, embedding_generator, chunk_repository = dependencies
    embedding_generator.generate.side_effect = RuntimeError("Embedding API failed")

    with pytest.raises(RuntimeError, match="Embedding API failed"):
        await pipeline.process(revision_id, document)

    chunk_repository.save_chunks.assert_not_called()


@pytest.mark.asyncio
async def test_repository_failure_is_propagated(
    revision_id,
    document,
    dependencies,
):
    pipeline, _, _, chunk_repository = dependencies
    chunk_repository.save_chunks.side_effect = RuntimeError("Database write failed")

    with pytest.raises(RuntimeError, match="Database write failed"):
        await pipeline.process(revision_id, document)


@pytest.mark.asyncio
async def test_rejects_invalid_revision_id_without_processing_document(
    document,
    dependencies,
):
    pipeline, chunker, embedding_generator, chunk_repository = dependencies

    with pytest.raises(TypeError, match="revision_id must be a UUID"):
        await pipeline.process("not-a-uuid", document)

    chunker.chunk_document.assert_not_called()
    embedding_generator.generate.assert_not_awaited()
    chunk_repository.save_chunks.assert_not_called()


@pytest.mark.asyncio
async def test_rejects_invalid_document(
    revision_id,
    dependencies,
):
    pipeline, chunker, embedding_generator, chunk_repository = dependencies

    with pytest.raises(TypeError, match="document must be a ParsedDocument instance"):
        await pipeline.process(revision_id, "not-a-document")

    chunker.chunk_document.assert_not_called()
    embedding_generator.generate.assert_not_awaited()
    chunk_repository.save_chunks.assert_not_called()


@pytest.mark.asyncio
async def test_pipeline_passes_revision_and_chunk_data_unchanged(
    revision_id,
    document,
    chunks,
    embeddings,
    dependencies,
):
    pipeline, chunker, embedding_generator, chunk_repository = dependencies

    await pipeline.process(revision_id, document)

    assert chunker.mock_calls == [call.chunk_document(document)]
    embedding_generator.generate.assert_awaited_once_with(chunks)
    saved_kwargs = chunk_repository.save_chunks.call_args.kwargs
    assert saved_kwargs["revision_id"] == revision_id
    assert saved_kwargs["chunks"] is chunks
    assert saved_kwargs["embeddings"] is embeddings
