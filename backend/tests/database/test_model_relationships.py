
from datetime import datetime, timezone

from sqlalchemy import delete, func, select

from app.database.models.source import Source
from app.database.models.source_revision import SourceRevision
from app.database.models.document_chunk import DocumentChunk


def create_source():
    return Source(
        title="Arthas Menethil",
        source_type="wiki",
        source_key="test-arthas-menethil",
        url="https://warcraft.wiki.gg/wiki/Arthas_Menethil",
    )


def create_revision():
    return SourceRevision(
        wiki_revision_id=123456,
        parent_revision_id=123455,
        revision_timestamp=datetime.now(timezone.utc),
        content_size=1000,
        content_hash="a" * 64,
        content_model="wikitext",
        content_format="text/x-wiki",
        content="'''Arthas Menethil''' was...",
    )


def create_chunk():
    return DocumentChunk(
        chunk_index=0,
        content="Arthas Menethil was the prince of Lordaeron.",
        content_hash="b" * 64,
        token_count=10,
    )


def test_source_has_multiple_revisions(db_session):
    source = create_source()

    revision_one = create_revision()
    revision_two = create_revision()
    revision_two.wiki_revision_id = 123457

    source.revisions.extend([revision_one, revision_two])

    db_session.add(source)
    db_session.flush()

    assert len(source.revisions) == 2
    assert revision_one.source is source
    assert revision_two.source is source


def test_revision_has_multiple_chunks(db_session):
    source = create_source()
    revision = create_revision()

    chunk_one = create_chunk()
    chunk_two = create_chunk()
    chunk_two.chunk_index = 1

    revision.chunks.extend([chunk_one, chunk_two])
    source.revisions.append(revision)

    db_session.add(source)
    db_session.flush()

    assert len(revision.chunks) == 2
    assert chunk_one.revision is revision
    assert chunk_two.revision is revision


def test_delete_revision_removes_its_chunks(db_session):
    source = create_source()
    revision = create_revision()
    chunk = create_chunk()

    revision.chunks.append(chunk)
    source.revisions.append(revision)

    db_session.add(source)
    db_session.flush()

    revision_id = revision.id

    db_session.execute(
        delete(SourceRevision).where(
            SourceRevision.id == revision_id
        )
    )

    remaining_chunks = db_session.scalar(
        select(func.count())
        .select_from(DocumentChunk)
        .where(DocumentChunk.revision_id == revision_id)
    )

    assert remaining_chunks == 0


def test_delete_source_removes_revisions_and_chunks(db_session):
    source = create_source()
    revision = create_revision()
    chunk = create_chunk()

    revision.chunks.append(chunk)
    source.revisions.append(revision)

    db_session.add(source)
    db_session.flush()

    source_id = source.id

    db_session.execute(
        delete(Source).where(Source.id == source_id)
    )

    remaining_revisions = db_session.scalar(
        select(func.count())
        .select_from(SourceRevision)
        .where(SourceRevision.source_id == source_id)
    )

    remaining_chunks = db_session.scalar(
        select(func.count())
        .select_from(DocumentChunk)
        .join(
            SourceRevision,
            DocumentChunk.revision_id == SourceRevision.id
        )
        .where(SourceRevision.source_id == source_id)
    )

    assert remaining_revisions == 0
    assert remaining_chunks == 0
