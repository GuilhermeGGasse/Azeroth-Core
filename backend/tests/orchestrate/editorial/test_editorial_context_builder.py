
from types import SimpleNamespace

import pytest

from app.orchestrate.editorial.editorial_context_builder import (
    EditorialContextBuilder,
)


@pytest.fixture
def builder():
    return EditorialContextBuilder()


def make_screenplay(
    section_index: int,
    section_title: str,
    title: str,
    narrations: list[str],
):
    return SimpleNamespace(
        section_index=section_index,
        section_title=section_title,
        title=title,
        content={
            "blocks": [
                {
                    "index": index,
                    "title": f"Block {index}",
                    "narration": narration,
                    "visual_direction": "Visual content must not appear.",
                }
                for index, narration in enumerate(narrations)
            ]
        },
    )


def test_returns_empty_context_without_screenplays(builder):
    result = builder.build(
        screenplays=[],
        current_section_index=2,
    )

    assert result == ""


def test_returns_empty_context_for_first_section(builder):
    screenplays = [
        make_screenplay(0, "Introduction", "Introduction", ["Previous content"])
    ]

    result = builder.build(
        screenplays=screenplays,
        current_section_index=0,
    )

    assert result == ""


def test_includes_only_previous_sections(builder):
    screenplays = [
        make_screenplay(0, "Introduction", "Opening", ["First narration"]),
        make_screenplay(1, "Invasion", "The Invasion", ["Second narration"]),
        make_screenplay(2, "Aftermath", "The Aftermath", ["Future narration"]),
    ]

    result = builder.build(
        screenplays=screenplays,
        current_section_index=2,
    )

    assert "First narration" in result
    assert "Second narration" in result
    assert "Future narration" not in result


def test_selects_latest_version_of_each_section(builder):
    screenplays = [
        make_screenplay(0, "Introduction", "Latest version", ["Latest narration"]),
        make_screenplay(0, "Introduction", "Older version", ["Older narration"]),
        make_screenplay(1, "Invasion", "Invasion", ["Invasion narration"]),
    ]

    result = builder.build(
        screenplays=screenplays,
        current_section_index=2,
    )

    assert "Latest narration" in result
    assert "Older narration" not in result


def test_orders_sections_by_index(builder):
    screenplays = [
        make_screenplay(1, "Second chapter", "Second", ["Second narration"]),
        make_screenplay(0, "First chapter", "First", ["First narration"]),
    ]

    result = builder.build(
        screenplays=screenplays,
        current_section_index=2,
    )

    assert result.index("First chapter") < result.index("Second chapter")


def test_excludes_visual_directions(builder):
    screenplays = [
        make_screenplay(0, "Introduction", "Opening", ["Narration content"]),
    ]

    result = builder.build(
        screenplays=screenplays,
        current_section_index=1,
    )

    assert "Narration content" in result
    assert "Visual content must not appear." not in result


def test_ignores_sections_without_valid_narration(builder):
    screenplay = SimpleNamespace(
        section_index=0,
        section_title="Empty section",
        title="Empty",
        content={"blocks": [{"index": 0, "narration": "  "}]},
    )

    result = builder.build(
        screenplays=[screenplay],
        current_section_index=1,
    )

    assert result == ""
