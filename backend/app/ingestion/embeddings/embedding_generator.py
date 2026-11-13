
from math import isfinite

from openai import AsyncOpenAI

from app.core.config import settings
from app.ingestion.embeddings.embedding_models import EmbeddingResult
from app.ingestion.processors.chunker import TextChunk


class EmbeddingGenerator:
    def __init__(
        self,
        client: AsyncOpenAI | None = None,
        model: str | None = None,
        dimensions: int = 1536,
        batch_size: int = 100,
    ) -> None:
        if isinstance(dimensions, bool) or not isinstance(dimensions, int) or dimensions <= 0:
            raise ValueError("dimensions must be a positive integer")

        if isinstance(batch_size, bool) or not isinstance(batch_size, int) or batch_size <= 0:
            raise ValueError("batch_size must be a positive integer")

        resolved_model = model if model is not None else settings.EMBEDDING_MODEL

        if not isinstance(resolved_model, str) or not resolved_model.strip():
            raise ValueError("model must be a non-empty string")

        self.model = resolved_model
        self.dimensions = dimensions
        self.batch_size = batch_size

        self._owns_client = client is None
        self.client = (
            client
            if client is not None
            else AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
        )

    async def generate(
        self,
        chunks: tuple[TextChunk, ...],
    ) -> tuple[EmbeddingResult, ...]:
        self._validate_chunks(chunks)

        if not chunks:
            return ()

        results: list[EmbeddingResult] = []

        for start in range(0, len(chunks), self.batch_size):
            batch = chunks[start : start + self.batch_size]

            response = await self.client.embeddings.create(
                model=self.model,
                input=[chunk.content for chunk in batch],
                dimensions=self.dimensions,
            )

            batch_results = self._process_response(
                response_data=response.data,
                batch=batch,
            )

            results.extend(batch_results)

        return tuple(results)

    def _validate_chunks(
        self,
        chunks: tuple[TextChunk, ...],
    ) -> None:
        if not isinstance(chunks, tuple):
            raise TypeError("chunks must be a tuple")

        seen_indexes: set[int] = set()

        for chunk in chunks:
            if not isinstance(chunk, TextChunk):
                raise TypeError("all items must be TextChunk instances")

            if (
                isinstance(chunk.chunk_index, bool)
                or not isinstance(chunk.chunk_index, int)
                or chunk.chunk_index < 0
            ):
                raise ValueError(
                    "chunk_index must be a non-negative integer"
                )

            if chunk.chunk_index in seen_indexes:
                raise ValueError("chunk indexes must be unique")

            seen_indexes.add(chunk.chunk_index)

            if not isinstance(chunk.content, str) or not chunk.content.strip():
                raise ValueError(
                    f"chunk {chunk.chunk_index} has empty or invalid content"
                )

    def _process_response(
        self,
        response_data: list,
        batch: tuple[TextChunk, ...],
    ) -> tuple[EmbeddingResult, ...]:
        if not isinstance(response_data, list):
            raise ValueError("API response data must be a list")

        if len(response_data) != len(batch):
            raise ValueError(
                "API response count does not match the requested batch size"
            )

        indexed_results: dict[int, EmbeddingResult] = {}

        for item in response_data:
            response_index = item.index

            if (
                isinstance(response_index, bool)
                or not isinstance(response_index, int)
                or not 0 <= response_index < len(batch)
            ):
                raise ValueError("API returned an invalid embedding index")

            if response_index in indexed_results:
                raise ValueError("API returned duplicate embedding indexes")

            raw_embedding = item.embedding

            if not isinstance(raw_embedding, (list, tuple)):
                raise ValueError("API returned an invalid embedding")

            if len(raw_embedding) != self.dimensions:
                raise ValueError(
                    f"Expected {self.dimensions} dimensions, "
                    f"received {len(raw_embedding)}"
                )

            if not all(
                isinstance(value, (int, float))
                and not isinstance(value, bool)
                and isfinite(value)
                for value in raw_embedding
            ):
                raise ValueError(
                    "Embedding must contain only finite numbers"
                )

            chunk = batch[response_index]

            indexed_results[response_index] = EmbeddingResult(
                chunk_index=chunk.chunk_index,
                embedding=tuple(float(value) for value in raw_embedding),
                model=self.model,
            )

        if len(indexed_results) != len(batch):
            raise ValueError("API response contains missing embeddings")

        return tuple(
            indexed_results[index]
            for index in range(len(batch))
        )

    async def close(self) -> None:
        if self._owns_client:
            await self.client.close()
