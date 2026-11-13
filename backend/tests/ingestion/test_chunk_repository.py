
import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy.orm import Session

from app.database.models.source import Source
from app.database.models.source_revision import SourceRevision
from app.ingestion.embeddings.embedding_models import EmbeddingResult
from app.ingestion.persistence.chunk_repository import ChunkRepository
from app.ingestion.processors.chunker import TextChunk
from app.ingestion.processors.hasher import Hasher


EMBEDDING_DIMENSIONS = 1536


def make_chunk(
    content: str = "Warcraft lore content",
    chunk_index: int = 0,
    section_path: tuple[str, ...] = ("History",),
    metadata: dict | None = None,
) -> TextChunk:
    return TextChunk(
        content=content,
        chunk_index=chunk_index,
        section_path=section_path,
        token_count=10,
        metadata=metadata if metadata is not None else {
            "chunking_version": "1.0",
            "source_format": "wikitext",
        },
    )


def make_embedding(
    chunk_index: int = 0,
    value: float = 0.1,
    dimensions: int = EMBEDDING_DIMENSIONS,
    model: str = "text-embedding-3-small",
) -> EmbeddingResult:
    return EmbeddingResult(
        chunk_index=chunk_index,
        embedding=tuple(value for _ in range(dimensions)),
        model=model,
    )


def create_revision(session: Session) -> SourceRevision:
    source = Source(
        title="Test Warcraft Source",
        source_type="wiki",
        source_key=f"test-source:{uuid.uuid4()}",
        url="https://warcraft.wiki.gg/wiki/Test",
    )

    session.add(source)
    session.flush()

    revision = SourceRevision(
        source_id=source.id,
        wiki_revision_id=1,
        revision_timestamp=datetime.now(timezone.utc),
        content_size=100,
        content_hash="a" * 64,
        content_model="wikitext",
        content_format="text/x-wiki",
        content="Test source content",
    )

    session.add(revision)
    session.flush()

    return revision


@pytest.fixture
def revision(db_session):
    return create_revision(db_session)


@pytest.fixture
def repository(db_session):
    return ChunkRepository(db_session)


def test_saves_single_chunk(db_session, repository, revision):
    chunks = (make_chunk(),)
    embeddings = (make_embedding(),)

    repository.save_chunks(revision.id, chunks, embeddings)

    result = repository.get_by_revision(revision.id)

    assert len(result) == 1
    assert result[0].revision_id == revision.id
    assert result[0].chunk_index == 0
    assert result[0].content == "Warcraft lore content"
    assert result[0].token_count == 10
    assert len(result[0].embedding) == EMBEDDING_DIMENSIONS
    assert result[0].embedding_model == "text-embedding-3-small"


def test_saves_multiple_chunks(repository, revision):
    chunks = (
        make_chunk("First content", 0),
        make_chunk("Second content", 1),
        make_chunk("Third content", 2),
    )

    embeddings = (
        make_embedding(0, 0.1),
        make_embedding(1, 0.2),
        make_embedding(2, 0.3),
    )

    repository.save_chunks(revision.id, chunks, embeddings)

    result = repository.get_by_revision(revision.id)

    assert len(result) == 3
    assert [item.chunk_index for item in result] == [0, 1, 2]


def test_persists_content_hash(repository, revision):
    chunk = make_chunk("Content to hash")
    embedding = make_embedding()

    repository.save_chunks(
        revision.id,
        (chunk,),
        (embedding,),
    )

    result = repository.get_by_revision(revision.id)

    expected_hash = Hasher().hash_chunk(chunk.content)

    assert result[0].content_hash == expected_hash
    assert len(result[0].content_hash) == 64


def test_persists_section_path_and_metadata(repository, revision):
    chunk = make_chunk(
        content="Arthas history",
        section_path=("Characters", "Arthas", "History"),
        metadata={
            "chunking_version": "1.0",
            "source_format": "wikitext",
            "custom_field": "test",
        },
    )

    repository.save_chunks(
        revision.id,
        (chunk,),
        (make_embedding(),),
    )

    result = repository.get_by_revision(revision.id)

    assert result[0].section_path == [
        "Characters",
        "Arthas",
        "History",
    ]

    assert result[0].metadata_ == {
        "chunking_version": "1.0",
        "source_format": "wikitext",
        "custom_field": "test",
    }


