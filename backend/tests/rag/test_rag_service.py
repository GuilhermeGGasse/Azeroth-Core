
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.orchestrate.rag_service import RAGService


@pytest.fixture
def mock_embedding_generator():
    embedding_generator = MagicMock()
    embedding_generator.generate_query = AsyncMock(
        return_value=tuple([0.1] * 1536)
    )
    embedding_generator.close = AsyncMock()

    return embedding_generator


@pytest.fixture
def mock_vector_retriever():
    retriever = MagicMock()
    retriever.retrieve.return_value = [
        MagicMock(content="Theramore was destroyed during the conflict.")
    ]

    return retriever


@pytest.fixture
def mock_context_builder():
    builder = MagicMock()
    builder.build.return_value = "Retrieved Theramore context."

    return builder


@pytest.fixture
def mock_prompt_builder():
    builder = MagicMock()
    builder.build.return_value = [
        {
            "role": "system",
            "content": "Answer using the retrieved context.",
        },
        {
            "role": "user",
            "content": "What happened to Theramore?",
        },
    ]

    return builder


@pytest.fixture
def mock_generator():
    generator = MagicMock()
    generator.generate = AsyncMock(
        return_value="Theramore was destroyed during the conflict."
    )
    generator.close = AsyncMock()

    return generator


@pytest.fixture
def rag_service(
    mock_embedding_generator,
    mock_vector_retriever,
    mock_context_builder,
    mock_prompt_builder,
    mock_generator,
):
    return RAGService(
        session=MagicMock(),
        embedding_generator=mock_embedding_generator,
        vector_retriever=mock_vector_retriever,
        context_builder=mock_context_builder,
        prompt_builder=mock_prompt_builder,
        generator=mock_generator,
    )


# ---------------------------------------------------------
# Standard answer tests
# ---------------------------------------------------------

@pytest.mark.asyncio
async def test_answer_returns_generated_response(rag_service):
    result = await rag_service.answer(
        "What happened to Theramore?"
    )

    assert result == "Theramore was destroyed during the conflict."


@pytest.mark.asyncio
async def test_answer_generates_query_embedding(
    rag_service,
    mock_embedding_generator,
):
    question = "What happened to Theramore?"

    await rag_service.answer(question)

    mock_embedding_generator.generate_query.assert_awaited_once_with(
        question
    )


@pytest.mark.asyncio
async def test_answer_retrieves_relevant_chunks(
    rag_service,
    mock_vector_retriever,
):
    await rag_service.answer("What happened to Theramore?")

    mock_vector_retriever.retrieve.assert_called_once()

    query_embedding = mock_vector_retriever.retrieve.call_args.args[0]

    assert isinstance(query_embedding, list)
    assert len(query_embedding) == 1536


@pytest.mark.asyncio
async def test_answer_builds_context(
    rag_service,
    mock_vector_retriever,
    mock_context_builder,
):
    await rag_service.answer("What happened to Theramore?")

    retrieved_chunks = mock_vector_retriever.retrieve.return_value

    mock_context_builder.build.assert_called_once_with(
        retrieved_chunks
    )


@pytest.mark.asyncio
async def test_answer_builds_prompt(
    rag_service,
    mock_prompt_builder,
):
    question = "What happened to Theramore?"

    await rag_service.answer(question)

    mock_prompt_builder.build.assert_called_once_with(
        user_question=question,
        context="Retrieved Theramore context.",
    )


@pytest.mark.asyncio
async def test_answer_calls_generator(
    rag_service,
    mock_prompt_builder,
    mock_generator,
):
    await rag_service.answer("What happened to Theramore?")

    mock_generator.generate.assert_awaited_once_with(
        mock_prompt_builder.build.return_value
    )


@pytest.mark.asyncio
async def test_answer_preserves_pipeline_order(
    rag_service,
    mock_embedding_generator,
    mock_vector_retriever,
    mock_context_builder,
    mock_prompt_builder,
    mock_generator,
):
    await rag_service.answer("What happened to Theramore?")

    assert (
        mock_embedding_generator.generate_query.await_count == 1
    )
    assert mock_vector_retriever.retrieve.call_count == 1
    assert mock_context_builder.build.call_count == 1
    assert mock_prompt_builder.build.call_count == 1
    assert mock_generator.generate.await_count == 1


@pytest.mark.asyncio
async def test_answer_handles_empty_retrieval_results(
    rag_service,
    mock_vector_retriever,
    mock_context_builder,
    mock_prompt_builder,
):
    mock_vector_retriever.retrieve.return_value = []
    mock_context_builder.build.return_value = ""

    await rag_service.answer("Unknown Warcraft event")

    mock_context_builder.build.assert_called_once_with([])
    mock_prompt_builder.build.assert_called_once_with(
        user_question="Unknown Warcraft event",
        context="",
    )


# ---------------------------------------------------------
# Diagnostic answer tests
# ---------------------------------------------------------

@pytest.mark.asyncio
async def test_answer_with_diagnostics_returns_response_and_chunks(
    rag_service,
    mock_vector_retriever,
):
    question = "What happened to Theramore?"

    response, retrieved_chunks = (
        await rag_service.answer_with_diagnostics(question)
    )

    assert response == "Theramore was destroyed during the conflict."
    assert retrieved_chunks is mock_vector_retriever.retrieve.return_value
    assert len(retrieved_chunks) == 1
    assert (
        retrieved_chunks[0].content
        == "Theramore was destroyed during the conflict."
    )


@pytest.mark.asyncio
async def test_answer_with_diagnostics_preserves_retrieved_chunks(
    rag_service,
    mock_vector_retriever,
):
    retrieved_chunks = mock_vector_retriever.retrieve.return_value

    _, result_chunks = await rag_service.answer_with_diagnostics(
        "What happened to Theramore?"
    )

    assert result_chunks is retrieved_chunks


