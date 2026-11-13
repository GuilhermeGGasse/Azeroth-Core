
from dataclasses import dataclass
import uuid

from app.ingestion.embeddings.embedding_generator import EmbeddingGenerator
from app.ingestion.embeddings.embedding_models import EmbeddingResult
from app.ingestion.persistence.chunk_repository import ChunkRepository
from app.ingestion.processors.chunker import Chunker, TextChunk
from app.ingestion.parsers.document_models import ParsedDocument


@dataclass(frozen=True, slots=True)
class IngestionResult:
    chunks: tuple[TextChunk, ...]
    embeddings: tuple[EmbeddingResult, ...]
    persisted_count: int


class IngestionPipeline:
    def __init__(
        self,
        chunker: Chunker,
        embedding_generator: EmbeddingGenerator,
        chunk_repository: ChunkRepository,
    ) -> None:
        self.chunker = chunker
        self.embedding_generator = embedding_generator
        self.chunk_repository = chunk_repository

    async def process(
        self,
        revision_id: uuid.UUID,
        document: ParsedDocument,
    ) -> IngestionResult:
        if not isinstance(revision_id, uuid.UUID):
            raise TypeError("revision_id must be a UUID")

        if not isinstance(document, ParsedDocument):
            raise TypeError("document must be a ParsedDocument instance")

        chunks = self.chunker.chunk_document(document)

        # Preserve previously persisted chunks when no new chunks
        # are produced.
        if not chunks:
            return IngestionResult(
                chunks=(),
                embeddings=(),
                persisted_count=0,
            )

        embeddings = await self.embedding_generator.generate(chunks)

        self.chunk_repository.save_chunks(
            revision_id=revision_id,
            chunks=chunks,
            embeddings=embeddings,
        )

        return IngestionResult(
            chunks=chunks,
            embeddings=embeddings,
            persisted_count=len(chunks),
        )
