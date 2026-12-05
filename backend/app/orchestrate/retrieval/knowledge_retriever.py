
from sqlalchemy.orm import Session

from app.ingestion.embeddings.embedding_generator import EmbeddingGenerator
from app.orchestrate.retrieval.vector_retriever import VectorRetriever
from app.orchestrate.schemas.retrieval import RetrievedChunk


class KnowledgeRetriever:
    """
    Coordinates query embedding generation and vector retrieval
    from the Warcraft knowledge base.
    """

    def __init__(
        self,
        session: Session,
        embedding_generator: EmbeddingGenerator | None = None,
        vector_retriever: VectorRetriever | None = None,
        top_k: int = 5,
        min_similarity: float = 0.40,
    ) -> None:
        self._owns_embedding_generator = embedding_generator is None

        self.embedding_generator = (
            embedding_generator
            if embedding_generator is not None
            else EmbeddingGenerator()
        )

        self.vector_retriever = (
            vector_retriever
            if vector_retriever is not None
            else VectorRetriever(
                session=session,
                top_k=top_k,
                min_similarity=min_similarity,
            )
        )

        self._closed = False

    async def retrieve(
        self,
        query: str,
    ) -> list[RetrievedChunk]:
        """
        Generates a query embedding and retrieves relevant chunks.

        Returns an empty list when no relevant chunks are found.
        """

        if not isinstance(query, str) or not query.strip():
            raise ValueError("Query cannot be empty.")

        if self._closed:
            raise RuntimeError(
                "KnowledgeRetriever is already closed."
            )

        normalized_query = query.strip()

        # 1. Generate the query embedding.
        query_embedding = await self.embedding_generator.generate_query(
            normalized_query
        )

        # 2. Retrieve relevant knowledge chunks.
        retrieved_chunks = self.vector_retriever.retrieve(
            list(query_embedding)
        )

        return retrieved_chunks

    async def close(self) -> None:
        """
        Releases resources owned by this service.

        Externally provided dependencies remain under
        the responsibility of their original owners.
        """

        if self._closed:
            return

        self._closed = True

        if self._owns_embedding_generator:
            await self.embedding_generator.close()


    async def retrieve_many(
        self,
        queries: list[str],
        top_k: int = 8,
    ) -> list[RetrievedChunk]:
        """
        Retrieves knowledge using multiple complementary queries.

        Results are deduplicated by chunk_id and ordered by
        descending similarity.
        """

        if self._closed:
            raise RuntimeError(
                "KnowledgeRetriever is already closed."
            )

        if (
            not isinstance(top_k, int)
            or isinstance(top_k, bool)
            or top_k < 1
        ):
            raise ValueError(
                "top_k must be a positive integer."
            )

        if not isinstance(queries, list):
            raise ValueError("Queries must be a list.")

        normalized_queries = []

        for query in queries:
            if not isinstance(query, str) or not query.strip():
                raise ValueError("Query cannot be empty.")

            normalized_queries.append(query.strip())

        retrieved_by_id = {}

        for query in normalized_queries:
            query_embedding = await self.embedding_generator.generate_query(
                query
            )

            chunks = self.vector_retriever.retrieve(
                list(query_embedding),
                top_k=top_k,
            )

            for chunk in chunks:
                existing = retrieved_by_id.get(chunk.chunk_id)

                if (
                    existing is None
                    or chunk.similarity > existing.similarity
                ):
                    retrieved_by_id[chunk.chunk_id] = chunk

        return sorted(
            retrieved_by_id.values(),
            key=lambda chunk: chunk.similarity,
            reverse=True,
        )