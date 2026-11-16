import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.base import Base
from app.database.models.document_chunk import DocumentChunk
from app.database.models.source import Source
from app.database.models.source_revision import SourceRevision

from app.domains.projects.project import Project


from app.users.user import User

@pytest.fixture(scope="session")
def test_engine():
    database_url = settings.TEST_DATABASE_URL

    if not database_url:
        pytest.fail("TEST_DATABASE_URL não foi definida.")

    database_name = make_url(database_url).database

    if not database_name or not database_name.endswith("_test"):
        pytest.fail(
            "Operação bloqueada: o banco de testes deve terminar com '_test'."
        )

    engine = create_engine(
        database_url,
        pool_pre_ping=True,
    )

    tables = [
        Source.__table__,
        SourceRevision.__table__,
        DocumentChunk.__table__,
        User.__table__,
        Project.__table__,
    ]

    with engine.begin() as connection:
        connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))

    Base.metadata.create_all(
        bind=engine,
        tables=tables,
    )

    yield engine

    engine.dispose()



@pytest.fixture
def db_session(test_engine):
    connection = test_engine.connect()
    transaction = connection.begin()

    session = Session(
        bind=connection,
        expire_on_commit=False,
        join_transaction_mode="create_savepoint",
    )

    yield session

    session.close()
    transaction.rollback()
    connection.close()
