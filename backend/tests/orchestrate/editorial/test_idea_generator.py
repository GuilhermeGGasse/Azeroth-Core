
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.domains.ideas.schemas import (
    IdeaDurationMinutes,
    IdeaGeneratedContent,
    IdeaSection,
)
from app.orchestrate.editorial.idea_generator import IdeaGenerator
from app.orchestrate.generation.generator import Generator
from app.orchestrate.generation.idea_prompt_builder import (
    IdeaPromptBuilder,
)


@pytest.fixture
def messages():
    return [
        {
            "role": "system",
            "content": "Generate one Warcraft video idea.",
        },
        {
            "role": "user",
            "content": "Create an idea about Arthas.",
        },
    ]


@pytest.fixture
def generated_content():
    return IdeaGeneratedContent(
        title="The Fall of Arthas",
        description=(
            "An explanatory video exploring the events "
            "surrounding Arthas's fall."
        ),
        duration_minutes=IdeaDurationMinutes.THIRTY,
        editorial_rationale=(
            "The topic offers an opportunity to explore "
            "one of Warcraft's major narrative developments."
        ),
        sections=[
            IdeaSection(
                title="Introduction",
                summary="Introduce Arthas and the context of his story.",
            ),
            IdeaSection(
                title="The Fall of Lordaeron",
                summary="Explore the events that led to Arthas's downfall.",
            ),
            IdeaSection(
                title="The Lich King",
                summary="Explain Arthas's transformation and its consequences.",
            ),
            IdeaSection(
                title="Conclusion",
                summary="Summarize the significance of Arthas's story.",
            ),
        ],
    )


@pytest.fixture
def mock_prompt_builder(messages):
    prompt_builder = MagicMock(spec=IdeaPromptBuilder)
    prompt_builder.build.return_value = messages
    return prompt_builder


@pytest.fixture
def mock_generator(generated_content):
    generator = MagicMock(spec=Generator)
    generator.generate_structured = AsyncMock(
        return_value=generated_content
    )
    return generator


@pytest.fixture
def idea_generator(mock_generator, mock_prompt_builder):
    return IdeaGenerator(
        generator=mock_generator,
        prompt_builder=mock_prompt_builder,
    )


@pytest.mark.asyncio
class TestIdeaGenerator:

    async def test_generate_returns_generated_content(
        self,
        idea_generator,
        generated_content,
    ):
        result = await idea_generator.generate(
            project_name="Warcraft Lore",
            knowledge_context="Retrieved Warcraft context.",
        )

        assert result is generated_content
        assert isinstance(result, IdeaGeneratedContent)
        assert result.sections == generated_content.sections
        assert len(result.sections) == 4

    async def test_generate_preserves_section_structure(
        self,
        idea_generator,
        generated_content,
    ):
        result = await idea_generator.generate(
            project_name="Warcraft Lore",
            knowledge_context="Retrieved Warcraft context.",
        )

        assert all(
            isinstance(section, IdeaSection)
            for section in result.sections
        )

        assert result.sections[0].title == "Introduction"
        assert result.sections[0].summary == (
            "Introduce Arthas and the context of his story."
        )

        assert result.sections[-1].title == "Conclusion"

    async def test_generate_builds_prompt_with_correct_arguments(
        self,
        idea_generator,
        mock_prompt_builder,
    ):
        await idea_generator.generate(
            project_name="Warcraft Lore",
            knowledge_context="Retrieved Warcraft context.",
            research_query="What happened to Arthas?",
            research_result="Research findings.",
            generation_prompt="Focus on the narrative consequences.",
        )

        mock_prompt_builder.build.assert_called_once_with(
            project_name="Warcraft Lore",
            knowledge_context="Retrieved Warcraft context.",
            research_query="What happened to Arthas?",
            research_result="Research findings.",
            generation_prompt="Focus on the narrative consequences.",
        )

    async def test_generate_passes_messages_to_structured_generator(
        self,
        idea_generator,
        mock_generator,
        messages,
    ):
        await idea_generator.generate(
            project_name="Warcraft Lore",
            knowledge_context="Retrieved Warcraft context.",
        )

        mock_generator.generate_structured.assert_awaited_once_with(
            messages=messages,
            response_format=IdeaGeneratedContent,
        )

    async def test_generate_supports_optional_research(
        self,
        idea_generator,
        mock_prompt_builder,
    ):
        await idea_generator.generate(
            project_name="Warcraft Lore",
            knowledge_context="Retrieved Warcraft context.",
        )

        mock_prompt_builder.build.assert_called_once_with(
            project_name="Warcraft Lore",
            knowledge_context="Retrieved Warcraft context.",
            research_query=None,
            research_result=None,
            generation_prompt=None,
        )

    async def test_generate_supports_empty_knowledge_context(
        self,
        idea_generator,
        mock_prompt_builder,
    ):
        await idea_generator.generate(
            project_name="Warcraft Lore",
            knowledge_context="",
        )

        mock_prompt_builder.build.assert_called_once_with(
            project_name="Warcraft Lore",
            knowledge_context="",
            research_query=None,
            research_result=None,
            generation_prompt=None,
        )

    async def test_generate_propagates_generator_errors(
        self,
        mock_generator,
        mock_prompt_builder,
    ):
        mock_generator.generate_structured.side_effect = RuntimeError(
            "OpenAI generation failed."
        )

        idea_generator = IdeaGenerator(
            generator=mock_generator,
            prompt_builder=mock_prompt_builder,
        )

        with pytest.raises(
            RuntimeError,
            match="OpenAI generation failed.",
        ):
            await idea_generator.generate(
                project_name="Warcraft Lore",
                knowledge_context="Retrieved context.",
            )

    async def test_generate_propagates_prompt_builder_errors(
        self,
        mock_generator,
        mock_prompt_builder,
    ):
        mock_prompt_builder.build.side_effect = ValueError(
            "Project name cannot be empty."
        )

        idea_generator = IdeaGenerator(
            generator=mock_generator,
            prompt_builder=mock_prompt_builder,
        )

        with pytest.raises(
            ValueError,
            match="Project name cannot be empty.",
        ):
            await idea_generator.generate(
                project_name="",
                knowledge_context="Retrieved context.",
            )

        mock_generator.generate_structured.assert_not_awaited()

    async def test_initializes_default_prompt_builder(
        self,
        mock_generator,
    ):
        idea_generator = IdeaGenerator(
            generator=mock_generator,
        )

        assert isinstance(
            idea_generator.prompt_builder,
            IdeaPromptBuilder,
        )
