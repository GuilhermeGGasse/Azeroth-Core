
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.orchestrate.retrieval.knowledge_retriever import KnowledgeRetriever
from app.orchestrate.schemas.retrieval import RetrievedChunk

from dataclasses import replace


@pytest.fixture
def embedding_generator():
    generator = MagicMock()
    generator.generate_query = AsyncMock(
        return_value=(0.1, 0.2, 0.3)
    )
    generator.close = AsyncMock()
    return generator


@pytest.fixture
def vector_retriever():
    return MagicMock()


@pytest.fixture
def retrieved_chunk():
    return RetrievedChunk(
        chunk_id="00000000-0000-0000-0000-000000000001",
        revision_id="00000000-0000-0000-0000-000000000002",
        content="Warcraft lore content",
        section_path=("History",),
        similarity=0.85,
        source_title="Warcraft History",
        source_key="warcraft-history",
        source_url="https://example.com/warcraft-history",
    )


@pytest.fixture
def retriever(embedding_generator, vector_retriever):
    return KnowledgeRetriever(
        session=MagicMock(),
        embedding_generator=embedding_generator,
        vector_retriever=vector_retriever,
    )


def test_initializes_with_injected_dependencies(
    retriever,
    embedding_generator,
    vector_retriever,
):
    assert retriever.embedding_generator is embedding_generator
    assert retriever.vector_retriever is vector_retriever
    assert retriever._owns_embedding_generator is False
    assert retriever._closed is False


@pytest.mark.asyncio
async def test_generates_embedding_and_retrieves_chunks(
    retriever,
    embedding_generator,
    vector_retriever,
    retrieved_chunk,
):
    vector_retriever.retrieve.return_value = [retrieved_chunk]

    result = await retriever.retrieve("  What happened in Warcraft?  ")

    embedding_generator.generate_query.assert_awaited_once_with(
        "What happened in Warcraft?"
    )

    vector_retriever.retrieve.assert_called_once_with(
        [0.1, 0.2, 0.3]
    )

    assert result == [retrieved_chunk]


@pytest.mark.asyncio
async def test_returns_empty_list_when_no_chunks_are_found(
    retriever,
    vector_retriever,
):
    vector_retriever.retrieve.return_value = []

    result = await retriever.retrieve("Warcraft history")

    assert result == []


@pytest.mark.asyncio
@pytest.mark.parametrize("query", ["", " ", "\n", "\t", None, 123])
async def test_rejects_invalid_query(
    retriever,
    embedding_generator,
    vector_retriever,
    query,
):
    with pytest.raises(ValueError, match="Query cannot be empty"):
        await retriever.retrieve(query)

    embedding_generator.generate_query.assert_not_awaited()
    vector_retriever.retrieve.assert_not_called()


@pytest.mark.asyncio
async def test_rejects_queries_after_close(
    retriever,
    embedding_generator,
    vector_retriever,
):
    await retriever.close()

    with pytest.raises(
        RuntimeError,
        match="KnowledgeRetriever is already closed",
    ):
        await retriever.retrieve("Warcraft history")

    embedding_generator.generate_query.assert_not_awaited()
    vector_retriever.retrieve.assert_not_called()


@pytest.mark.asyncio
async def test_does_not_close_injected_embedding_generator(
    retriever,
    embedding_generator,
):
    await retriever.close()

    embedding_generator.close.assert_not_awaited()


@pytest.mark.asyncio
async def test_close_is_idempotent(
    retriever,
    embedding_generator,
):
    await retriever.close()
    await retriever.close()

    assert retriever._closed is True
    embedding_generator.close.assert_not_awaited()


@pytest.mark.asyncio
async def test_closes_internally_created_embedding_generator(
    monkeypatch,
):
    internal_generator = MagicMock()
    internal_generator.generate_query = AsyncMock()
    internal_generator.close = AsyncMock()

    monkeypatch.setattr(
        "app.orchestrate.retrieval.knowledge_retriever.EmbeddingGenerator",
        lambda: internal_generator,
    )

    retriever = KnowledgeRetriever(
        session=MagicMock(),
    )

    assert retriever._owns_embedding_generator is True

    await retriever.close()

    internal_generator.close.assert_awaited_once()


