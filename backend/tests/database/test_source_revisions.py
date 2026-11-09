
import uuid
from datetime import datetime, timezone

from sqlalchemy import select

from app.database.models.source import Source
from app.database.models.source_revision import SourceRevision


def create_source():
    source = Source(
        title="Arthas Menethil",
        source_type="wiki",
        source_key=f"test-arthas-{uuid.uuid4()}",
        status="pending",
    )

    return source


def create_revision(
    source_id,
    wiki_revision_id,
    parent_revision_id,
    content,
    metadata=None,
):
    return SourceRevision(
        source_id=source_id,
        wiki_revision_id=wiki_revision_id,
        parent_revision_id=parent_revision_id,
        revision_timestamp=datetime.now(timezone.utc),
        content_size=len(content),
        content_hash="a" * 64,
        content_model="wikitext",
        content_format="text/x-wiki",
        content=content,
        metadata_=metadata or {},
    )


def persist_source(db_session):
    source = create_source()
    db_session.add(source)
    db_session.flush()

    return source


def test_source_can_store_multiple_revisions(db_session):
    source = persist_source(db_session)

    revisions = [
        create_revision(
            source.id,
            1001,
            1000,
            "First revision",
        ),
        create_revision(
            source.id,
            1002,
            1001,
            "Second revision",
        ),
        create_revision(
            source.id,
            1003,
            1002,
            "Third revision",
        ),
    ]

    db_session.add_all(revisions)
    db_session.flush()
    db_session.expunge_all()

    stored_revisions = db_session.scalars(
        select(SourceRevision)
        .where(SourceRevision.source_id == source.id)
        .order_by(SourceRevision.wiki_revision_id)
    ).all()

    assert len(stored_revisions) == 3

    assert [
        revision.wiki_revision_id
        for revision in stored_revisions
    ] == [1001, 1002, 1003]


def test_revision_can_be_retrieved_by_wiki_revision_id(
    db_session,
):
    source = persist_source(db_session)

    revision = create_revision(
        source.id,
        wiki_revision_id=2001,
        parent_revision_id=2000,
        content="Specific revision content",
    )

    db_session.add(revision)
    db_session.flush()
    db_session.expunge_all()

    stored_revision = db_session.scalar(
        select(SourceRevision).where(
            SourceRevision.source_id == source.id,
            SourceRevision.wiki_revision_id == 2001,
        )
    )

    assert stored_revision is not None
    assert stored_revision.wiki_revision_id == 2001
    assert stored_revision.content == "Specific revision content"


def test_revision_preserves_original_wikitext(db_session):
    source = persist_source(db_session)

    original_content = (
        "{{Infobox character\n"
        "| name = Arthas Menethil\n"
        "}}\n"
        "'''Arthas''' was the prince of [[Lordaeron]].\n"
        "<ref>Warcraft III: Reign of Chaos</ref>\n"
        "[[Category:Characters]]"
    )

    revision = create_revision(
        source.id,
        wiki_revision_id=3001,
        parent_revision_id=3000,
        content=original_content,
    )

    db_session.add(revision)
    db_session.flush()
    revision_id = revision.id
    db_session.expunge_all()

    stored_revision = db_session.get(
        SourceRevision,
        revision_id,
    )

    assert stored_revision is not None
    assert stored_revision.content == original_content
    assert stored_revision.content_size == len(original_content)


def test_revision_preserves_metadata(db_session):
    source = persist_source(db_session)

    original_metadata = {
        "collector": "PageCollector",
        "wiki": {
            "page_id": 148394,
            "namespace": 0,
        },
        "processing": {
            "status": "collected",
            "attempts": 1,
        },
        "tags": ["warcraft", "character"],
    }

    revision = create_revision(
        source.id,
        wiki_revision_id=4001,
        parent_revision_id=4000,
        content="Revision with metadata",
        metadata=original_metadata,
    )

    db_session.add(revision)
    db_session.flush()
    revision_id = revision.id
    db_session.expunge_all()

    stored_revision = db_session.get(
        SourceRevision,
        revision_id,
    )

    assert stored_revision is not None
    assert stored_revision.metadata_ == original_metadata


def test_new_revision_does_not_overwrite_previous_revision(
    db_session,
):
    source = persist_source(db_session)

    first_content = "Original revision content"
    second_content = "Updated revision content"

    first_revision = create_revision(
        source.id,
        wiki_revision_id=5001,
        parent_revision_id=5000,
        content=first_content,
    )

    db_session.add(first_revision)
    db_session.flush()

    second_revision = create_revision(
        source.id,
        wiki_revision_id=5002,
        parent_revision_id=5001,
        content=second_content,
    )

    db_session.add(second_revision)
    db_session.flush()
    db_session.expunge_all()

    stored_revisions = db_session.scalars(
        select(SourceRevision)
        .where(SourceRevision.source_id == source.id)
        .order_by(SourceRevision.wiki_revision_id)
    ).all()

    assert len(stored_revisions) == 2

    assert stored_revisions[0].wiki_revision_id == 5001
    assert stored_revisions[0].content == first_content

    assert stored_revisions[1].wiki_revision_id == 5002
    assert stored_revisions[1].content == second_content
    assert stored_revisions[1].parent_revision_id == 5001
