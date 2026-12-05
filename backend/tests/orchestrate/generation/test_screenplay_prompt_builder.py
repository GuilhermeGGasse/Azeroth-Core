
import pytest

from app.orchestrate.generation.screenplay_prompt_builder import (
    ScreenplayPromptBuilder,
)


@pytest.fixture
def builder():
    return ScreenplayPromptBuilder()


@pytest.fixture
def base_data():
    return {
        "project_name": "Azeroth Institute",
        "idea_title": "The Fall of Theramore",
        "idea_description": "A documentary about Theramore's history.",
        "section_title": "The Destruction",
        "section_summary": "The events leading to Theramore's destruction.",
        "knowledge_context": "Relevant Warcraft lore.",
    }


def test_build_includes_previous_content_context(
    builder,
    base_data,
):
    messages = builder.build(
        **base_data,
        previous_content_context=(
            "Theramore was established in Kalimdor."
        ),
    )

    user_prompt = messages[1]["content"]

    assert "<previously_covered_content>" in user_prompt
    assert (
        "Theramore was established in Kalimdor."
        in user_prompt
    )
    assert (
        "avoid repeating information"
        in user_prompt
    )


def test_build_without_previous_content_context(
    builder,
    base_data,
):
    messages = builder.build(**base_data)

    user_prompt = messages[1]["content"]

    assert (
        "No previous screenplay sections are available."
        in user_prompt
    )
    assert "<previously_covered_content>" not in user_prompt


def test_build_normalizes_previous_content_context(
    builder,
    base_data,
):
    messages = builder.build(
        **base_data,
        previous_content_context=(
            "  Previously covered information.  \n"
        ),
    )

    user_prompt = messages[1]["content"]

    assert (
        "Previously covered information."
        in user_prompt
    )
    assert (
        "  Previously covered information.  "
        not in user_prompt
    )


def test_build_rejects_invalid_previous_content_context(
    builder,
    base_data,
):
    with pytest.raises(
        ValueError,
        match="Previous content context must be a string.",
    ):
        builder.build(
            **base_data,
            previous_content_context=123,
        )


def test_system_prompt_contains_narrative_continuity_rules(
    builder,
):
    system_prompt = builder.SYSTEM_PROMPT

    assert "3. NARRATIVE CONTINUITY" in system_prompt
    assert "Prioritize narrative progression" in system_prompt
    assert "Do not repeat explanations" in system_prompt
    assert "genuinely new perspective" in system_prompt
