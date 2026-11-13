
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.ingestion.embeddings.embedding_generator import EmbeddingGenerator
from app.ingestion.processors.chunker import TextChunk


def make_chunk(
    content: str = "Warcraft lore content",
    chunk_index: int = 0,
) -> TextChunk:
    return TextChunk(
        content=content,
        chunk_index=chunk_index,
        section_path=("History",),
        token_count=10,
        metadata={},
    )


def make_embedding_item(
    index: int,
    embedding: list[float] | None = None,
) -> SimpleNamespace:
    return SimpleNamespace(
        index=index,
        embedding=embedding if embedding is not None else [0.1, 0.2, 0.3],
    )


def make_response(
    data: list | None = None,
) -> SimpleNamespace:
    return SimpleNamespace(data=data if data is not None else [])


def make_client(response=None) -> MagicMock:
    client = MagicMock()
    client.embeddings.create = AsyncMock(
        return_value=response or make_response()
    )
    client.close = AsyncMock()
    return client


@pytest.fixture
def client():
    return make_client()


@pytest.fixture
def generator(client):
    return EmbeddingGenerator(
        client=client,
        model="text-embedding-3-small",
        dimensions=3,
        batch_size=2,
    )


def test_initializes_with_default_configuration(client):
    generator = EmbeddingGenerator(client=client)

    assert generator.dimensions == 1536
    assert generator.batch_size == 100
    assert generator.model


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"dimensions": 0}, "dimensions"),
        ({"dimensions": -1}, "dimensions"),
        ({"dimensions": True}, "dimensions"),
        ({"dimensions": 1.5}, "dimensions"),
        ({"batch_size": 0}, "batch_size"),
        ({"batch_size": -1}, "batch_size"),
        ({"batch_size": True}, "batch_size"),
        ({"batch_size": 1.5}, "batch_size"),
        ({"model": ""}, "model"),
        ({"model": " "}, "model"),
    ],
)
def test_rejects_invalid_configuration(client, kwargs, message):
    with pytest.raises(ValueError, match=message):
        EmbeddingGenerator(client=client, **kwargs)


@pytest.mark.asyncio
async def test_returns_empty_tuple_without_calling_api(generator, client):
    result = await generator.generate(())

    assert result == ()
    client.embeddings.create.assert_not_awaited()


@pytest.mark.asyncio
async def test_generates_single_embedding(generator, client):
    client.embeddings.create.return_value = make_response(
        [make_embedding_item(0)]
    )

    result = await generator.generate((make_chunk(),))

    assert len(result) == 1
    assert result[0].chunk_index == 0
    assert result[0].embedding == (0.1, 0.2, 0.3)
    assert result[0].model == "text-embedding-3-small"

    client.embeddings.create.assert_awaited_once_with(
        model="text-embedding-3-small",
        input=["Warcraft lore content"],
        dimensions=3,
    )


@pytest.mark.asyncio
async def test_preserves_chunk_indexes(generator, client):
    chunks = (
        make_chunk("First content", 5),
        make_chunk("Second content", 8),
    )

    client.embeddings.create.return_value = make_response(
        [
            make_embedding_item(0, [0.1, 0.2, 0.3]),
            make_embedding_item(1, [0.4, 0.5, 0.6]),
        ]
    )

    result = await generator.generate(chunks)

    assert [item.chunk_index for item in result] == [5, 8]


@pytest.mark.asyncio
async def test_processes_multiple_batches_sequentially(generator, client):
    chunks = (
        make_chunk("First", 0),
        make_chunk("Second", 1),
        make_chunk("Third", 2),
        make_chunk("Fourth", 3),
        make_chunk("Fifth", 4),
    )

    client.embeddings.create.side_effect = [
        make_response([
            make_embedding_item(0),
            make_embedding_item(1),
        ]),
        make_response([
            make_embedding_item(0),
            make_embedding_item(1),
        ]),
        make_response([
            make_embedding_item(0),
        ]),
    ]

    result = await generator.generate(chunks)

    assert len(result) == 5
    assert [item.chunk_index for item in result] == [0, 1, 2, 3, 4]
    assert client.embeddings.create.await_count == 3


