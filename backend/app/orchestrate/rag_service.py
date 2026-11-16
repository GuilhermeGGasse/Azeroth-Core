
from sqlalchemy.orm import Session

from app.orchestrate.context.context_builder import ContextBuilder
from app.orchestrate.generation.generator import Generator
from app.orchestrate.generation.prompt_builder import PromptBuilder
from app.orchestrate.retrieval.knowledge_retriever import KnowledgeRetriever
from app.orchestrate.retrieval.vector_retriever import VectorRetriever
from app.ingestion.embeddings.embedding_generator import EmbeddingGenerator
from app.orchestrate.schemas.retrieval import RetrievedChunk


class RAGService:
    """
    Orchestrates the Retrieval-Augmented Generation pipeline.

    Pipeline:
        User question
            -> Knowledge retrieval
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
        knowledge_retriever: KnowledgeRetriever | None = None,
        top_k: int = 5,
        min_similarity: float = 0.40,
        model: str = "gpt-4.1-mini",
    ) -> None:
        if knowledge_retriever is not None and (
            embedding_generator is not None
            or vector_retriever is not None
        ):
            raise ValueError(
                "Provide either knowledge_retriever or its "
                "individual dependencies, not both."
            )

        self._owns_knowledge_retriever = knowledge_retriever is None

        self.knowledge_retriever = (
            knowledge_retriever
            if knowledge_retriever is not None
            else KnowledgeRetriever(
                session=session,
                embedding_generator=embedding_generator,
                vector_retriever=vector_retriever,
                top_k=top_k,
                min_similarity=min_similarity,
            )
        )

        self._owns_generator = generator is None

        self.context_builder = (
            context_builder
            if context_builder is not None
            else ContextBuilder()
        )

        self.prompt_builder = (
            prompt_builder
            if prompt_builder is not None
            else PromptBuilder()
        )

        self.generator = (
            generator
            if generator is not None
            else Generator(model=model)
        )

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
        """

        if not isinstance(question, str) or not question.strip():
            raise ValueError("Question cannot be empty.")

        if self._closed:
            raise RuntimeError("RAGService is already closed.")

        normalized_question = question.strip()

        # 1. Retrieve relevant knowledge.
        retrieved_chunks = await self.knowledge_retriever.retrieve(
            normalized_question
        )

        # 2. Build the context.
        context = self.context_builder.build(retrieved_chunks)

        # 3. Build the LLM messages.
        messages = self.prompt_builder.build(
            user_question=normalized_question,
            context=context,
        )

        # 4. Generate the final answer.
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
            if self._owns_knowledge_retriever:
                await self.knowledge_retriever.close()
        finally:
            if self._owns_generator:
                await self.generator.close()
