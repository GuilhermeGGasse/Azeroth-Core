
from __future__ import annotations

import argparse
import asyncio
import sys

from openai import AsyncOpenAI
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.core.config import settings
from app.ingestion.collectors.page_collector import PageCollector
from app.ingestion.collectors.wiki_client import WikiClient
from app.ingestion.embeddings.embedding_generator import EmbeddingGenerator
from app.ingestion.parsers.document_parser import DocumentParser
from app.ingestion.persistence.chunk_repository import ChunkRepository
from app.ingestion.persistence.source_repository import SourceRepository
from app.ingestion.persistence.source_revision_repository import (
    SourceRevisionRepository,
)
from app.ingestion.pipeline import IngestionPipeline
from app.ingestion.processors.chunker import Chunker
from app.ingestion.wiki_ingestion_service import WikiIngestionService


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Ingest a Warcraft Wiki page into the knowledge base."
    )

    parser.add_argument(
        "identifier",
        help="Wiki page title or full Warcraft Wiki URL.",
    )

    parser.add_argument(
        "--database",
        choices=("test", "production"),
        default="test",
        help="Database target. Defaults to test.",
    )

    parser.add_argument(
        "--force-reprocess",
        action="store_true",
        help="Force reprocessing of an existing Wiki revision.",
    )

    return parser.parse_args()


def get_database_url(database: str) -> str:
    if database == "test":
        database_url = settings.TEST_DATABASE_URL

        if not database_url:
            raise RuntimeError(
                "TEST_DATABASE_URL is not configured."
            )

        parsed_url = make_url(database_url)

        if not parsed_url.database or not parsed_url.database.endswith("_test"):
            raise RuntimeError(
                "Test database safety check failed. "
                "The database name must end with '_test'."
            )

        return database_url

    database_url = settings.DATABASE_URL

    if not database_url:
        raise RuntimeError("DATABASE_URL is not configured.")

    print(
        "WARNING: Production database selected. "
        "Changes will be persisted permanently.",
        file=sys.stderr,
    )

    return database_url


async def execute_ingestion(
    identifier: str,
    session: Session,
    force_reprocess: bool = False,
) -> None:
    openai_client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)

    embedding_generator = EmbeddingGenerator(
        client=openai_client,
        model=settings.EMBEDDING_MODEL,
        dimensions=1536,
        batch_size=3,
    )

    try:
        async with WikiClient() as wiki_client:
            page_collector = PageCollector(wiki_client)

            source_repository = SourceRepository(session)
            revision_repository = SourceRevisionRepository(session)
            chunk_repository = ChunkRepository(session)

            document_parser = DocumentParser()
            chunker = Chunker(
                max_tokens=180,
                overlap_tokens=20,
            )

            ingestion_pipeline = IngestionPipeline(
                chunker=chunker,
                embedding_generator=embedding_generator,
                chunk_repository=chunk_repository,
            )

            ingestion_service = WikiIngestionService(
                page_collector=page_collector,
                source_repository=source_repository,
                source_revision_repository=revision_repository,
                document_parser=document_parser,
                ingestion_pipeline=ingestion_pipeline,
            )

            # The executor owns the transaction.
            with session.begin():
                result = await ingestion_service.ingest(
                    identifier,
                    force_reprocess=force_reprocess,
                )

        print("\nIngestion completed successfully.")
        print(f"Source ID: {result.source.id}")
        print(f"Revision ID: {result.revision.id}")
        print(f"Source created: {result.source_created}")
        print(f"Revision created: {result.revision_created}")

        if result.pipeline_result is None:
            print("Content already ingested. Pipeline execution skipped.")
        else:
            if force_reprocess and not result.revision_created:
                print("Existing revision was force-reprocessed.")

            print(
                "Persisted chunks: "
                f"{result.pipeline_result.persisted_count}"
            )

    finally:
        await openai_client.close()


def main() -> int:
    args = parse_args()

    engine = None

    try:
        database_url = get_database_url(args.database)

        engine = create_engine(
            database_url,
            pool_pre_ping=True,
        )

        with Session(
            bind=engine,
            expire_on_commit=False,
        ) as session:
            asyncio.run(
                execute_ingestion(
                    identifier=args.identifier,
                    session=session,
                    force_reprocess=args.force_reprocess,
                )
            )

        return 0

    except KeyboardInterrupt:
        print("\nOperation interrupted.", file=sys.stderr)
        return 130

    except Exception as exc:
        print(
            f"\nIngestion failed: {exc}",
            file=sys.stderr,
        )
        return 1

    finally:
        if engine is not None:
            engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