@pytest.mark.asyncio
async def test_answer_with_diagnostics_rejects_empty_questions(
    rag_service,
):
    with pytest.raises(
        ValueError,
        match="Question cannot be empty",
    ):
        await rag_service.answer_with_diagnostics("")


@pytest.mark.asyncio
async def test_answer_with_diagnostics_rejects_closed_service(
    rag_service,
):
    await rag_service.close()

    with pytest.raises(
        RuntimeError,
        match="RAGService is already closed",
    ):
        await rag_service.answer_with_diagnostics(
            "What happened to Theramore?"
        )


# ---------------------------------------------------------
# Input validation tests
# ---------------------------------------------------------

@pytest.mark.asyncio
@pytest.mark.parametrize(
    "question",
    [
        "",
        " ",
        "\n",
        "\t",
    ],
)
async def test_answer_rejects_empty_questions(
    rag_service,
    question,
):
    with pytest.raises(
        ValueError,
        match="Question cannot be empty",
    ):
        await rag_service.answer(question)


@pytest.mark.asyncio
async def test_answer_rejects_non_string_question(rag_service):
    with pytest.raises(
        ValueError,
        match="Question cannot be empty",
    ):
        await rag_service.answer(None)


@pytest.mark.asyncio
async def test_answer_strips_question_whitespace(
    rag_service,
    mock_embedding_generator,
    mock_prompt_builder,
):
    await rag_service.answer("  What happened to Theramore?  ")

    mock_embedding_generator.generate_query.assert_awaited_once_with(
        "What happened to Theramore?"
    )

    assert mock_prompt_builder.build.call_args.kwargs[
        "user_question"
    ] == "What happened to Theramore?"


# ---------------------------------------------------------
# Error propagation tests
# ---------------------------------------------------------

@pytest.mark.asyncio
async def test_answer_propagates_embedding_errors(
    rag_service,
    mock_embedding_generator,
    mock_vector_retriever,
):
    mock_embedding_generator.generate_query.side_effect = RuntimeError(
        "Embedding generation failed."
    )

    with pytest.raises(
        RuntimeError,
        match="Embedding generation failed",
    ):
        await rag_service.answer("What happened to Theramore?")

    mock_vector_retriever.retrieve.assert_not_called()


@pytest.mark.asyncio
async def test_answer_propagates_retrieval_errors(
    rag_service,
    mock_vector_retriever,
    mock_context_builder,
):
    mock_vector_retriever.retrieve.side_effect = RuntimeError(
        "Vector retrieval failed."
    )

    with pytest.raises(
        RuntimeError,
        match="Vector retrieval failed",
    ):
        await rag_service.answer("What happened to Theramore?")

    mock_context_builder.build.assert_not_called()


@pytest.mark.asyncio
async def test_answer_propagates_generation_errors(
    rag_service,
    mock_generator,
):
    mock_generator.generate.side_effect = RuntimeError(
        "Generation failed."
    )

    with pytest.raises(
        RuntimeError,
        match="Generation failed",
    ):
        await rag_service.answer("What happened to Theramore?")


# ---------------------------------------------------------
# Resource management tests
# ---------------------------------------------------------

@pytest.mark.asyncio
async def test_close_does_not_close_external_dependencies(
    rag_service,
    mock_embedding_generator,
    mock_generator,
):
    await rag_service.close()

    mock_embedding_generator.close.assert_not_awaited()
    mock_generator.close.assert_not_awaited()


@pytest.mark.asyncio
async def test_close_is_idempotent(rag_service):
    await rag_service.close()
    await rag_service.close()


@pytest.mark.asyncio
async def test_answer_rejects_closed_service(rag_service):
    await rag_service.close()

    with pytest.raises(
        RuntimeError,
        match="RAGService is already closed",
    ):
        await rag_service.answer("What happened to Theramore?")



@pytest.mark.asyncio
async def test_close_closes_owned_dependencies(monkeypatch):
    from app.orchestrate import rag_service as rag_module

    mock_knowledge_retriever = MagicMock()
    mock_knowledge_retriever.retrieve = AsyncMock(return_value=[])
    mock_knowledge_retriever.close = AsyncMock()

    mock_generator = MagicMock()
    mock_generator.generate = AsyncMock()
    mock_generator.close = AsyncMock()

    monkeypatch.setattr(
        rag_module,
        "KnowledgeRetriever",
        lambda **kwargs: mock_knowledge_retriever,
    )

    monkeypatch.setattr(
        rag_module,
        "Generator",
        lambda model: mock_generator,
    )

    service = RAGService(session=MagicMock())

    await service.close()

    mock_knowledge_retriever.close.assert_awaited_once()
    mock_generator.close.assert_awaited_once()


@pytest.mark.asyncio
async def test_close_does_not_close_injected_knowledge_retriever():
    knowledge_retriever = MagicMock()
    knowledge_retriever.retrieve = AsyncMock(return_value=[])
    knowledge_retriever.close = AsyncMock()

    generator = MagicMock()
    generator.generate = AsyncMock()
    generator.close = AsyncMock()

    service = RAGService(
        session=MagicMock(),
        knowledge_retriever=knowledge_retriever,
        generator=generator,
    )

    await service.close()

    knowledge_retriever.close.assert_not_awaited()
    generator.close.assert_not_awaited()


def test_rejects_mixed_knowledge_retriever_dependencies():
    knowledge_retriever = MagicMock()
    embedding_generator = MagicMock()

    with pytest.raises(
        ValueError,
        match="either knowledge_retriever or its individual dependencies",
    ):
        RAGService(
            session=MagicMock(),
            knowledge_retriever=knowledge_retriever,
            embedding_generator=embedding_generator,
        )


