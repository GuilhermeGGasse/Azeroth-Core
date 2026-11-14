
import hashlib
import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import select

from app.database.models.source import Source
from app.database.models.source_revision import SourceRevision
from app.ingestion.persistence.source_revision_repository import (
    RevisionContentConflictError,
    SourceRevisionRepository,
)


@pytest.fixture
def source(db_session):
    source = Source(
        title="Theramore Isle",
        source_type="wiki",
        source_key=f"warcraft-wiki:test:{uuid.uuid4()}",
        url="https://warcraft.wiki.gg/wiki/Theramore_Isle",
        language="en",
        status="pending",
    )

    db_session.add(source)
    db_session.flush()

    return source


@pytest.fixture
def repository(db_session):
    return SourceRevisionRepository(db_session)


@pytest.fixture
def revision_data(source):
    content = "Theramore Isle is a location in Warcraft."

    return {
        "source_id": source.id,
        "wiki_revision_id": 123456,
        "parent_revision_id": 123455,
        "revision_timestamp": datetime(
            2026, 1, 15, 12, 30, tzinfo=timezone.utc
        ),
        "revision_user": "TestUser",
        "comment": "Updated page content",
        "content_size": len(content),
        "wiki_sha1": "a" * 40,
        "content_hash": hashlib.sha256(content.encode("utf-8")).hexdigest(),
        "content_model": "wikitext",
        "content_format": "text/x-wiki",
        "content": content,
        "metadata_": {"collector": "test"},
    }


# ---------------------------------------------------------------------------
# Creation
# ---------------------------------------------------------------------------


def test_create_revision(repository, db_session, revision_data):
    revision = repository.create(**revision_data)

    assert isinstance(revision, SourceRevision)
    assert revision.id is not None
    assert revision.source_id == revision_data["source_id"]
    assert revision.wiki_revision_id == revision_data["wiki_revision_id"]
    assert revision.parent_revision_id == revision_data["parent_revision_id"]
    assert revision.revision_timestamp == revision_data["revision_timestamp"]
    assert revision.revision_user == revision_data["revision_user"]
    assert revision.comment == revision_data["comment"]
    assert revision.content_size == revision_data["content_size"]
    assert revision.wiki_sha1 == revision_data["wiki_sha1"]
    assert revision.content_hash == revision_data["content_hash"]
    assert revision.content_model == revision_data["content_model"]
    assert revision.content_format == revision_data["content_format"]
    assert revision.content == revision_data["content"]
    assert revision.metadata_ == revision_data["metadata_"]

    persisted = db_session.get(SourceRevision, revision.id)

    assert persisted is not None
    assert persisted.wiki_revision_id == revision_data["wiki_revision_id"]


def test_create_revision_with_optional_fields_as_none(
    repository,
    revision_data,
):
    revision_data.update(
        parent_revision_id=None,
        revision_user=None,
        comment=None,
        wiki_sha1=None,
        metadata_=None,
    )

    revision = repository.create(**revision_data)

    assert revision.parent_revision_id is None
    assert revision.revision_user is None
    assert revision.comment is None
    assert revision.wiki_sha1 is None
    assert revision.metadata_ == {}


def test_create_revision_with_empty_content(repository, revision_data):
    revision_data["content"] = ""
    revision_data["content_size"] = 0
    revision_data["content_hash"] = hashlib.sha256(b"").hexdigest()

    revision = repository.create(**revision_data)

    assert revision.content == ""
    assert revision.content_size == 0


# ---------------------------------------------------------------------------
# Retrieval
# ---------------------------------------------------------------------------


def test_get_by_id_returns_revision(repository, revision_data):
    created = repository.create(**revision_data)

    result = repository.get_by_id(created.id)

    assert result is created


def test_get_by_id_returns_none_when_not_found(repository):
    result = repository.get_by_id(uuid.uuid4())

    assert result is None


def test_get_by_id_rejects_non_uuid(repository):
    with pytest.raises(TypeError, match="revision_id must be a UUID"):
        repository.get_by_id("invalid-id")


def test_get_by_source_and_wiki_revision_returns_revision(
    repository,
    revision_data,
):
    created = repository.create(**revision_data)

    result = repository.get_by_source_and_wiki_revision(
        source_id=revision_data["source_id"],
        wiki_revision_id=revision_data["wiki_revision_id"],
    )

    assert result is created


def test_get_by_source_and_wiki_revision_returns_none_when_not_found(
    repository,
    source,
):
    result = repository.get_by_source_and_wiki_revision(
        source_id=source.id,
        wiki_revision_id=999999,
    )

    assert result is None


# ---------------------------------------------------------------------------
# Get or create
# ---------------------------------------------------------------------------


def test_get_or_create_creates_new_revision(repository, revision_data):
    revision, created = repository.get_or_create(**revision_data)

    assert isinstance(revision, SourceRevision)
    assert created is True
    assert revision.wiki_revision_id == revision_data["wiki_revision_id"]


def test_get_or_create_returns_existing_revision(
    repository,
    revision_data,
):
    original = repository.create(**revision_data)

    revision, created = repository.get_or_create(**revision_data)

    assert revision is original
    assert created is False


def test_get_or_create_is_idempotent(repository, revision_data):
    first_revision, first_created = repository.get_or_create(**revision_data)
    second_revision, second_created = repository.get_or_create(**revision_data)

    assert first_created is True
    assert second_created is False
    assert first_revision.id == second_revision.id


