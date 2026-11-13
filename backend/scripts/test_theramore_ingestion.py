"""
Real integration test: ingest one Warcraft Wiki page (Theramore Isle).

Run from the backend directory:
    python -m scripts.test_theramore_ingestion

This script writes ONLY to TEST_DATABASE_URL. The database name must end
with "_test". It uses the real Warcraft Wiki API and OpenAI embeddings.
"""

import asyncio
from datetime import datetime, timezone

from sqlalchemy import create_engine, select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings
from app.database.models.source import Source
from app.database.models.source_revision import SourceRevision

from app.ingestion.collectors.page_collector import PageCollector
from app.ingestion.collectors.wiki_client import WikiClient
from app.ingestion.embeddings.embedding_generator import EmbeddingGenerator
from app.ingestion.parsers.document_parser import DocumentParser
from app.ingestion.persistence.chunk_repository import ChunkRepository
from app.ingestion.pipeline import IngestionPipeline
from app.ingestion.processors.chunker import Chunker
from app.ingestion.processors.hasher import Hasher
from app.ingestion.processors.normalizer import Normalizer


PAGE_TITLE = "Theramore Isle"
SOURCE_KEY_PREFIX = "warcraft-wiki:page:"
CHUNK_MAX_TOKENS = 800
CHUNK_OVERLAP_TOKENS = 100


def create_test_session_factory():
    database_url = settings.TEST_DATABASE_URL
    if not database_url:
        raise RuntimeError("TEST_DATABASE_URL não está configurada.")

    database_name = make_url(database_url).database
    if not database_name or not database_name.endswith("_test"):
        raise RuntimeError(
            "Operação bloqueada: TEST_DATABASE_URL deve apontar para "
            "um banco cujo nome termine com '_test'."
        )

    engine = create_engine(database_url, pool_pre_ping=True)
    factory = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )
    return engine, factory


