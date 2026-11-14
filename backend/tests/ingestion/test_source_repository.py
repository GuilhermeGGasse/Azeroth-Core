
import uuid
from datetime import datetime, timezone

import pytest

from app.database.models.source import Source
from app.ingestion.persistence.source_repository import SourceRepository


def make_source_data(**overrides) -> dict:
    data = {
        "title": "Test Warcraft Source",
        "source_type": "wiki",
        "source_key": f"test-source:{uuid.uuid4()}",
        "url": "https://warcraft.wiki.gg/wiki/Test",
        "language": "en",
        "status": "pending",
        "metadata_": {
            "wiki": "Warcraft Wiki",
            "page_id": 12345,
        },
    }

    data.update(overrides)
    return data


@pytest.fixture
def repository(db_session):
    return SourceRepository(db_session)


# ----------------------------------------------------------------------
# Creation
# ----------------------------------------------------------------------


def test_creates_source(repository):
    data = make_source_data()

    source = repository.create(**data)

    assert isinstance(source, Source)
    assert source.id is not None
    assert source.title == data["title"]
    assert source.source_type == data["source_type"]
    assert source.source_key == data["source_key"]
    assert source.url == data["url"]
    assert source.language == data["language"]
    assert source.status == data["status"]
    assert source.metadata_ == data["metadata_"]


def test_creates_source_with_default_metadata(repository):
    data = make_source_data(metadata_=None)

    source = repository.create(**data)

    assert source.metadata_ == {}


def test_creates_source_with_nullable_fields(repository):
    data = make_source_data(
        url=None,
        language=None,
        content_hash=None,
        last_fetched_at=None,
    )

    source = repository.create(**data)

    assert source.url is None
    assert source.language is None
    assert source.content_hash is None
    assert source.last_fetched_at is None


def test_persists_source_in_session(repository, db_session):
    source = repository.create(**make_source_data())

    persisted = db_session.get(Source, source.id)

    assert persisted is not None
    assert persisted.source_key == source.source_key


# ----------------------------------------------------------------------
# Retrieval
# ----------------------------------------------------------------------


def test_gets_source_by_id(repository):
    source = repository.create(**make_source_data())

    result = repository.get_by_id(source.id)

    assert result is source


def test_returns_none_for_unknown_id(repository):
    result = repository.get_by_id(uuid.uuid4())

    assert result is None


@pytest.mark.parametrize(
    "source_id",
    ["invalid", None, 123],
)
def test_rejects_invalid_source_id(repository, source_id):
    with pytest.raises(TypeError, match="source_id"):
        repository.get_by_id(source_id)


def test_gets_source_by_source_key(repository):
    data = make_source_data()
    source = repository.create(**data)

    result = repository.get_by_source_key(data["source_key"])

    assert result is source


def test_returns_none_for_unknown_source_key(repository):
    result = repository.get_by_source_key("unknown-source")

    assert result is None


@pytest.mark.parametrize(
    "source_key",
    ["", "   ", None, 123],
)
def test_rejects_invalid_source_key(repository, source_key):
    with pytest.raises((TypeError, ValueError), match="source_key"):
        repository.get_by_source_key(source_key)


# ----------------------------------------------------------------------
# Get or create
# ----------------------------------------------------------------------


def test_get_or_create_creates_new_source(repository):
    data = make_source_data()

    source, created = repository.get_or_create(**data)

    assert isinstance(source, Source)
    assert created is True
    assert source.source_key == data["source_key"]


def test_get_or_create_returns_existing_source(repository):
    data = make_source_data()

    original = repository.create(**data)

    source, created = repository.get_or_create(**data)

    assert source is original
    assert created is False


def test_get_or_create_does_not_duplicate_source(repository):
    data = make_source_data()

    repository.get_or_create(**data)
    repository.get_or_create(**data)

    result = repository.get_by_source_key(data["source_key"])

    assert result is not None


def test_get_or_create_does_not_update_existing_source(repository):
    data = make_source_data()

    original = repository.create(**data)

    source, created = repository.get_or_create(
        title="Different title",
        source_type="wiki",
        source_key=data["source_key"],
    )

    assert source is original
    assert created is False
    assert source.title == data["title"]


def test_get_or_create_validates_data_when_source_exists(repository):
    data = make_source_data()
    repository.create(**data)

    with pytest.raises(ValueError, match="title"):
        repository.get_or_create(
            title="",
            source_type="wiki",
            source_key=data["source_key"],
        )


def test_get_or_create_rejects_invalid_source_type_when_source_exists(
    repository,
):
    data = make_source_data()
    repository.create(**data)

    with pytest.raises(ValueError, match="source_type"):
        repository.get_or_create(
            title="Test",
            source_type="invalid",
            source_key=data["source_key"],
        )


