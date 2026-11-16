from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.core.config import settings


if settings.USE_TEST_DATABASE:
    if not settings.TEST_DATABASE_URL:
        raise ValueError(
            "TEST_DATABASE_URL is required when USE_TEST_DATABASE is enabled."
        )

    database_url = settings.TEST_DATABASE_URL
else:
    database_url = settings.DATABASE_URL


engine = create_engine(
    database_url,
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
)


def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()


def test_connection():
    with engine.connect() as connection:
        result = connection.execute(
            text("SELECT version()")
        )
        return result.scalar()