@pytest.mark.asyncio
async def test_propagates_embedding_generation_errors(
    retriever,
    embedding_generator,
    vector_retriever,
):
    embedding_generator.generate_query.side_effect = RuntimeError(
        "Embedding API failure"
    )

    with pytest.raises(RuntimeError, match="Embedding API failure"):
        await retriever.retrieve("Warcraft history")

    vector_retriever.retrieve.assert_not_called()


@pytest.mark.asyncio
async def test_propagates_vector_retrieval_errors(
    retriever,
    embedding_generator,
    vector_retriever,
):
    vector_retriever.retrieve.side_effect = RuntimeError(
        "Vector retrieval failure"
    )

    with pytest.raises(RuntimeError, match="Vector retrieval failure"):
        await retriever.retrieve("Warcraft history")

    embedding_generator.generate_query.assert_awaited_once()


@pytest.mark.asyncio
async def test_retrieve_many_uses_all_queries(
    retriever,
    embedding_generator,
    vector_retriever,
    retrieved_chunk,
):
    queries = [
        "Thrall origins",
        "Thrall history",
        "Thrall major events",
    ]

    vector_retriever.retrieve.return_value = [retrieved_chunk]

    result = await retriever.retrieve_many(queries)

    assert embedding_generator.generate_query.await_count == 3
    assert vector_retriever.retrieve.call_count == 3

    for call in vector_retriever.retrieve.call_args_list:
        assert call.kwargs["top_k"] == 8

    assert result == [retrieved_chunk]


@pytest.mark.asyncio
async def test_retrieve_many_deduplicates_chunks(
    retriever,
    vector_retriever,
    retrieved_chunk,
):
    duplicate = replace(
        retrieved_chunk,
        similarity=0.95,
    )

    vector_retriever.retrieve.side_effect = [
        [retrieved_chunk],
        [duplicate],
    ]

    result = await retriever.retrieve_many(
        ["Query one", "Query two"]
    )

    assert len(result) == 1
    assert result[0].similarity == 0.95


@pytest.mark.asyncio
async def test_retrieve_many_orders_by_similarity(
    retriever,
    vector_retriever,
    retrieved_chunk,
):
    lower = replace(
        retrieved_chunk,
        chunk_id="chunk-lower",
        similarity=0.60,
    )

    higher = replace(
        retrieved_chunk,
        chunk_id="chunk-higher",
        similarity=0.95,
    )

    vector_retriever.retrieve.side_effect = [
        [lower],
        [higher],
    ]

    result = await retriever.retrieve_many(
        ["Query one", "Query two"]
    )

    assert [chunk.similarity for chunk in result] == [
        0.95,
        0.60,
    ]


@pytest.mark.asyncio
async def test_retrieve_many_handles_empty_results(
    retriever,
    vector_retriever,
):
    vector_retriever.retrieve.side_effect = [
        [],
        [],
    ]

    result = await retriever.retrieve_many(
        ["Query one", "Query two"]
    )

    assert result == []


@pytest.mark.asyncio
async def test_retrieve_many_rejects_invalid_query(
    retriever,
    embedding_generator,
    vector_retriever,
):
    with pytest.raises(ValueError, match="Query cannot be empty"):
        await retriever.retrieve_many(
            ["Valid query", " "]
        )

    embedding_generator.generate_query.assert_not_awaited()
    vector_retriever.retrieve.assert_not_called()


@pytest.mark.asyncio
async def test_retrieve_many_rejects_invalid_top_k(
    retriever,
):
    with pytest.raises(ValueError, match="top_k"):
        await retriever.retrieve_many(
            ["Warcraft history"],
            top_k=0,
        )