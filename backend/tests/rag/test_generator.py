
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from openai import AsyncOpenAI

from app.orchestrate.generation.generator import Generator



@pytest.fixture
def mock_client():
    client = AsyncMock(spec=AsyncOpenAI)

    client.chat.completions.create = AsyncMock(
        return_value=SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(
                        content="Theramore was destroyed during the conflict."
                    )
                )
            ]
        )
    )

    return client

@pytest.fixture
def generator(mock_client):
    return Generator(
        model="gpt-4.1-mini",
        client=mock_client,
    )


@pytest.fixture
def sample_messages():
    return [
        {
            "role": "system",
            "content": "Answer using the retrieved context.",
        },
        {
            "role": "user",
            "content": "What happened to Theramore?",
        },
    ]


@pytest.mark.asyncio
async def test_generate_returns_response(
    generator,
    sample_messages,
):
    result = await generator.generate(sample_messages)

    assert result == "Theramore was destroyed during the conflict."


@pytest.mark.asyncio
async def test_generate_calls_openai_api(
    generator,
    mock_client,
    sample_messages,
):
    await generator.generate(sample_messages)

    mock_client.chat.completions.create.assert_awaited_once_with(
        model="gpt-4.1-mini",
        messages=sample_messages,
    )


@pytest.mark.asyncio
async def test_generate_uses_configured_model(
    mock_client,
    sample_messages,
):
    generator = Generator(
        model="custom-model",
        client=mock_client,
    )

    await generator.generate(sample_messages)

    mock_client.chat.completions.create.assert_awaited_once_with(
        model="custom-model",
        messages=sample_messages,
    )


@pytest.mark.asyncio
async def test_generate_strips_response_whitespace(
    generator,
    mock_client,
    sample_messages,
):
    mock_client.chat.completions.create.return_value = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    content="  Theramore was destroyed.  \n"
                )
            )
        ]
    )

    result = await generator.generate(sample_messages)

    assert result == "Theramore was destroyed."


@pytest.mark.asyncio
async def test_generate_rejects_empty_messages(generator):
    with pytest.raises(ValueError, match="Messages cannot be empty"):
        await generator.generate([])


@pytest.mark.asyncio
async def test_generate_rejects_string_as_messages(generator):
    with pytest.raises(ValueError, match="Messages must be a sequence"):
        await generator.generate("invalid messages")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "messages",
    [
        [{"role": "invalid", "content": "Some content."}],
        [{"role": "tool", "content": "Some content."}],
    ],
)
async def test_generate_rejects_invalid_roles(
    generator,
    messages,
):
    with pytest.raises(ValueError, match="Invalid role"):
        await generator.generate(messages)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "content",
    [
        "",
        " ",
        "\n",
        None,
    ],
)
async def test_generate_rejects_empty_message_content(
    generator,
    content,
):
    messages = [
        {
            "role": "user",
            "content": content,
        }
    ]

    with pytest.raises(ValueError, match="Message content"):
        await generator.generate(messages)


@pytest.mark.asyncio
async def test_generate_rejects_non_mapping_message(generator):
    with pytest.raises(ValueError, match="must be a mapping"):
        await generator.generate(["invalid message"])


@pytest.mark.asyncio
async def test_generate_rejects_missing_role(generator):
    messages = [
        {
            "content": "Some content.",
        }
    ]

    with pytest.raises(ValueError, match="Invalid role"):
        await generator.generate(messages)


@pytest.mark.asyncio
async def test_generate_rejects_missing_content(generator):
    messages = [
        {
            "role": "user",
        }
    ]

    with pytest.raises(ValueError, match="Message content"):
        await generator.generate(messages)


@pytest.mark.asyncio
async def test_generate_rejects_no_completion_choices(
    generator,
    mock_client,
    sample_messages,
):
    mock_client.chat.completions.create.return_value = SimpleNamespace(
        choices=[]
    )

    with pytest.raises(
        RuntimeError,
        match="no completion choices",
    ):
        await generator.generate(sample_messages)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "content",
    [
        None,
        "",
        " ",
    ],
)
async def test_generate_rejects_empty_api_response(
    generator,
    mock_client,
    sample_messages,
    content,
):
    mock_client.chat.completions.create.return_value = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content=content)
            )
        ]
    )

    with pytest.raises(
        RuntimeError,
        match="empty response",
    ):
        await generator.generate(sample_messages)


@pytest.mark.asyncio
async def test_generate_propagates_api_errors(
    generator,
    mock_client,
    sample_messages,
):
    mock_client.chat.completions.create.side_effect = RuntimeError(
        "API connection failed."
    )

    with pytest.raises(RuntimeError, match="API connection failed"):
        await generator.generate(sample_messages)


@pytest.mark.asyncio
async def test_close_does_not_close_external_client(
    generator,
    mock_client,
):
    await generator.close()

    mock_client.close.assert_not_awaited()


@pytest.mark.asyncio
async def test_close_closes_owned_client(monkeypatch):
    mock_client = AsyncMock(spec=AsyncOpenAI)

    monkeypatch.setattr(
        "app.orchestrate.generation.generator.settings.OPENAI_API_KEY",
        "test-api-key",
    )

    monkeypatch.setattr(
        "app.orchestrate.generation.generator.AsyncOpenAI",
        lambda **kwargs: mock_client,
    )

    generator = Generator()

    await generator.close()

    mock_client.close.assert_awaited_once()
