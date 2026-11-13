
import uuid

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.database.models.document_chunk import DocumentChunk
from app.ingestion.embeddings.embedding_models import EmbeddingResult
from app.ingestion.processors.chunker import TextChunk
from app.ingestion.processors.hasher import Hasher


class ChunkRepository:
    EMBEDDING_DIMENSIONS = 1536

    def __init__(
        self,
        session: Session,
        hasher: Hasher | None = None,
    ) -> None:
        self.session = session
        self.hasher = hasher if hasher is not None else Hasher()

    def save_chunks(
        self,
        revision_id: uuid.UUID,
        chunks: tuple[TextChunk, ...],
        embeddings: tuple[EmbeddingResult, ...],
    ) -> None:
        self._validate_revision_id(revision_id)
        embedding_map = self._validate_data(chunks, embeddings)

        new_records = [
            DocumentChunk(
                revision_id=revision_id,
                chunk_index=chunk.chunk_index,
                section_path=list(chunk.section_path),
                content=chunk.content,
                content_hash=self.hasher.hash_chunk(chunk.content),
                token_count=chunk.token_count,
                embedding=list(embedding_map[chunk.chunk_index].embedding),
                embedding_model=embedding_map[chunk.chunk_index].model,
                metadata_=dict(chunk.metadata),
            )
            for chunk in chunks
        ]

        # Flush pending ORM changes before replacing persisted records.
        self.session.flush()

        self.session.execute(
            delete(DocumentChunk).where(
                DocumentChunk.revision_id == revision_id
            )
        )

        self.session.add_all(new_records)
        self.session.flush()

    def get_by_revision(
        self,
        revision_id: uuid.UUID,
    ) -> tuple[DocumentChunk, ...]:
        self._validate_revision_id(revision_id)

        statement = (
            select(DocumentChunk)
            .where(DocumentChunk.revision_id == revision_id)
            .order_by(DocumentChunk.chunk_index)
        )

        return tuple(self.session.scalars(statement).all())

    def delete_by_revision(
        self,
        revision_id: uuid.UUID,
    ) -> int:
        self._validate_revision_id(revision_id)

        self.session.flush()

        result = self.session.execute(
            delete(DocumentChunk).where(
                DocumentChunk.revision_id == revision_id
            )
        )

        return result.rowcount or 0

    @staticmethod
    def _validate_revision_id(revision_id: uuid.UUID) -> None:
        if not isinstance(revision_id, uuid.UUID):
            raise TypeError("revision_id must be a UUID")

    def _validate_data(
        self,
        chunks: tuple[TextChunk, ...],
        embeddings: tuple[EmbeddingResult, ...],
    ) -> dict[int, EmbeddingResult]:
        if not isinstance(chunks, tuple):
            raise TypeError("chunks must be a tuple")

        if not isinstance(embeddings, tuple):
            raise TypeError("embeddings must be a tuple")

        if len(chunks) != len(embeddings):
            raise ValueError(
                "Chunks and embeddings must have the same number of items"
            )

        chunk_indexes: set[int] = set()

        for chunk in chunks:
            if not isinstance(chunk, TextChunk):
                raise TypeError("All chunks must be TextChunk instances")

            if (
                isinstance(chunk.chunk_index, bool)
                or not isinstance(chunk.chunk_index, int)
                or chunk.chunk_index < 0
            ):
                raise ValueError(
                    "Chunk indexes must be non-negative integers"
                )

            if chunk.chunk_index in chunk_indexes:
                raise ValueError("Chunk indexes must be unique")

            chunk_indexes.add(chunk.chunk_index)

            if not isinstance(chunk.content, str) or not chunk.content.strip():
                raise ValueError(
                    f"Chunk {chunk.chunk_index} has empty or invalid content"
                )

            if (
                isinstance(chunk.token_count, bool)
                or not isinstance(chunk.token_count, int)
                or chunk.token_count < 0
            ):
                raise ValueError(
                    f"Chunk {chunk.chunk_index} has an invalid token count"
                )

            if not isinstance(chunk.section_path, tuple) or not all(
                isinstance(section, str)
                for section in chunk.section_path
            ):
                raise ValueError(
                    f"Chunk {chunk.chunk_index} has an invalid section path"
                )

            if not isinstance(chunk.metadata, dict):
                raise ValueError(
                    f"Chunk {chunk.chunk_index} has invalid metadata"
                )

        embedding_map: dict[int, EmbeddingResult] = {}

        for embedding in embeddings:
            if not isinstance(embedding, EmbeddingResult):
                raise TypeError(
                    "All embeddings must be EmbeddingResult instances"
                )

            if embedding.chunk_index in embedding_map:
                raise ValueError("Embedding indexes must be unique")

            if len(embedding.embedding) != self.EMBEDDING_DIMENSIONS:
                raise ValueError(
                    f"Embedding for chunk {embedding.chunk_index} "
                    f"must have {self.EMBEDDING_DIMENSIONS} dimensions"
                )

            embedding_map[embedding.chunk_index] = embedding

        if chunk_indexes != set(embedding_map):
            raise ValueError(
                "Chunk indexes and embedding indexes do not match"
            )

        return embedding_map