def test_get_or_create_does_not_overwrite_existing_metadata(
    repository,
    revision_data,
):
    original = repository.create(**revision_data)

    updated_data = {
        **revision_data,
        "metadata_": {"collector": "different-collector"},
        "comment": "Different comment",
    }

    revision, created = repository.get_or_create(**updated_data)

    assert created is False
    assert revision is original
    assert revision.metadata_ == {"collector": "test"}
    assert revision.comment == "Updated page content"


def test_get_or_create_raises_when_content_hash_differs(
    repository,
    revision_data,
):
    repository.create(**revision_data)

    conflicting_data = {
        **revision_data,
        "content_hash": hashlib.sha256(b"different content").hexdigest(),
    }

    with pytest.raises(RevisionContentConflictError):
        repository.get_or_create(**conflicting_data)


def test_get_or_create_validates_data_even_when_revision_exists(
    repository,
    revision_data,
):
    repository.create(**revision_data)

    invalid_data = {
        **revision_data,
        "content_size": -1,
    }

    with pytest.raises(ValueError, match="content_size"):
        repository.get_or_create(**invalid_data)


# ---------------------------------------------------------------------------
# Validation: identifiers
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "wiki_revision_id",
    [0, -1, 1.5, True, "123"],
)
def test_create_rejects_invalid_wiki_revision_id(
    repository,
    revision_data,
    wiki_revision_id,
):
    revision_data["wiki_revision_id"] = wiki_revision_id

    with pytest.raises(ValueError, match="wiki_revision_id"):
        repository.create(**revision_data)


@pytest.mark.parametrize(
    "parent_revision_id",
    [0, -1, 1.5, True, "123"],
)
def test_create_rejects_invalid_parent_revision_id(
    repository,
    revision_data,
    parent_revision_id,
):
    revision_data["parent_revision_id"] = parent_revision_id

    with pytest.raises(ValueError, match="parent_revision_id"):
        repository.create(**revision_data)


def test_create_rejects_invalid_source_id(repository, revision_data):
    revision_data["source_id"] = "invalid-uuid"

    with pytest.raises(TypeError, match="source_id must be a UUID"):
        repository.create(**revision_data)


# ---------------------------------------------------------------------------
# Validation: timestamp and size
# ---------------------------------------------------------------------------


def test_create_rejects_non_datetime_timestamp(repository, revision_data):
    revision_data["revision_timestamp"] = "2026-01-15T12:30:00Z"

    with pytest.raises(TypeError, match="revision_timestamp"):
        repository.create(**revision_data)


def test_create_rejects_naive_timestamp(repository, revision_data):
    revision_data["revision_timestamp"] = datetime(2026, 1, 15, 12, 30)

    with pytest.raises(ValueError, match="timezone-aware"):
        repository.create(**revision_data)


@pytest.mark.parametrize("content_size", [-1, 1.5, True, "100"])
def test_create_rejects_invalid_content_size(
    repository,
    revision_data,
    content_size,
):
    revision_data["content_size"] = content_size

    with pytest.raises(ValueError, match="content_size"):
        repository.create(**revision_data)


# ---------------------------------------------------------------------------
# Validation: hashes
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "content_hash",
    [
        None,
        "abc",
        "g" * 64,
        "a" * 63,
        "a" * 65,
    ],
)
def test_create_rejects_invalid_content_hash(
    repository,
    revision_data,
    content_hash,
):
    revision_data["content_hash"] = content_hash

    with pytest.raises((TypeError, ValueError), match="content_hash"):
        repository.create(**revision_data)


@pytest.mark.parametrize(
    "wiki_sha1",
    [
        123,
        "a" * 41,
    ],
)
def test_create_rejects_invalid_wiki_sha1(
    repository,
    revision_data,
    wiki_sha1,
):
    revision_data["wiki_sha1"] = wiki_sha1

    with pytest.raises((TypeError, ValueError), match="wiki_sha1"):
        repository.create(**revision_data)


# ---------------------------------------------------------------------------
# Validation: strings and metadata
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("content_model", ""),
        ("content_model", " " * 5),
        ("content_model", "x" * 51),
        ("content_format", ""),
        ("content_format", " " * 5),
        ("content_format", "x" * 101),
    ],
)
def test_create_rejects_invalid_required_strings(
    repository,
    revision_data,
    field,
    value,
):
    revision_data[field] = value

    with pytest.raises((TypeError, ValueError), match=field):
        repository.create(**revision_data)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("revision_user", 123),
        ("comment", 123),
    ],
)
def test_create_rejects_invalid_optional_strings(
    repository,
    revision_data,
    field,
    value,
):
    revision_data[field] = value

    with pytest.raises(TypeError, match=field):
        repository.create(**revision_data)


@pytest.mark.parametrize(
    "metadata",
    [
        [],
        "invalid",
        123,
    ],
)
def test_create_rejects_invalid_metadata(
    repository,
    revision_data,
    metadata,
):
    revision_data["metadata_"] = metadata

    with pytest.raises(TypeError, match="metadata_"):
        repository.create(**revision_data)


# ---------------------------------------------------------------------------
# Session behavior
# ---------------------------------------------------------------------------


def test_create_does_not_commit_session(
    repository,
    db_session,
    revision_data,
):
    revision = repository.create(**revision_data)

    assert revision in db_session
    assert db_session.in_transaction()


def test_repository_does_not_modify_existing_revision(
    repository,
    revision_data,
):
    original = repository.create(**revision_data)
    original_content = original.content
    original_hash = original.content_hash

    revision, created = repository.get_or_create(
        **{
            **revision_data,
            "content": "Modified content",
            "content_hash": original_hash,
        }
    )

    assert created is False
    assert revision.content == original_content
    assert revision.content_hash == original_hash
