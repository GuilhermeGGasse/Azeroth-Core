
import pytest

from app.ingestion.embeddings.embedding_models import EmbeddingResult


def test_creates_valid_embedding_result():
    result = EmbeddingResult(
        chunk_index=0,
        embedding=(0.1, 0.2, 0.3),
        model="text-embedding-3-small",
    )

    assert result.chunk_index == 0
    assert result.embedding == (0.1, 0.2, 0.3)
    assert result.model == "text-embedding-3-small"


def test_rejects_negative_chunk_index():
    with pytest.raises(ValueError, match="chunk_index"):
        EmbeddingResult(
            chunk_index=-1,
            embedding=(0.1, 0.2),
            model="text-embedding-3-small",
        )


@pytest.mark.parametrize("chunk_index", [True, False])
def test_rejects_boolean_chunk_index(chunk_index):
    with pytest.raises(ValueError, match="chunk_index"):
        EmbeddingResult(
            chunk_index=chunk_index,
            embedding=(0.1, 0.2),
            model="text-embedding-3-small",
        )


def test_rejects_empty_embedding():
    with pytest.raises(ValueError, match="non-empty"):
        EmbeddingResult(
            chunk_index=0,
            embedding=(),
            model="text-embedding-3-small",
        )


def test_rejects_non_tuple_embedding():
    with pytest.raises(ValueError, match="non-empty"):
        EmbeddingResult(
            chunk_index=0,
            embedding=[0.1, 0.2],
            model="text-embedding-3-small",
        )


@pytest.mark.parametrize(
    "embedding",
    [
        (0.1, float("nan")),
        (0.1, float("inf")),
        (0.1, float("-inf")),
        (0.1, "invalid"),
        (0.1, True),
    ],
)
def test_rejects_invalid_embedding_values(embedding):
    with pytest.raises(ValueError, match="finite numbers"):
        EmbeddingResult(
            chunk_index=0,
            embedding=embedding,
            model="text-embedding-3-small",
        )


@pytest.mark.parametrize("model", ["", " ", None])
def test_rejects_invalid_model(model):
    with pytest.raises(ValueError, match="model"):
        EmbeddingResult(
            chunk_index=0,
            embedding=(0.1, 0.2),
            model=model,
        )


def test_embedding_result_is_immutable():
    result = EmbeddingResult(
        chunk_index=0,
        embedding=(0.1, 0.2),
        model="text-embedding-3-small",
    )

    with pytest.raises(AttributeError):
        result.chunk_index = 1


def test_embedding_result_uses_slots():
    result = EmbeddingResult(
        chunk_index=0,
        embedding=(0.1, 0.2),
        model="text-embedding-3-small",
    )

    assert not hasattr(result, "__dict__")
