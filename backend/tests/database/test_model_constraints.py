
import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import insert
from sqlalchemy.exc import IntegrityError

from app.database.models.source import Source
from app.database.models.source_revision import SourceRevision
from app.database.models.document_chunk import DocumentChunk


def create_source(**overrides):
    data = {
        "title": "Test Source",
        "source_type": "wiki",
        "source_key": f"test-{uuid.uuid4()}",
        "status": "pending",
    }
    data.update(overrides)
    return Source(**data)


def create_revision(source_id, **overrides):
    data = {
        "source_id": source_id,
        "wiki_revision_id": 123456,
        "parent_revision_id": 123455,
        "revision_timestamp": datetime.now(timezone.utc),
        "content_size": 1000,
        "content_hash": "a" * 64,
        "content_model": "wikitext",
        "content_format": "text/x-wiki",
        "content": "Test revision content",
    }
    data.update(overrides)
    return SourceRevision(**data)


def create_chunk(revision_id, **overrides):
    data = {
        "revision_id": revision_id,
        "chunk_index": 0,
        "content": "Test chunk content",
        "content_hash": "b" * 64,
        "token_count": 10,
    }
    data.update(overrides)
    return DocumentChunk(**data)


def assert_flush_fails(db_session, instance):
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.add(instance)
            db_session.flush()


def assert_statement_fails(db_session, statement):
    with pytest.raises(IntegrityError):
        with db_session.begin_nested():
            db_session.execute(statement)


def persist_source(db_session):
    source = create_source()
    db_session.add(source)
    db_session.flush()
    return source


def persist_revision(db_session, source_id):
    revision = create_revision(source_id)
    db_session.add(revision)
    db_session.flush()
    return revision


# SOURCE CONSTRAINTS

def test_source_rejects_duplicate_source_key(db_session):
    source = persist_source(db_session)

    duplicate = create_source(
        source_key=source.source_key
    )

    assert_flush_fails(db_session, duplicate)


@pytest.mark.parametrize(
    "source_type",
    ["invalid", "article", "website"],
)
def test_source_rejects_invalid_source_type(
    db_session,
    source_type,
):
    source = create_source(source_type=source_type)

    assert_flush_fails(db_session, source)


@pytest.mark.parametrize(
    "status",
    ["invalid", "deleted", "active"],
)
def test_source_rejects_invalid_status(db_session, status):
    source = create_source(status=status)

    assert_flush_fails(db_session, source)


def test_source_rejects_null_title(db_session):
    statement = insert(Source).values(
        title=None,
        source_type="wiki",
        source_key=f"test-{uuid.uuid4()}",
        status="pending",
    )

    assert_statement_fails(db_session, statement)


# SOURCE REVISION CONSTRAINTS

def test_revision_rejects_duplicate_wiki_revision_id(
    db_session,
):
    source = persist_source(db_session)

    revision = persist_revision(db_session, source.id)

    duplicate = create_revision(
        source_id=source.id,
        wiki_revision_id=revision.wiki_revision_id,
    )

    assert_flush_fails(db_session, duplicate)


def test_revision_rejects_negative_content_size(db_session):
    source = persist_source(db_session)

    revision = create_revision(
        source_id=source.id,
        content_size=-1,
    )

    assert_flush_fails(db_session, revision)


def test_revision_rejects_nonexistent_source(db_session):
    revision = create_revision(
        source_id=uuid.uuid4(),
    )

    assert_flush_fails(db_session, revision)


def test_revision_rejects_null_content(db_session):
    source = persist_source(db_session)

    statement = insert(SourceRevision).values(
        source_id=source.id,
        wiki_revision_id=123456,
        revision_timestamp=datetime.now(timezone.utc),
        content_size=1000,
        content_hash="a" * 64,
        content_model="wikitext",
        content_format="text/x-wiki",
        content=None,
    )

    assert_statement_fails(db_session, statement)


# DOCUMENT CHUNK CONSTRAINTS

def test_chunk_rejects_duplicate_chunk_index(db_session):
    source = persist_source(db_session)
    revision = persist_revision(db_session, source.id)

    chunk = create_chunk(revision.id)
    db_session.add(chunk)
    db_session.flush()

    duplicate = create_chunk(
        revision_id=revision.id,
        chunk_index=chunk.chunk_index,
    )

    assert_flush_fails(db_session, duplicate)


def test_chunk_rejects_nonexistent_revision(db_session):
    chunk = create_chunk(
        revision_id=uuid.uuid4(),
    )

    assert_flush_fails(db_session, chunk)


def test_chunk_rejects_null_content(db_session):
    source = persist_source(db_session)
    revision = persist_revision(db_session, source.id)

    statement = insert(DocumentChunk).values(
        revision_id=revision.id,
        chunk_index=0,
        content=None,
        content_hash="b" * 64,
    )

    assert_statement_fails(db_session, statement)
