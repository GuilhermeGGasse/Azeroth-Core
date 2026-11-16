
from collections.abc import Mapping, Sequence
from typing import TypeVar

from openai import AsyncOpenAI
from pydantic import BaseModel

from app.core.config import settings


T = TypeVar("T", bound=BaseModel)


class Generator:
    """
    Generates responses using the OpenAI Chat Completions API.
    """

    ALLOWED_ROLES = {
        "system",
        "developer",
        "user",
        "assistant",
    }

    def __init__(
        self,
        model: str = "gpt-4.1-mini",
        client: AsyncOpenAI | None = None,
        timeout: float = 60.0,
        max_retries: int = 3,
    ):
        if not isinstance(model, str) or not model.strip():
            raise ValueError("Model cannot be empty.")

        if timeout <= 0:
            raise ValueError("Timeout must be greater than zero.")

        if max_retries < 0:
            raise ValueError("Max retries cannot be negative.")

        self.model = model
        self._owns_client = client is None

        if client is not None:
            self.client = client
        else:
            if not settings.OPENAI_API_KEY:
                raise ValueError("OPENAI_API_KEY is not configured.")

            self.client = AsyncOpenAI(
                api_key=settings.OPENAI_API_KEY,
                timeout=timeout,
                max_retries=max_retries,
            )

    async def generate(
        self,
        messages: Sequence[Mapping[str, str]],
    ) -> str:
        """
        Sends messages to OpenAI and returns the generated response.
        """

        self._validate_messages(messages)

        response = await self.client.chat.completions.create(
            model=self.model,
            messages=[
                {
                    "role": message["role"],
                    "content": message["content"],
                }
                for message in messages
            ],
        )

        if not response.choices:
            raise RuntimeError(
                "OpenAI returned no completion choices."
            )

        content = response.choices[0].message.content

        if not isinstance(content, str) or not content.strip():
            raise RuntimeError(
                "OpenAI returned an empty response."
            )

        return content.strip()

    async def generate_structured(
        self,
        messages: Sequence[Mapping[str, str]],
        response_format: type[T],
    ) -> T:
        """
        Generates a structured response validated against a Pydantic model.
        """

        self._validate_messages(messages)

        if not isinstance(response_format, type) or not issubclass(
            response_format, BaseModel
        ):
            raise ValueError(
                "Response format must be a Pydantic BaseModel class."
            )

        response = await self.client.chat.completions.parse(
            model=self.model,
            messages=[
                {
                    "role": message["role"],
                    "content": message["content"],
                }
                for message in messages
            ],
            response_format=response_format,
        )

        if not response.choices:
            raise RuntimeError(
                "OpenAI returned no completion choices."
            )

        message = response.choices[0].message

        if message.refusal:
            raise RuntimeError(
                "OpenAI refused to generate the requested content."
            )

        parsed = message.parsed

        if not isinstance(parsed, response_format):
            raise RuntimeError(
                "OpenAI returned no valid structured response."
            )

        return parsed

    def _validate_messages(
        self,
        messages: Sequence[Mapping[str, str]],
    ) -> None:
        """Validates the message structure before sending."""

        if not isinstance(messages, Sequence) or isinstance(
            messages, (str, bytes)
        ):
            raise ValueError("Messages must be a sequence.")

        if not messages:
            raise ValueError("Messages cannot be empty.")

        for index, message in enumerate(messages):
            if not isinstance(message, Mapping):
                raise ValueError(
                    f"Message at index {index} must be a mapping."
                )

            role = message.get("role")
            content = message.get("content")

            if role not in self.ALLOWED_ROLES:
                raise ValueError(
                    f"Invalid role at message index {index}: {role}"
                )

            if not isinstance(content, str) or not content.strip():
                raise ValueError(
                    f"Message content at index {index} cannot be empty."
                )

    async def close(self) -> None:
        """Closes the OpenAI client if owned by this instance."""

        if self._owns_client:
            await self.client.close()
