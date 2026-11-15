
import pytest

from app.orchestrate.generation.prompt_builder import PromptBuilder


@pytest.fixture
def prompt_builder():
    return PromptBuilder()


@pytest.fixture
def sample_context():
    return (
        "[SOURCE 1]\n"
        "Title: Theramore Isle\n"
        "Source key: warcraft-wiki:page:542475\n"
        "Section: History > Destruction\n"
        "Similarity: 0.8500\n"
        "URL: https://warcraft.wiki.gg/wiki/Theramore_Isle\n"
        "Content:\n"
        "Theramore was destroyed during the conflict."
    )


def test_build_returns_system_and_user_messages(
    prompt_builder,
    sample_context,
):
    messages = prompt_builder.build(
        user_question="What happened to Theramore?",
        context=sample_context,
    )

    assert len(messages) == 2
    assert messages[0]["role"] == "system"
    assert messages[1]["role"] == "user"


def test_build_includes_system_instructions(
    prompt_builder,
    sample_context,
):
    messages = prompt_builder.build(
        user_question="What happened to Theramore?",
        context=sample_context,
    )

    system_prompt = messages[0]["content"]

    assert "GROUNDING" in system_prompt
    assert "ACCURACY" in system_prompt
    assert "INSUFFICIENT INFORMATION" in system_prompt
    assert "SOURCE REFERENCES" in system_prompt
    assert "CONTEXT SECURITY" in system_prompt
    assert "RESPONSE QUALITY" in system_prompt


def test_build_includes_user_question(
    prompt_builder,
    sample_context,
):
    question = "What happened during the fall of Theramore?"

    messages = prompt_builder.build(
        user_question=question,
        context=sample_context,
    )

    assert question in messages[1]["content"]


def test_build_includes_retrieved_context(
    prompt_builder,
    sample_context,
):
    messages = prompt_builder.build(
        user_question="What happened to Theramore?",
        context=sample_context,
    )

    user_prompt = messages[1]["content"]

    assert sample_context in user_prompt
    assert "<retrieved_context>" in user_prompt
    assert "</retrieved_context>" in user_prompt


def test_build_handles_empty_context(prompt_builder):
    messages = prompt_builder.build(
        user_question="What happened to Theramore?",
        context="",
    )

    user_prompt = messages[1]["content"]

    assert "No relevant information was retrieved." in user_prompt
    assert "What happened to Theramore?" in user_prompt
    assert "<retrieved_context>" not in user_prompt


def test_build_handles_whitespace_context(prompt_builder):
    messages = prompt_builder.build(
        user_question="What happened to Theramore?",
        context="   \n   ",
    )

    user_prompt = messages[1]["content"]

    assert "No relevant information was retrieved." in user_prompt


@pytest.mark.parametrize(
    "question",
    [
        "",
        " ",
        "\n",
        "\t",
    ],
)
def test_build_rejects_empty_questions(
    prompt_builder,
    question,
):
    with pytest.raises(ValueError, match="User question cannot be empty"):
        prompt_builder.build(
            user_question=question,
            context="Some context.",
        )


def test_build_rejects_non_string_question(prompt_builder):
    with pytest.raises(ValueError, match="User question cannot be empty"):
        prompt_builder.build(
            user_question=None,
            context="Some context.",
        )


def test_build_rejects_non_string_context(prompt_builder):
    with pytest.raises(ValueError, match="Context must be a string"):
        prompt_builder.build(
            user_question="What happened to Theramore?",
            context=None,
        )


def test_build_preserves_source_references(
    prompt_builder,
    sample_context,
):
    messages = prompt_builder.build(
        user_question="What happened to Theramore?",
        context=sample_context,
    )

    user_prompt = messages[1]["content"]

    assert "[SOURCE 1]" in user_prompt
    assert "warcraft-wiki:page:542475" in user_prompt


def test_build_strips_question_whitespace(prompt_builder):
    messages = prompt_builder.build(
        user_question="  What happened to Theramore?  ",
        context="Some context.",
    )

    assert "What happened to Theramore?" in messages[1]["content"]
    assert "  What happened to Theramore?  " not in messages[1]["content"]


def test_build_strips_context_whitespace(prompt_builder):
    messages = prompt_builder.build(
        user_question="What happened to Theramore?",
        context="  Some context.  ",
    )

    assert "Some context." in messages[1]["content"]
    assert "<retrieved_context>\nSome context.\n</retrieved_context>" in (
        messages[1]["content"]
    )


def test_build_returns_expected_message_structure(
    prompt_builder,
    sample_context,
):
    messages = prompt_builder.build(
        user_question="What happened to Theramore?",
        context=sample_context,
    )

    for message in messages:
        assert set(message.keys()) == {"role", "content"}
        assert isinstance(message["role"], str)
        assert isinstance(message["content"], str)
