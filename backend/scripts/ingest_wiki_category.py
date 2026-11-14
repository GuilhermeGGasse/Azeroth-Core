
from __future__ import annotations

import argparse
import asyncio
import sys
import logging

from openai import AsyncOpenAI
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.ingestion.batch.batch_ingestion_service import (
    BatchIngestionService,
)
from app.ingestion.category.category_ingestion_service import (
    CategoryIngestionService,
)
from app.ingestion.collectors.page_collector import PageCollector
from app.ingestion.collectors.wiki_client import WikiClient
from app.ingestion.discovery.category_collector import CategoryCollector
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
        description="Ingest all pages from a Warcraft Wiki category."
    )

    parser.add_argument(
        "category",
        help="Wiki category name, with or without the Category: prefix.",
    )

    parser.add_argument(
        "--database",
        choices=("test", "production"),
        default="test",
        help="Database target. Defaults to test.",
    )

    parser.add_argument(
        "--page-limit",
        type=int,
        default=500,
        help="Maximum category members requested per API call (1-500).",
    )

    parser.add_argument(
        "--max-concurrency",
        type=int,
        default=1,
        help="Maximum number of pages ingested concurrently.",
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

        if (
            not parsed_url.database
            or not parsed_url.database.endswith("_test")
        ):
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


def create_ingestion_service(
    session: Session,
    wiki_client: WikiClient,
    embedding_generator: EmbeddingGenerator,
) -> WikiIngestionService:
    page_collector = PageCollector(wiki_client)

    source_repository = SourceRepository(session)
    revision_repository = SourceRevisionRepository(session)
    chunk_repository = ChunkRepository(session)

    document_parser = DocumentParser()

    chunker = Chunker(
        max_tokens=180,
        overlap_tokens=20,
    )

    pipeline = IngestionPipeline(
        chunker=chunker,
        embedding_generator=embedding_generator,
        chunk_repository=chunk_repository,
    )

    return WikiIngestionService(
        page_collector=page_collector,
        source_repository=source_repository,
        source_revision_repository=revision_repository,
        document_parser=document_parser,
        ingestion_pipeline=pipeline,
    )


async def execute_ingestion(
    category: str,
    session_factory: sessionmaker[Session],
    max_concurrency: int,
    page_limit: int,
) -> None:
    openai_client = AsyncOpenAI(
        api_key=settings.OPENAI_API_KEY
    )

    try:
        embedding_generator = EmbeddingGenerator(
            client=openai_client,
            model=settings.EMBEDDING_MODEL,
            dimensions=1536,
            batch_size=3,
        )

        async with WikiClient() as wiki_client:
            category_collector = CategoryCollector(
                wiki_client=wiki_client,
                page_limit=page_limit,
            )

            def ingestion_service_factory(
                session: Session,
            ) -> WikiIngestionService:
                return create_ingestion_service(
                    session=session,
                    wiki_client=wiki_client,
                    embedding_generator=embedding_generator,
                )

            batch_service = BatchIngestionService(
                session_factory=session_factory,
                ingestion_service_factory=ingestion_service_factory,
                max_concurrency=max_concurrency,
            )

            category_service = CategoryIngestionService(
                category_collector=category_collector,
                batch_ingestion_service=batch_service,
            )

            print(f"\nDiscovering category: {category}")

            result = await category_service.ingest(category)

            batch = result.batch_result

            print("\nCategory ingestion completed.")
            print(f"Category: {result.category}")
            print(f"Discovered pages: {len(result.discovered_pages)}")
            print(f"Processed: {batch.total}")
            print(f"Succeeded: {batch.succeeded}")
            print(f"Failed: {batch.failed}")

            if batch.items:
                print("\nPage results:")

                for item in batch.items:
                    status = "SUCCESS" if item.success else "FAILED"
                    print(f"[{status}] {item.identifier}")

                    if item.error:
                        print(f"    Error: {item.error}")

    finally:
        await openai_client.close()


def main() -> int:
    
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        stream=sys.stdout,
    )
    args = parse_args()
    engine = None

    try:
        if not 1 <= args.page_limit <= 500:
            raise ValueError("--page-limit must be between 1 and 500.")

        if args.max_concurrency < 1:
            raise ValueError("--max-concurrency must be greater than zero.")

        database_url = get_database_url(args.database)

        engine = create_engine(
            database_url,
            pool_pre_ping=True,
        )

        session_factory = sessionmaker(
            bind=engine,
            class_=Session,
            expire_on_commit=False,
        )

        asyncio.run(
            execute_ingestion(
                category=args.category,
                session_factory=session_factory,
                max_concurrency=args.max_concurrency,
                page_limit=args.page_limit,
            )
        )

        return 0

    except KeyboardInterrupt:
        print("\nOperation interrupted.", file=sys.stderr)
        return 130

    except Exception as exc:
        print(
            f"\nCategory ingestion failed: {exc}",
            file=sys.stderr,
        )
        return 1

    finally:
        if engine is not None:
            engine.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