def test_associates_embeddings_by_chunk_index(repository, revision):
    chunks = (
        make_chunk("First", 10),
        make_chunk("Second", 20),
    )

    embeddings = (
        make_embedding(20, 0.2),
        make_embedding(10, 0.1),
    )

    repository.save_chunks(revision.id, chunks, embeddings)

    result = repository.get_by_revision(revision.id)

    assert len(result) == 2
    assert result[0].chunk_index == 10
    assert result[0].embedding[0] == pytest.approx(0.1)
    assert result[1].chunk_index == 20
    assert result[1].embedding[0] == pytest.approx(0.2)


def test_returns_chunks_ordered_by_index(repository, revision):
    chunks = (
        make_chunk("Third", 3),
        make_chunk("First", 1),
        make_chunk("Second", 2),
    )

    embeddings = (
        make_embedding(3, 0.3),
        make_embedding(1, 0.1),
        make_embedding(2, 0.2),
    )

    repository.save_chunks(revision.id, chunks, embeddings)

    result = repository.get_by_revision(revision.id)

    assert [item.chunk_index for item in result] == [1, 2, 3]


def test_returns_empty_tuple_for_revision_without_chunks(
    repository,
    revision,
):
    result = repository.get_by_revision(revision.id)

    assert result == ()


def test_deletes_chunks_by_revision(repository, revision):
    chunks = (
        make_chunk("First", 0),
        make_chunk("Second", 1),
    )

    embeddings = (
        make_embedding(0),
        make_embedding(1),
    )

    repository.save_chunks(revision.id, chunks, embeddings)

    deleted_count = repository.delete_by_revision(revision.id)

    assert deleted_count == 2
    assert repository.get_by_revision(revision.id) == ()


def test_delete_returns_zero_when_no_chunks_exist(
    repository,
    revision,
):
    deleted_count = repository.delete_by_revision(revision.id)

    assert deleted_count == 0


def test_replaces_existing_chunks(repository, revision):
    original_chunks = (
        make_chunk("Original first", 0),
        make_chunk("Original second", 1),
    )

    original_embeddings = (
        make_embedding(0, 0.1),
        make_embedding(1, 0.2),
    )

    repository.save_chunks(
        revision.id,
        original_chunks,
        original_embeddings,
    )

    replacement_chunks = (
        make_chunk("Replacement content", 0),
    )

    replacement_embeddings = (
        make_embedding(0, 0.9),
    )

    repository.save_chunks(
        revision.id,
        replacement_chunks,
        replacement_embeddings,
    )

    result = repository.get_by_revision(revision.id)

    assert len(result) == 1
    assert result[0].content == "Replacement content"
    assert result[0].embedding[0] == pytest.approx(0.9)


def test_empty_input_removes_existing_chunks(repository, revision):
    repository.save_chunks(
        revision.id,
        (make_chunk(),),
        (make_embedding(),),
    )

    repository.save_chunks(revision.id, (), ())

    assert repository.get_by_revision(revision.id) == ()


def test_does_not_affect_other_revisions(
    db_session,
    repository,
):
    first_revision = create_revision(db_session)
    second_revision = create_revision(db_session)

    repository.save_chunks(
        first_revision.id,
        (make_chunk("First revision"),),
        (make_embedding(),),
    )

    repository.save_chunks(
        second_revision.id,
        (make_chunk("Second revision"),),
        (make_embedding(),),
    )

    repository.delete_by_revision(first_revision.id)

    assert repository.get_by_revision(first_revision.id) == ()

    second_result = repository.get_by_revision(second_revision.id)

    assert len(second_result) == 1
    assert second_result[0].content == "Second revision"


@pytest.mark.parametrize(
    "revision_id",
    ["invalid", None, 123],
)
def test_rejects_invalid_revision_id(repository, revision_id):
    with pytest.raises(TypeError, match="revision_id"):
        repository.get_by_revision(revision_id)


def test_rejects_non_tuple_chunks(repository, revision):
    with pytest.raises(TypeError, match="chunks"):
        repository.save_chunks(
            revision.id,
            [make_chunk()],
            (make_embedding(),),
        )


def test_rejects_non_tuple_embeddings(repository, revision):
    with pytest.raises(TypeError, match="embeddings"):
        repository.save_chunks(
            revision.id,
            (make_chunk(),),
            [make_embedding()],
        )


