import math

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models.document_chunk import DocumentChunk
from app.database.models.source_revision import SourceRevision
from app.database.models.source import Source

from app.orchestrate.schemas.retrieval import RetrievedChunk

class VectorRetriever:

    def __init__(
        self,
        session: Session,
        top_k: int = 5,
        min_similarity: float = 0.40,
    ):
        if top_k < 1:
            raise ValueError("top_k must be greater than zero")

        if not 0.0 <= min_similarity <= 1.0:
            raise ValueError("min_similarity must be between 0 and 1")

        self.session = session
        self.top_k = top_k
        self.min_similarity = min_similarity

    def retrieve(
        self,
        query_embedding: list[float],
    ) -> list[RetrievedChunk]:

        if len(query_embedding) != 1536:
            raise ValueError(
                "Query embedding must contain 1536 dimensions"
            )

        if not all(
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(value)
            for value in query_embedding
        ):
            raise ValueError("Invalid query embedding")

        distance = DocumentChunk.embedding.cosine_distance(query_embedding)
        similarity = (1 - distance)

        statement = (
            select(
                DocumentChunk,
                Source,
                similarity.label("similarity"),
            )
            .select_from(DocumentChunk)
            .join(
                SourceRevision,
                DocumentChunk.revision_id == SourceRevision.id,
            )
            .join(
                Source,
                SourceRevision.source_id == Source.id,
            )
            .where(
                DocumentChunk.embedding.is_not(None),
                similarity >= self.min_similarity,
            )
            .order_by(distance.asc())
            .limit(self.top_k)
        )

        results = self.session.execute(statement).all()

        retrieved = []

        for chunk, source, score in results:
            score = float(score)

            if score < self.min_similarity:
                continue

            retrieved.append(
                RetrievedChunk(
                    chunk_id=chunk.id,
                    revision_id=chunk.revision_id,
                    content=chunk.content,
                    section_path=tuple(chunk.section_path or []),
                    similarity=score,
                    source_title=source.title,
                    source_key=source.source_key,
                    source_url=source.url,
                )
            )

        return retrieved