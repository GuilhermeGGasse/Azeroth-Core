
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url

from app.core.config import settings
from app.database.base import Base


BASELINE_REVISION = "46b7c6f44d22"
CURRENT_REVISION = "a97f795f7920"


def get_alembic_config():
    backend_dir = Path(__file__).resolve().parents[2]
    config = Config(str(backend_dir / "alembic.ini"))
    return config


def assert_database_is_test_database(database_url):
    database_name = make_url(database_url).database

    assert database_name is not None
    assert database_name.endswith("_test"), (
        "Migration tests must use a database ending in '_test'."
    )


def reset_schema(engine):
    Base.metadata.drop_all(engine)

    with engine.begin() as connection:
        connection.execute(
            text("DROP TABLE IF EXISTS alembic_version")
        )

    Base.metadata.create_all(engine)


@pytest.mark.skip(
    reason="Migration test requires a dedicated, isolated database."
)
def test_migration_downgrade_and_upgrade_roundtrip(
    monkeypatch: pytest.MonkeyPatch,
):
    database_url = settings.TEST_DATABASE_URL

    if not database_url:
        pytest.fail("TEST_DATABASE_URL não foi definida.")

    assert_database_is_test_database(database_url)

    engine = create_engine(database_url)
    monkeypatch.setattr(settings, "DATABASE_URL", database_url)

    config = get_alembic_config()

    try:
        # Prepare the database with the current model schema.
        reset_schema(engine)

        # Mark the current schema as already migrated.
        command.stamp(config, CURRENT_REVISION)

        with engine.connect() as connection:
            version = connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one()

        assert version == CURRENT_REVISION

        # Downgrade to the previous migration.
        command.downgrade(config, BASELINE_REVISION)

        inspector = inspect(engine)

        tables = inspector.get_table_names()
        assert "source_revisions" not in tables

        chunk_columns = {
            column["name"]
            for column in inspector.get_columns("document_chunks")
        }

        assert "source_id" in chunk_columns
        assert "revision_id" not in chunk_columns

        # Upgrade again to the latest migration.
        command.upgrade(config, "head")

        inspector = inspect(engine)

        tables = inspector.get_table_names()
        assert "source_revisions" in tables

        chunk_columns = {
            column["name"]
            for column in inspector.get_columns("document_chunks")
        }

        assert "revision_id" in chunk_columns
        assert "source_id" not in chunk_columns

        foreign_keys = inspector.get_foreign_keys("document_chunks")

        revision_fk_exists = any(
            fk["referred_table"] == "source_revisions"
            and fk["constrained_columns"] == ["revision_id"]
            and fk["referred_columns"] == ["id"]
            for fk in foreign_keys
        )

        assert revision_fk_exists

        unique_constraints = inspector.get_unique_constraints(
            "document_chunks"
        )

        revision_unique_exists = any(
            constraint["column_names"] == [
                "revision_id",
                "chunk_index",
            ]
            for constraint in unique_constraints
        )

        assert revision_unique_exists

        with engine.connect() as connection:
            version = connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one()

        assert version == CURRENT_REVISION

    finally:
        engine.dispose()
