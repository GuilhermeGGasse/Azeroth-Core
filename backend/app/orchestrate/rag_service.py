
from sqlalchemy.orm import Session

from app.ingestion.embeddings.embedding_generator import EmbeddingGenerator
from app.orchestrate.context.context_builder import ContextBuilder
from app.orchestrate.generation.generator import Generator
from app.orchestrate.generation.prompt_builder import PromptBuilder
from app.orchestrate.retrieval.vector_retriever import VectorRetriever
from app.orchestrate.schemas.retrieval import RetrievedChunk


class RAGService:
    """
    Orchestrates the complete Retrieval-Augmented Generation pipeline.

    Pipeline:
        User question
            -> Query embedding
            -> Vector retrieval
            -> Context building
            -> Prompt building
            -> LLM generation
            -> Final answer
    """

    def __init__(
        self,
        session: Session,
        embedding_generator: EmbeddingGenerator | None = None,
        vector_retriever: VectorRetriever | None = None,
        context_builder: ContextBuilder | None = None,
        prompt_builder: PromptBuilder | None = None,
        generator: Generator | None = None,
        top_k: int = 5,
        min_similarity: float = 0.40,
        model: str = "gpt-4.1-mini",
    ):
        self._owns_embedding_generator = embedding_generator is None
        self._owns_generator = generator is None

        self.embedding_generator = (
            embedding_generator or EmbeddingGenerator()
        )

        self.vector_retriever = (
            vector_retriever
            or VectorRetriever(
                session=session,
                top_k=top_k,
                min_similarity=min_similarity,
            )
        )

        self.context_builder = context_builder or ContextBuilder()
        self.prompt_builder = prompt_builder or PromptBuilder()

        self.generator = generator or Generator(model=model)

        self._closed = False

    async def answer(self, question: str) -> str:
        """
        Processes a user question and returns the generated answer.
        """

        response, _ = await self.answer_with_diagnostics(question)

        return response

    async def answer_with_diagnostics(
        self,
        question: str,
    ) -> tuple[str, list[RetrievedChunk]]:
        """
        Processes a user question and returns both the generated
        answer and the retrieved chunks.

        Useful for inspecting retrieval quality during testing.
        """

        if not isinstance(question, str) or not question.strip():
            raise ValueError("Question cannot be empty.")

        if self._closed:
            raise RuntimeError("RAGService is already closed.")

        normalized_question = question.strip()

        # 1. Generate the query embedding.
        query_embedding = await self.embedding_generator.generate_query(
            normalized_question
        )

        # 2. Retrieve the most relevant chunks.
        retrieved_chunks = self.vector_retriever.retrieve(
            list(query_embedding)
        )

        # 3. Build the context from retrieved chunks.
        context = self.context_builder.build(retrieved_chunks)

        # 4. Build the LLM messages.
        messages = self.prompt_builder.build(
            user_question=normalized_question,
            context=context,
        )

        # 5. Generate the final answer.
        response = await self.generator.generate(messages)

        return response, retrieved_chunks

    async def close(self) -> None:
        """
        Releases resources owned by this service.

        Externally provided dependencies remain under
        the responsibility of their original owners.
        """

        if self._closed:
            return

        self._closed = True

        try:
            if self._owns_embedding_generator:
                await self.embedding_generator.close()
        finally:
            if self._owns_generator:
                await self.generator.close()
