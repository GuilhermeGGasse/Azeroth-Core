
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.domains.screenplays.schemas import (
    ScreenplayBlock,
    ScreenplayContent,
    ScreenplayGeneratedContent,
)
from app.orchestrate.editorial.screenplay_generator import ScreenplayGenerator


@pytest.fixture
def generated_content():
    return ScreenplayGeneratedContent(
        title="The Fall of Theramore",
        content=ScreenplayContent(
            blocks=[
                ScreenplayBlock(
                    index=0,
                    title="Historical context",
                    narration="Theramore was established as a strategic settlement in Kalimdor.",
                    visual_direction="Show Theramore's location on the map of Kalimdor.",
                ),
                ScreenplayBlock(
                    index=1,
                    title="The destruction",
                    narration="The city was destroyed during the conflict with Garrosh Hellscream.",
                    visual_direction="Present an overview of Theramore before and after its destruction.",
                ),
            ]
        ),
    )


@pytest.fixture
def prompt_builder():
    builder = MagicMock()
    builder.build.return_value = [
        {"role": "system", "content": "System instructions"},
        {"role": "user", "content": "Screenplay generation context"},
    ]
    return builder


@pytest.fixture
def generator():
    mock = MagicMock()
    mock.generate_structured = AsyncMock()
    return mock


@pytest.fixture
def screenplay_generator(generator, prompt_builder):
    return ScreenplayGenerator(
        generator=generator,
        prompt_builder=prompt_builder,
    )


@pytest.mark.asyncio
async def test_generate_returns_structured_content(
    screenplay_generator,
    generator,
    generated_content,
):
    generator.generate_structured.return_value = generated_content

    result = await screenplay_generator.generate(
        project_name="Warcraft Lore",
        idea_title="The Fall of Theramore",
        idea_description="An educational video about the destruction of Theramore.",
        section_title="The destruction",
        section_summary="Explain the events that led to the destruction of the city.",
        knowledge_context="Retrieved Warcraft lore context.",
    )

    assert result == generated_content
    assert isinstance(result, ScreenplayGeneratedContent)


@pytest.mark.asyncio
async def test_generate_calls_prompt_builder_with_correct_arguments(
    screenplay_generator,
    prompt_builder,
    generator,
    generated_content,
):
    generator.generate_structured.return_value = generated_content

    await screenplay_generator.generate(
        project_name="Warcraft Lore",
        idea_title="The Fall of Theramore",
        idea_description="An educational video about the destruction of Theramore.",
        section_title="The destruction",
        section_summary="Explain the events that led to the destruction of the city.",
        knowledge_context="Retrieved Warcraft lore context.",
        research_query="What happened to Theramore?",
        research_result="Research material about the destruction of Theramore.",
    )

    prompt_builder.build.assert_called_once_with(
        project_name="Warcraft Lore",
        idea_title="The Fall of Theramore",
        idea_description="An educational video about the destruction of Theramore.",
        section_title="The destruction",
        section_summary="Explain the events that led to the destruction of the city.",
        knowledge_context="Retrieved Warcraft lore context.",
        previous_content_context="",
        research_query="What happened to Theramore?",
        research_result="Research material about the destruction of Theramore.",
    )


@pytest.mark.asyncio
async def test_generate_calls_structured_generator_with_correct_arguments(
    screenplay_generator,
    generator,
    prompt_builder,
    generated_content,
):
    generator.generate_structured.return_value = generated_content

    await screenplay_generator.generate(
        project_name="Warcraft Lore",
        idea_title="The Fall of Theramore",
        idea_description="An educational video about Theramore.",
        section_title="The destruction",
        section_summary="Explain the destruction of the city.",
        knowledge_context="Retrieved context.",
    )

    generator.generate_structured.assert_awaited_once_with(
        messages=prompt_builder.build.return_value,
        response_format=ScreenplayGeneratedContent,
    )


@pytest.mark.asyncio
async def test_generate_without_research(
    screenplay_generator,
    prompt_builder,
    generator,
    generated_content,
):
    generator.generate_structured.return_value = generated_content

    await screenplay_generator.generate(
        project_name="Warcraft Lore",
        idea_title="The Fall of Theramore",
        idea_description="An educational video about Theramore.",
        section_title="The destruction",
        section_summary="Explain the destruction of the city.",
        knowledge_context="Retrieved context.",
    )

    prompt_builder.build.assert_called_once_with(
        project_name="Warcraft Lore",
        idea_title="The Fall of Theramore",
        idea_description="An educational video about Theramore.",
        section_title="The destruction",
        section_summary="Explain the destruction of the city.",
        knowledge_context="Retrieved context.",
        previous_content_context="",
        research_query=None,
        research_result=None,
    )


@pytest.mark.asyncio
async def test_generate_propagates_generator_exception(
    screenplay_generator,
    generator,
):
    generator.generate_structured.side_effect = RuntimeError(
        "Generation service unavailable."
    )

    with pytest.raises(RuntimeError, match="Generation service unavailable."):
        await screenplay_generator.generate(
            project_name="Warcraft Lore",
            idea_title="The Fall of Theramore",
            idea_description="An educational video about Theramore.",
            section_title="The destruction",
            section_summary="Explain the destruction of the city.",
            knowledge_context="Retrieved context.",
        )


def test_default_prompt_builder_is_created():
    generator = MagicMock()

    screenplay_generator = ScreenplayGenerator(
        generator=generator,
    )

    assert screenplay_generator.prompt_builder is not None
