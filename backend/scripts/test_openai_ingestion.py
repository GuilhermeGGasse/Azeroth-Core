
import asyncio
import time
import uuid
from datetime import datetime, timezone

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.core.config import settings
from app.database.models.source import Source
from app.database.models.source_revision import SourceRevision
from app.ingestion.embeddings.embedding_generator import EmbeddingGenerator
from app.ingestion.parsers.document_models import ParsedDocument
from app.ingestion.persistence.chunk_repository import ChunkRepository
from app.ingestion.pipeline import IngestionPipeline
from app.ingestion.processors.chunker import Chunker
from app.ingestion.processors.hasher import Hasher


CONTENT = """
The integration test uses a temporary document to validate the
embedding generation and persistence workflow. The document is
not intended to represent an authoritative Warcraft lore source.
It exists exclusively to exercise the ingestion pipeline.

The first passage contains information about a fictional region.
Its purpose is to provide enough natural language for tokenization,
chunk creation, and embedding generation. The pipeline should
preserve the original text and calculate its content hash.

The second passage describes a fictional historical event.
It allows the chunker to process multiple paragraphs and verify
that generated chunks can be associated with their original
revision. The resulting embeddings should contain 1536 dimensions.
"""


def create_test_engine():
    if not settings.TEST_DATABASE_URL:
        raise RuntimeError("TEST_DATABASE_URL não foi configurada.")

    database_name = make_url(settings.TEST_DATABASE_URL).database

    if not database_name or not database_name.endswith("_test"):
        raise RuntimeError(
            "Execução bloqueada: o banco deve terminar com '_test'."
        )

    return create_engine(
        settings.TEST_DATABASE_URL,
        pool_pre_ping=True,
    )


async def main():
    engine = create_test_engine()
    hasher = Hasher()

    source_id = None
    revision_id = None

    try:
        # 1. Criar fonte e revisão de teste.
        with Session(engine) as session:
            with session.begin():
                source = Source(
                    title="OpenAI Embedding Integration Test",
                    source_type="other",
                    source_key=f"integration-test:{uuid.uuid4()}",
                    metadata_={"integration_test": True},
                )

                session.add(source)
                session.flush()

                revision = SourceRevision(
                    source_id=source.id,
                    wiki_revision_id=time.time_ns(),
                    revision_timestamp=datetime.now(timezone.utc),
                    revision_user="integration-test",
                    comment="Temporary embedding integration test",
                    content_size=len(CONTENT.encode("utf-8")),
                    wiki_sha1=None,
                    content_hash=hasher.hash_text(CONTENT),
                    content_model="wikitext",
                    content_format="text/x-wiki",
                    content=CONTENT,
                    metadata_={"integration_test": True},
                )

                session.add(revision)
                session.flush()

                source_id = source.id
                revision_id = revision.id

        print(f"Source criada: {source_id}")
        print(f"Revision criada: {revision_id}")

        # 2. Preparar documento e pipeline.
        document = ParsedDocument(
            text=CONTENT,
            source_format="wikitext",
            metadata={"integration_test": True},
        )

        chunker = Chunker(
            max_tokens=180,
            overlap_tokens=20,
        )

        # Verifica a quantidade antes de consumir créditos.
        preview_chunks = chunker.chunk_document(document)

        if not 1 <= len(preview_chunks) <= 3:
            raise RuntimeError(
                f"Quantidade inesperada de chunks: {len(preview_chunks)}. "
                "Nenhuma chamada à API foi realizada."
            )

        print(f"Chunks previstos: {len(preview_chunks)}")

        generator = EmbeddingGenerator(
            model=settings.EMBEDDING_MODEL,
            dimensions=1536,
            batch_size=3,
        )

        try:
            # 3. Gerar embeddings e persistir.
            with Session(engine) as session:
                repository = ChunkRepository(session)

                pipeline = IngestionPipeline(
                    chunker=chunker,
                    embedding_generator=generator,
                    chunk_repository=repository,
                )

                with session.begin():
                    result = await pipeline.process(
                        revision_id=revision_id,
                        document=document,
                    )

            print("Processamento concluído.")
            print(f"Embeddings gerados: {len(result.embeddings)}")
            print(f"Chunks persistidos: {result.persisted_count}")

        finally:
            await generator.close()

        # 4. Consultar novamente, após o commit.
        with Session(engine) as session:
            repository = ChunkRepository(session)
            persisted = repository.get_by_revision(revision_id)

        assert len(persisted) == result.persisted_count

        for index, chunk in enumerate(persisted):
            assert chunk.chunk_index == index
            assert chunk.embedding is not None
            assert len(chunk.embedding) == 1536
            assert chunk.embedding_model == settings.EMBEDDING_MODEL
            assert chunk.content_hash == hasher.hash_chunk(chunk.content)
            assert chunk.metadata_["chunking_version"] == "1.0"

        print("\nVALIDAÇÃO CONCLUÍDA")
        print(f"Chunks encontrados no banco: {len(persisted)}")
        print("Dimensão dos embeddings: 1536")
        print(f"Modelo: {settings.EMBEDDING_MODEL}")
        print("Hashes, índices e metadados: OK")

    finally:
        engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