# ----------------------------------------------------------------------
# Update
# ----------------------------------------------------------------------


def test_updates_source_fields(repository):
    source = repository.create(**make_source_data())

    fetched_at = datetime.now(timezone.utc)

    updated = repository.update(
        source,
        title="Updated Warcraft Source",
        url="https://warcraft.wiki.gg/wiki/Updated",
        language="pt",
        status="completed",
        last_fetched_at=fetched_at,
    )

    assert updated is source
    assert source.title == "Updated Warcraft Source"
    assert source.url == "https://warcraft.wiki.gg/wiki/Updated"
    assert source.language == "pt"
    assert source.status == "completed"
    assert source.last_fetched_at == fetched_at


def test_updates_source_metadata(repository):
    source = repository.create(**make_source_data())

    new_metadata = {
        "wiki": "Warcraft Wiki",
        "page_id": 99999,
        "namespace": 0,
    }

    repository.update(source, metadata_=new_metadata)

    assert source.metadata_ == new_metadata


def test_update_returns_same_source_when_no_changes(repository):
    source = repository.create(**make_source_data())

    result = repository.update(source)

    assert result is source


def test_update_persists_changes_in_session(repository, db_session):
    source = repository.create(**make_source_data())

    repository.update(source, status="completed")

    db_session.flush()

    persisted = db_session.get(Source, source.id)

    assert persisted.status == "completed"


def test_update_rejects_non_source_instance(repository):
    with pytest.raises(TypeError, match="Source instance"):
        repository.update("invalid", title="Updated")


def test_update_rejects_unsupported_fields(repository):
    source = repository.create(**make_source_data())

    with pytest.raises(ValueError, match="Unsupported source fields"):
        repository.update(source, source_key="new-key")


def test_update_rejects_invalid_title(repository):
    source = repository.create(**make_source_data())

    with pytest.raises(ValueError, match="title"):
        repository.update(source, title="   ")


def test_update_rejects_invalid_source_type(repository):
    source = repository.create(**make_source_data())

    with pytest.raises(ValueError, match="source_type"):
        repository.update(source, source_type="invalid")


def test_update_rejects_invalid_status(repository):
    source = repository.create(**make_source_data())

    with pytest.raises(ValueError, match="status"):
        repository.update(source, status="unknown")


def test_update_rejects_invalid_metadata(repository):
    source = repository.create(**make_source_data())

    with pytest.raises(TypeError, match="metadata_"):
        repository.update(source, metadata_=[])


def test_update_rejects_invalid_language(repository):
    source = repository.create(**make_source_data())

    with pytest.raises(ValueError, match="10 characters"):
        repository.update(source, language="english-language")


def test_update_rejects_invalid_last_fetched_at(repository):
    source = repository.create(**make_source_data())

    with pytest.raises(TypeError, match="last_fetched_at"):
        repository.update(source, last_fetched_at="invalid")


# ----------------------------------------------------------------------
# Creation validation
# ----------------------------------------------------------------------


def test_create_rejects_empty_title(repository):
    data = make_source_data(title="")

    with pytest.raises(ValueError, match="title"):
        repository.create(**data)


def test_create_rejects_empty_source_key(repository):
    data = make_source_data(source_key=" ")

    with pytest.raises(ValueError, match="source_key"):
        repository.create(**data)


@pytest.mark.parametrize(
    "source_type",
    ["invalid", "", None],
)
def test_create_rejects_invalid_source_type(repository, source_type):
    data = make_source_data(source_type=source_type)

    with pytest.raises((TypeError, ValueError), match="source_type"):
        repository.create(**data)


@pytest.mark.parametrize(
    "status",
    ["unknown", "", None],
)
def test_create_rejects_invalid_status(repository, status):
    data = make_source_data(status=status)

    with pytest.raises((TypeError, ValueError), match="status"):
        repository.create(**data)


def test_create_rejects_invalid_metadata(repository):
    data = make_source_data(metadata_=[])

    with pytest.raises(TypeError, match="metadata_"):
        repository.create(**data)


def test_create_rejects_invalid_url(repository):
    data = make_source_data(url=123)

    with pytest.raises(TypeError, match="url"):
        repository.create(**data)


def test_create_rejects_invalid_language(repository):
    data = make_source_data(language="english-language")

    with pytest.raises(ValueError, match="10 characters"):
        repository.create(**data)


def test_create_rejects_invalid_last_fetched_at(repository):
    data = make_source_data(last_fetched_at="invalid")

    with pytest.raises(TypeError, match="last_fetched_at"):
        repository.create(**data)


def test_create_rejects_invalid_content_hash(repository):
    data = make_source_data(content_hash=123)

    with pytest.raises(TypeError, match="content_hash"):
        repository.create(**data)