def test_rejects_different_number_of_chunks_and_embeddings(
    repository,
    revision,
):
    with pytest.raises(ValueError, match="same number"):
        repository.save_chunks(
            revision.id,
            (make_chunk(),),
            (),
        )


def test_rejects_duplicate_chunk_indexes(repository, revision):
    chunks = (
        make_chunk("First", 0),
        make_chunk("Second", 0),
    )

    with pytest.raises(ValueError, match="Chunk indexes must be unique"):
        repository.save_chunks(
            revision.id,
            chunks,
            (
                make_embedding(0),
                make_embedding(0),
            ),
        )


def test_rejects_duplicate_embedding_indexes(repository, revision):
    chunks = (
        make_chunk("First", 0),
        make_chunk("Second", 1),
    )

    embeddings = (
        make_embedding(0),
        make_embedding(0),
    )

    with pytest.raises(ValueError, match="Embedding indexes must be unique"):
        repository.save_chunks(revision.id, chunks, embeddings)


def test_rejects_mismatched_indexes(repository, revision):
    chunks = (
        make_chunk("First", 0),
        make_chunk("Second", 1),
    )

    embeddings = (
        make_embedding(0),
        make_embedding(5),
    )

    with pytest.raises(ValueError, match="do not match"):
        repository.save_chunks(revision.id, chunks, embeddings)


def test_rejects_invalid_embedding_dimensions(repository, revision):
    with pytest.raises(ValueError, match="1536 dimensions"):
        repository.save_chunks(
            revision.id,
            (make_chunk(),),
            (make_embedding(dimensions=3),),
        )


def test_rejects_empty_chunk_content(repository, revision):
    with pytest.raises(ValueError, match="empty or invalid content"):
        repository.save_chunks(
            revision.id,
            (make_chunk("   "),),
            (make_embedding(),),
        )


def test_rejects_invalid_chunk_token_count(repository, revision):
    chunk = TextChunk(
        content="Test content",
        chunk_index=0,
        section_path=("History",),
        token_count=-1,
        metadata={},
    )

    with pytest.raises(ValueError, match="token count"):
        repository.save_chunks(
            revision.id,
            (chunk,),
            (make_embedding(),),
        )


def test_rejects_invalid_section_path(repository, revision):
    chunk = TextChunk(
        content="Test content",
        chunk_index=0,
        section_path=["History"],
        token_count=10,
        metadata={},
    )

    with pytest.raises(ValueError, match="section path"):
        repository.save_chunks(
            revision.id,
            (chunk,),
            (make_embedding(),),
        )


def test_rejects_invalid_metadata(repository, revision):
    chunk = TextChunk(
        content="Test content",
        chunk_index=0,
        section_path=("History",),
        token_count=10,
        metadata=[],
    )

    with pytest.raises(ValueError, match="metadata"):
        repository.save_chunks(
            revision.id,
            (chunk,),
            (make_embedding(),),
        )


def test_invalid_input_does_not_replace_existing_chunks(
    repository,
    revision,
):
    repository.save_chunks(
        revision.id,
        (make_chunk("Original content"),),
        (make_embedding(),),
    )

    invalid_chunks = (
        make_chunk("Replacement first", 0),
        make_chunk("Replacement second", 1),
    )

    invalid_embeddings = (
        make_embedding(0),
    )

    with pytest.raises(ValueError, match="same number"):
        repository.save_chunks(
            revision.id,
            invalid_chunks,
            invalid_embeddings,
        )

    result = repository.get_by_revision(revision.id)

    assert len(result) == 1
    assert result[0].content == "Original content"


def test_rollback_restores_previous_chunks(
    db_session,
    repository,
    revision,
):
    repository.save_chunks(
        revision.id,
        (make_chunk("Original content"),),
        (make_embedding(),),
    )

    with pytest.raises(RuntimeError, match="simulated failure"):
        with db_session.begin_nested():
            repository.save_chunks(
                revision.id,
                (make_chunk("Replacement content"),),
                (make_embedding(value=0.9),),
            )

            raise RuntimeError("simulated failure")

    result = repository.get_by_revision(revision.id)

    assert len(result) == 1
    assert result[0].content == "Original content"