def parse_wiki_timestamp(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


async def collect_page() -> dict:
    async with WikiClient() as wiki_client:
        collector = PageCollector(wiki_client)
        return await collector.collect_page(PAGE_TITLE)


def persist_source_and_revision(
    session: Session,
    page: dict,
    revision_data: dict,
    raw_content: str,
    content_hash: str,
) -> SourceRevision:
    source_key = f"{SOURCE_KEY_PREFIX}{page['pageid']}"

    source = session.scalar(
        select(Source).where(Source.source_key == source_key)
    )

    if source is None:
        source = Source(
            title=page["title"],
            source_type="wiki",
            source_key=source_key,
            url=page["fullurl"],
            language=page.get("pagelanguage") or "en",
            status="processing",
            metadata_={
                "wiki": "Warcraft Wiki",
                "page_id": page["pageid"],
                "namespace": page.get("ns"),
            },
        )
        session.add(source)
        session.flush()
    else:
        source.title = page["title"]
        source.url = page["fullurl"]
        source.language = page.get("pagelanguage") or "en"
        source.status = "processing"

    revision = session.scalar(
        select(SourceRevision).where(
            SourceRevision.source_id == source.id,
            SourceRevision.wiki_revision_id == revision_data["revid"],
        )
    )

    if revision is not None:
        if revision.content_hash != content_hash:
            raise RuntimeError(
                "A revisão já existe, mas seu hash diverge do conteúdo "
                "recebido da Wiki. A ingestão foi interrompida."
            )
        return revision

    revision = SourceRevision(
        source_id=source.id,
        wiki_revision_id=revision_data["revid"],
        parent_revision_id=revision_data.get("parentid"),
        revision_timestamp=parse_wiki_timestamp(revision_data["timestamp"]),
        revision_user=revision_data.get("user"),
        comment=revision_data.get("comment"),
        content_size=len(raw_content.encode("utf-8")),
        wiki_sha1=revision_data.get("sha1"),
        content_hash=content_hash,
        content_model=page.get("contentmodel") or "wikitext",
        content_format="text/x-wiki",
        content=raw_content,
        metadata_={
            "page_id": page["pageid"],
            "page_title": page["title"],
            "page_url": page["fullurl"],
            "page_language": page.get("pagelanguage") or "en",
            "wiki_touched": page.get("touched"),
            "wiki_reported_length": page.get("length"),
        },
    )
    session.add(revision)
    session.flush()
    return revision


async def main() -> None:
    if not settings.OPENAI_API_KEY:
        raise RuntimeError("OPENAI_API_KEY não está configurada.")

    print(f"Coletando página: {PAGE_TITLE}")
    collected = await collect_page()
    page = collected["page"]
    revision_data = collected["revision"]
    raw_content = revision_data["content"]

    if not raw_content or not raw_content.strip():
        raise RuntimeError("A Wiki retornou conteúdo vazio.")

    print(f"Página encontrada: {page['title']}")
    print(f"Page ID: {page['pageid']}")
    print(f"Revision ID: {revision_data['revid']}")
    print(f"Wikitext recebido: {len(raw_content)} caracteres")

    raw_content_hash = Hasher().hash_text(raw_content)

    parser = DocumentParser()
    parsed_document = parser.parse(
        content=raw_content,
        content_model=page.get("contentmodel", "wikitext"),
        content_format="text/x-wiki",
    )
    normalized_document = Normalizer().normalize(parsed_document)

    print("Parsing e normalização concluídos.")
    print(f"Seções: {len(normalized_document.sections)}")
    print(f"Links internos/externos: {len(normalized_document.links)}")
    print(f"Referências: {len(normalized_document.references)}")
    print(f"Templates: {len(normalized_document.templates)}")
    print(f"Categorias: {len(normalized_document.categories)}")

    engine, session_factory = create_test_session_factory()
    try:
        with session_factory() as session:
            with session.begin():
                revision = persist_source_and_revision(
                    session=session,
                    page=page,
                    revision_data=revision_data,
                    raw_content=raw_content,
                    content_hash=raw_content_hash,
                )

                chunker = Chunker(
                    max_tokens=CHUNK_MAX_TOKENS,
                    overlap_tokens=CHUNK_OVERLAP_TOKENS,
                )
                embedding_generator = EmbeddingGenerator(
                    model=settings.EMBEDDING_MODEL,
                    dimensions=1536,
                    batch_size=20,
                )
                chunk_repository = ChunkRepository(session=session)
                pipeline = IngestionPipeline(
                    chunker=chunker,
                    embedding_generator=embedding_generator,
                    chunk_repository=chunk_repository,
                )

                try:
                    result = await pipeline.process(
                        revision_id=revision.id,
                        document=normalized_document,
                    )
                finally:
                    await embedding_generator.close()

                if not result.chunks:
                    raise RuntimeError(
                        "O documento não produziu chunks; "
                        "a transação será revertida."
                    )

                session.flush()
                persisted_chunks = chunk_repository.get_by_revision(
                    revision.id
                )

                if len(persisted_chunks) != len(result.chunks):
                    raise RuntimeError(
                        "A quantidade de chunks persistidos diverge "
                        "da quantidade produzida."
                    )

                for chunk in persisted_chunks:
                    if chunk.embedding is None or len(chunk.embedding) != 1536:
                        raise RuntimeError(
                            f"Embedding inválido no chunk {chunk.chunk_index}."
                        )
                    if not chunk.content_hash:
                        raise RuntimeError(
                            f"Hash ausente no chunk {chunk.chunk_index}."
                        )

                source = session.get(Source, revision.source_id)
                source.status = "completed"
                source.last_fetched_at = datetime.now(timezone.utc)

                print(f"Chunks gerados: {len(result.chunks)}")
                print(f"Chunks persistidos: {len(persisted_chunks)}")
                print(f"Modelo: {settings.EMBEDDING_MODEL}")
                print("Dimensão dos vetores: 1536")
                print("Hashes, índices e embeddings: OK")

            print("\nINGESTÃO VALIDADA")
            print(f"Source ID: {revision.source_id}")
            print(f"Revision ID: {revision.id}")
            print(f"Wiki revision ID: {revision.wiki_revision_id}")
            print(f"Chunks no banco: {len(persisted_chunks)}")
            print("Banco utilizado: TEST_DATABASE_URL")
    finally:
        engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
