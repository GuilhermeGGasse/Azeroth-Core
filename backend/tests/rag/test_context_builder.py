
from uuid import uuid4

import pytest

from app.orchestrate.context.context_builder import ContextBuilder
from app.orchestrate.schemas.retrieval import RetrievedChunk


@pytest.fixture
def context_builder():
    return ContextBuilder()


@pytest.fixture
def sample_chunk():
    return RetrievedChunk(
        chunk_id=uuid4(),
        revision_id=uuid4(),
        content="Theramore was an important human settlement in Kalimdor.",
        section_path=("History", "Theramore"),
        similarity=0.85,
        source_title="Theramore Isle",
        source_key="warcraft-wiki:page:542475",
        source_url="https://warcraft.wiki.gg/wiki/Theramore_Isle",
    )


def test_build_returns_empty_string_when_no_chunks(context_builder):
    result = context_builder.build([])

    assert result == ""


def test_build_formats_single_chunk(context_builder, sample_chunk):
    result = context_builder.build([sample_chunk])

    assert "[SOURCE 1]" in result
    assert "Title: Theramore Isle" in result
    assert "Source key: warcraft-wiki:page:542475" in result
    assert "Section: History > Theramore" in result
    assert "Similarity: 0.8500" in result
    assert "URL: https://warcraft.wiki.gg/wiki/Theramore_Isle" in result
    assert sample_chunk.content in result


def test_build_formats_multiple_chunks(context_builder, sample_chunk):
    second_chunk = RetrievedChunk(
        chunk_id=uuid4(),
        revision_id=uuid4(),
        content="Theramore was destroyed during the conflict.",
        section_path=("History", "Destruction"),
        similarity=0.78,
        source_title="Theramore Isle",
        source_key="warcraft-wiki:page:542475",
        source_url="https://warcraft.wiki.gg/wiki/Theramore_Isle",
    )

    result = context_builder.build([sample_chunk, second_chunk])

    assert "[SOURCE 1]" in result
    assert "[SOURCE 2]" in result
    assert sample_chunk.content in result
    assert second_chunk.content in result


def test_build_preserves_chunk_order(context_builder):
    chunks = [
        RetrievedChunk(
            chunk_id=uuid4(),
            revision_id=uuid4(),
            content=f"Content {index}",
            section_path=("History",),
            similarity=similarity,
            source_title="Theramore Isle",
            source_key="warcraft-wiki:page:542475",
            source_url=None,
        )
        for index, similarity in enumerate((0.90, 0.80, 0.70), start=1)
    ]

    result = context_builder.build(chunks)

    assert result.index("Content 1") < result.index("Content 2")
    assert result.index("Content 2") < result.index("Content 3")


def test_build_handles_empty_section_path(context_builder):
    chunk = RetrievedChunk(
        chunk_id=uuid4(),
        revision_id=uuid4(),
        content="General information about Theramore.",
        section_path=(),
        similarity=0.75,
        source_title="Theramore Isle",
        source_key="warcraft-wiki:page:542475",
        source_url=None,
    )

    result = context_builder.build([chunk])

    assert "Section: Not specified" in result


def test_build_handles_missing_source_url(context_builder):
    chunk = RetrievedChunk(
        chunk_id=uuid4(),
        revision_id=uuid4(),
        content="Some historical information.",
        section_path=("History",),
        similarity=0.72,
        source_title="Theramore Isle",
        source_key="warcraft-wiki:page:542475",
        source_url=None,
    )

    result = context_builder.build([chunk])

    assert "URL: Not available" in result


def test_build_separates_sources(context_builder, sample_chunk):
    second_chunk = RetrievedChunk(
        chunk_id=uuid4(),
        revision_id=uuid4(),
        content="Additional historical information.",
        section_path=("History",),
        similarity=0.70,
        source_title="Theramore Isle",
        source_key="warcraft-wiki:page:542475",
        source_url=None,
    )

    result = context_builder.build([sample_chunk, second_chunk])

    assert "\n\n" in result


def test_build_preserves_similarity_precision(context_builder, sample_chunk):
    result = context_builder.build([sample_chunk])

    assert "Similarity: 0.8500" in result


def test_build_preserves_original_content(context_builder, sample_chunk):
    result = context_builder.build([sample_chunk])

    assert sample_chunk.content in result


def test_build_does_not_modify_original_chunks(context_builder, sample_chunk):
    original_content = sample_chunk.content
    original_similarity = sample_chunk.similarity

    context_builder.build([sample_chunk])

    assert sample_chunk.content == original_content
    assert sample_chunk.similarity == original_similarity
