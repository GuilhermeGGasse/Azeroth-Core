
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
from pydantic import BaseModel

from app.orchestrate.generation.generator import Generator


class ExampleSection(BaseModel):
    title: str
    summary: str


class ExampleResponse(BaseModel):
    title: str
    duration_minutes: int
    sections: list[ExampleSection]


@pytest.fixture
def mock_client():
    client = MagicMock()
    client.chat.completions.parse = AsyncMock()
    client.close = AsyncMock()
    return client


@pytest.fixture
def generator(mock_client):
    return Generator(client=mock_client)


@pytest.fixture
def valid_messages():
    return [
        {
            "role": "system",
            "content": "Generate structured content.",
        },
        {
            "role": "user",
            "content": "Create a Warcraft video idea.",
        },
    ]


@pytest.fixture
def parsed_response():
    return ExampleResponse(
        title="The Fall of Lordaeron",
        duration_minutes=30,
        sections=[
            ExampleSection(
                title="Introduction",
                summary="Present the historical context of Lordaeron.",
            ),
            ExampleSection(
                title="The Fall",
                summary="Explain the events that led to the kingdom's downfall.",
            ),
            ExampleSection(
                title="Conclusion",
                summary="Discuss the consequences of the kingdom's fall.",
            ),
        ],
    )


def create_completion_response(
    parsed=None,
    refusal=None,
    choices=None,
):
    if choices is None:
        message = SimpleNamespace(
            parsed=parsed,
            refusal=refusal,
        )

        choices = [
            SimpleNamespace(message=message)
        ]

    return SimpleNamespace(choices=choices)


@pytest.mark.asyncio
class TestGeneratorStructured:

    async def test_generate_structured_returns_pydantic_instance(
        self,
        generator,
        mock_client,
        valid_messages,
        parsed_response,
    ):
        mock_client.chat.completions.parse.return_value = (
            create_completion_response(parsed=parsed_response)
        )

        result = await generator.generate_structured(
            messages=valid_messages,
            response_format=ExampleResponse,
        )

        assert isinstance(result, ExampleResponse)
        assert result.title == "The Fall of Lordaeron"
        assert result.duration_minutes == 30

        assert len(result.sections) == 3
        assert isinstance(result.sections[0], ExampleSection)
        assert result.sections[0].title == "Introduction"
        assert (
            result.sections[0].summary
            == "Present the historical context of Lordaeron."
        )

    async def test_generate_structured_sends_correct_response_format(
        self,
        generator,
        mock_client,
        valid_messages,
        parsed_response,
    ):
        mock_client.chat.completions.parse.return_value = (
            create_completion_response(parsed=parsed_response)
        )

        await generator.generate_structured(
            messages=valid_messages,
            response_format=ExampleResponse,
        )

        mock_client.chat.completions.parse.assert_awaited_once()

        call_kwargs = (
            mock_client.chat.completions.parse.await_args.kwargs
        )

        assert call_kwargs["model"] == generator.model
        assert call_kwargs["messages"] == valid_messages
        assert call_kwargs["response_format"] is ExampleResponse

    async def test_generate_structured_rejects_non_pydantic_response_format(
        self,
        generator,
        mock_client,
        valid_messages,
    ):
        with pytest.raises(
            ValueError,
            match="Response format must be a Pydantic BaseModel class.",
        ):
            await generator.generate_structured(
                messages=valid_messages,
                response_format=dict,
            )

        mock_client.chat.completions.parse.assert_not_awaited()

    async def test_generate_structured_rejects_invalid_messages(
        self,
        generator,
        mock_client,
    ):
        with pytest.raises(
            ValueError,
            match="Messages cannot be empty.",
        ):
            await generator.generate_structured(
                messages=[],
                response_format=ExampleResponse,
            )

        mock_client.chat.completions.parse.assert_not_awaited()

    async def test_generate_structured_rejects_response_without_choices(
        self,
        generator,
        mock_client,
        valid_messages,
    ):
        mock_client.chat.completions.parse.return_value = (
            create_completion_response(choices=[])
        )

        with pytest.raises(
            RuntimeError,
            match="OpenAI returned no completion choices.",
        ):
            await generator.generate_structured(
                messages=valid_messages,
                response_format=ExampleResponse,
            )

    async def test_generate_structured_handles_model_refusal(
        self,
        generator,
        mock_client,
        valid_messages,
    ):
        mock_client.chat.completions.parse.return_value = (
            create_completion_response(
                refusal="I cannot fulfill this request."
            )
        )

        with pytest.raises(
            RuntimeError,
            match="OpenAI refused to generate the requested content.",
        ):
            await generator.generate_structured(
                messages=valid_messages,
                response_format=ExampleResponse,
            )

    async def test_generate_structured_rejects_missing_parsed_content(
        self,
        generator,
        mock_client,
        valid_messages,
    ):
        mock_client.chat.completions.parse.return_value = (
            create_completion_response(parsed=None)
        )

        with pytest.raises(
            RuntimeError,
            match="OpenAI returned no valid structured response.",
        ):
            await generator.generate_structured(
                messages=valid_messages,
                response_format=ExampleResponse,
            )

    async def test_generate_structured_rejects_wrong_parsed_type(
        self,
        generator,
        mock_client,
        valid_messages,
    ):
        wrong_response = ExampleResponse(
            title="The Fall of Lordaeron",
            duration_minutes=30,
            sections=[
                ExampleSection(
                    title="Introduction",
                    summary="Historical context.",
                ),
            ],
        )

        mock_client.chat.completions.parse.return_value = (
            create_completion_response(parsed=wrong_response)
        )

        class DifferentResponse(BaseModel):
            title: str

        with pytest.raises(
            RuntimeError,
            match="OpenAI returned no valid structured response.",
        ):
            await generator.generate_structured(
                messages=valid_messages,
                response_format=DifferentResponse,
            )

    async def test_close_does_not_close_external_client(
        self,
        generator,
        mock_client,
    ):
        await generator.close()

        mock_client.close.assert_not_awaited()
