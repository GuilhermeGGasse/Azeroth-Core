
import asyncio

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.database.models.document_chunk import DocumentChunk
from app.database.models.source_revision import SourceRevision
from app.database.models.source import Source
from app.ingestion.embeddings.embedding_generator import EmbeddingGenerator
from app.orchestrate.retrieval.vector_retriever import VectorRetriever
from app.orchestrate.schemas.retrieval import RetrievedChunk


THERAMORE_SOURCE_KEY = "warcraft-wiki:page:542475"

TEST_QUERY = (
    "Theramore Isle history, its importance, "
    "major events and its destruction"
)


# --------------------------------------------------
# Fixtures
# --------------------------------------------------

@pytest.fixture(scope="session")
def test_engine():
    database_url = settings.TEST_DATABASE_URL

    if not database_url:
        pytest.skip("TEST_DATABASE_URL is not configured")

    engine = create_engine(
        database_url,
        pool_pre_ping=True,
    )

    with engine.connect() as connection:
        database_name = connection.execute(
            text("SELECT current_database()")
        ).scalar_one()

        if database_name != "warcraft_lore_test":
            pytest.fail(
                f"Unsafe test database: {database_name}. "
                "Expected warcraft_lore_test."
            )

    yield engine

    engine.dispose()


@pytest.fixture
def db_session(test_engine):
    SessionFactory = sessionmaker(
        bind=test_engine,
        autoflush=False,
        autocommit=False,
    )

    session = SessionFactory()

    try:
        yield session
    finally:
        session.close()


@pytest.fixture(scope="session")
def query_embedding():
    if not settings.OPENAI_API_KEY:
        pytest.skip("OPENAI_API_KEY is not configured")

    async def generate():
        generator = EmbeddingGenerator()

        try:
            return await generator.generate_query(TEST_QUERY)
        finally:
            await generator.close()

    return asyncio.run(generate())


@pytest.fixture
def theramore_source(db_session):
    source = (
        db_session.query(Source)
        .filter(Source.source_key == THERAMORE_SOURCE_KEY)
        .first()
    )

    assert source is not None, (
        "Theramore Isle source was not found in the test database"
    )

    return source


# --------------------------------------------------
# Retrieval tests
# --------------------------------------------------

def test_retrieve_returns_relevant_chunks(
    db_session,
    query_embedding,
    theramore_source,
):
    retriever = VectorRetriever(
        session=db_session,
        top_k=5,
        min_similarity=0.0,
    )

    results = retriever.retrieve(list(query_embedding))

    assert isinstance(results, list)
    assert len(results) > 0
    assert len(results) <= 5

    assert all(
        isinstance(result, RetrievedChunk)
        for result in results
    )

    assert any(
        result.source_key == THERAMORE_SOURCE_KEY
        for result in results
    )


def test_results_are_ordered_by_similarity(
    db_session,
    query_embedding,
):
    retriever = VectorRetriever(
        session=db_session,
        top_k=10,
        min_similarity=0.0,
    )

    results = retriever.retrieve(list(query_embedding))

    similarities = [
        result.similarity
        for result in results
    ]

    assert similarities == sorted(
        similarities,
        reverse=True,
    )


def test_top_k_limits_results(
    db_session,
    query_embedding,
):
    top_k = 3

    retriever = VectorRetriever(
        session=db_session,
        top_k=top_k,
        min_similarity=0.0,
    )

    results = retriever.retrieve(list(query_embedding))

    assert len(results) <= top_k


def test_min_similarity_filters_results(
    db_session,
    query_embedding,
):
    threshold = 0.80

    retriever = VectorRetriever(
        session=db_session,
        top_k=10,
        min_similarity=threshold,
    )

    results = retriever.retrieve(list(query_embedding))

    assert all(
        result.similarity >= threshold
        for result in results
    )


def test_retrieved_chunks_contain_source_information(
    db_session,
    query_embedding,
):
    retriever = VectorRetriever(
        session=db_session,
        top_k=5,
        min_similarity=0.0,
    )

    results = retriever.retrieve(list(query_embedding))

    assert results

    for result in results:
        assert result.chunk_id is not None
        assert result.revision_id is not None
        assert result.content
        assert result.source_title
        assert result.source_key
        assert isinstance(result.section_path, tuple)
        assert isinstance(result.similarity, float)


# --------------------------------------------------
# Validation tests
# --------------------------------------------------

def test_rejects_invalid_embedding_dimensions(db_session):
    retriever = VectorRetriever(
        session=db_session,
    )

    with pytest.raises(ValueError):
        retriever.retrieve([0.1, 0.2, 0.3])


def test_rejects_non_finite_embedding_values(db_session):
    retriever = VectorRetriever(
        session=db_session,
    )

    invalid_embedding = [0.1] * 1536
    invalid_embedding[0] = float("nan")

    with pytest.raises(ValueError):
        retriever.retrieve(invalid_embedding)


def test_rejects_invalid_top_k(db_session):
    with pytest.raises(ValueError):
        VectorRetriever(
            session=db_session,
            top_k=0,
        )


def test_rejects_invalid_similarity_threshold(db_session):
    with pytest.raises(ValueError):
        VectorRetriever(
            session=db_session,
            min_similarity=1.5,
        )