@pytest.mark.asyncio
async def test_preserves_order_when_api_returns_items_out_of_order(
    generator,
    client,
):
    chunks = (
        make_chunk("First", 10),
        make_chunk("Second", 20),
    )

    client.embeddings.create.return_value = make_response([
        make_embedding_item(1, [0.4, 0.5, 0.6]),
        make_embedding_item(0, [0.1, 0.2, 0.3]),
    ])

    result = await generator.generate(chunks)

    assert [item.chunk_index for item in result] == [10, 20]
    assert result[0].embedding == (0.1, 0.2, 0.3)
    assert result[1].embedding == (0.4, 0.5, 0.6)


@pytest.mark.asyncio
async def test_rejects_non_tuple_input(generator):
    with pytest.raises(TypeError, match="tuple"):
        await generator.generate([make_chunk()])


@pytest.mark.asyncio
async def test_rejects_invalid_chunk_type(generator):
    with pytest.raises(TypeError, match="TextChunk"):
        await generator.generate(("invalid chunk",))


@pytest.mark.asyncio
async def test_rejects_empty_chunk_content(generator):
    with pytest.raises(ValueError, match="empty or invalid"):
        await generator.generate((make_chunk("   "),))


@pytest.mark.asyncio
async def test_rejects_duplicate_chunk_indexes(generator):
    chunks = (
        make_chunk("First", 1),
        make_chunk("Second", 1),
    )

    with pytest.raises(ValueError, match="unique"):
        await generator.generate(chunks)


@pytest.mark.asyncio
async def test_rejects_invalid_chunk_index(generator):
    chunk = make_chunk()
    invalid_chunk = TextChunk(
        content=chunk.content,
        chunk_index=True,
        section_path=chunk.section_path,
        token_count=chunk.token_count,
        metadata=chunk.metadata,
    )

    with pytest.raises(ValueError, match="chunk_index"):
        await generator.generate((invalid_chunk,))


@pytest.mark.asyncio
async def test_rejects_response_with_wrong_item_count(generator, client):
    client.embeddings.create.return_value = make_response([
        make_embedding_item(0),
    ])

    chunks = (
        make_chunk("First", 0),
        make_chunk("Second", 1),
    )

    with pytest.raises(ValueError, match="count"):
        await generator.generate(chunks)


@pytest.mark.asyncio
async def test_rejects_invalid_response_index(generator, client):
    client.embeddings.create.return_value = make_response([
        make_embedding_item(5),
    ])

    with pytest.raises(ValueError, match="invalid embedding index"):
        await generator.generate((make_chunk(),))


@pytest.mark.asyncio
async def test_rejects_duplicate_response_indexes(generator, client):
    client.embeddings.create.return_value = make_response([
        make_embedding_item(0),
        make_embedding_item(0),
    ])

    chunks = (
        make_chunk("First", 0),
        make_chunk("Second", 1),
    )

    with pytest.raises(ValueError, match="duplicate"):
        await generator.generate(chunks)


@pytest.mark.asyncio
async def test_rejects_wrong_embedding_dimensions(generator, client):
    client.embeddings.create.return_value = make_response([
        make_embedding_item(0, [0.1, 0.2]),
    ])

    with pytest.raises(ValueError, match="dimensions"):
        await generator.generate((make_chunk(),))


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "embedding",
    [
        [0.1, float("nan"), 0.3],
        [0.1, float("inf"), 0.3],
        [0.1, float("-inf"), 0.3],
        [0.1, "invalid", 0.3],
        [0.1, True, 0.3],
    ],
)
async def test_rejects_invalid_embedding_values(
    generator,
    client,
    embedding,
):
    client.embeddings.create.return_value = make_response([
        make_embedding_item(0, embedding),
    ])

    with pytest.raises(ValueError, match="finite numbers"):
        await generator.generate((make_chunk(),))


@pytest.mark.asyncio
async def test_propagates_api_errors(generator, client):
    client.embeddings.create.side_effect = RuntimeError("API failure")

    with pytest.raises(RuntimeError, match="API failure"):
        await generator.generate((make_chunk(),))


@pytest.mark.asyncio
async def test_does_not_close_injected_client(generator, client):
    await generator.close()

    client.close.assert_not_awaited()


@pytest.mark.asyncio
async def test_closes_internally_created_client(monkeypatch):
    internal_client = make_client()

    monkeypatch.setattr(
        "app.ingestion.embeddings.embedding_generator.AsyncOpenAI",
        lambda **kwargs: internal_client,
    )

    generator = EmbeddingGenerator(
        model="text-embedding-3-small",
    )

    await generator.close()

    internal_client.close.assert_awaited_once()
