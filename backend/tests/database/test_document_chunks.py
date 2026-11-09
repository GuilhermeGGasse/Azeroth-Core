
from datetime import datetime, timezone
from uuid import uuid4

import pytest
from sqlalchemy import select

from app.database.models.document_chunk import DocumentChunk
from app.database.models.source import Source
from app.database.models.source_revision import SourceRevision


def create_source():
    return Source(
        title="Warcraft Lore Test",
        source_type="wiki",
        source_key=f"test-source-{uuid4()}",
        url="https://warcraft.wiki.gg/",
        language="en",
    )


def create_revision(source_id):
    content = "== History ==\nThe history of Azeroth."
    return SourceRevision(
        source_id=source_id,
        wiki_revision_id=10001,
        parent_revision_id=10000,
        revision_timestamp=datetime.now(timezone.utc),
        content_size=len(content),
        content_hash="a" * 64,
        content_model="wikitext",
        content_format="text/x-wiki",
        content=content,
        metadata_={},
    )


def create_chunk(revision_id, **overrides):
    values = {
        "revision_id": revision_id,
        "chunk_index": 0,
        "section_path": ["History", "Ancient History"],
        "content": "The history of Azeroth.",
        "content_hash": "b" * 64,
        "token_count": 120,
        "metadata_": {},
    }
    values.update(overrides)
    return DocumentChunk(**values)


def persist_revision(db_session):
    source = create_source()
    db_session.add(source)
    db_session.flush()

    revision = create_revision(source.id)
    db_session.add(revision)
    db_session.flush()

    return revision


def test_chunk_can_be_persisted_and_retrieved(db_session):
    revision = persist_revision(db_session)

    chunk = create_chunk(revision.id)
    db_session.add(chunk)
    db_session.commit()

    chunk_id = chunk.id
    db_session.expunge_all()

    stored_chunk = db_session.get(DocumentChunk, chunk_id)

    assert stored_chunk is not None
    assert stored_chunk.revision_id == revision.id
    assert stored_chunk.chunk_index == 0
    assert stored_chunk.content == "The history of Azeroth."
    assert stored_chunk.content_hash == "b" * 64


def test_chunk_preserves_section_path(db_session):
    revision = persist_revision(db_session)

    section_path = [
        "History",
        "Ancient History",
        "The Sundering",
    ]

    chunk = create_chunk(
        revision.id,
        section_path=section_path,
    )
    db_session.add(chunk)
    db_session.commit()

    chunk_id = chunk.id
    db_session.expunge_all()

    stored_chunk = db_session.get(DocumentChunk, chunk_id)

    assert stored_chunk.section_path == section_path


def test_chunk_preserves_token_count(db_session):
    revision = persist_revision(db_session)

    chunk = create_chunk(
        revision.id,
        token_count=256,
    )
    db_session.add(chunk)
    db_session.commit()

    chunk_id = chunk.id
    db_session.expunge_all()

    stored_chunk = db_session.get(DocumentChunk, chunk_id)

    assert stored_chunk.token_count == 256


def test_chunk_can_store_and_retrieve_embedding(db_session):
    revision = persist_revision(db_session)

    embedding = [
        (index % 10) / 10
        for index in range(1536)
    ]

    chunk = create_chunk(
        revision.id,
        embedding=embedding,
        embedding_model="text-embedding-3-small",
    )
    db_session.add(chunk)
    db_session.commit()

    chunk_id = chunk.id
    db_session.expunge_all()

    stored_chunk = db_session.get(DocumentChunk, chunk_id)

    assert stored_chunk.embedding is not None
    assert len(stored_chunk.embedding) == 1536
    assert list(stored_chunk.embedding) == pytest.approx(embedding)
    assert stored_chunk.embedding_model == "text-embedding-3-small"


def test_chunk_preserves_metadata(db_session):
    revision = persist_revision(db_session)

    metadata = {
        "processor": {
            "version": "1.0",
            "status": "completed",
        },
        "chunking": {
            "strategy": "recursive",
            "overlap": 50,
        },
        "tags": ["history", "azeroth"],
    }

    chunk = create_chunk(
        revision.id,
        metadata_=metadata,
    )
    db_session.add(chunk)
    db_session.commit()

    chunk_id = chunk.id
    db_session.expunge_all()

    stored_chunk = db_session.get(DocumentChunk, chunk_id)

    assert stored_chunk.metadata_ == metadata


def test_revision_can_be_retrieved_with_its_chunks(db_session):
    revision = persist_revision(db_session)

    chunks = [
        create_chunk(
            revision.id,
            chunk_index=index,
            content=f"Chunk content {index}",
            content_hash=f"{index + 1:064x}",
        )
        for index in range(3)
    ]

    db_session.add_all(chunks)
    db_session.commit()

    revision_id = revision.id
    db_session.expunge_all()

    stored_chunks = db_session.scalars(
        select(DocumentChunk)
        .where(DocumentChunk.revision_id == revision_id)
        .order_by(DocumentChunk.chunk_index)
    ).all()

    assert len(stored_chunks) == 3
    assert [chunk.chunk_index for chunk in stored_chunks] == [0, 1, 2]
    assert [chunk.content for chunk in stored_chunks] == [
        "Chunk content 0",
        "Chunk content 1",
        "Chunk content 2",
    ]
