import pytest

from app.ingestion.parsers.document_parser import DocumentParser

from textwrap import dedent

@pytest.fixture
def parser():
    return DocumentParser()


def test_parse_html_document(parser):
    html = """
    <h2>History</h2>
    <p>Historical information.</p>
    <a href="/wiki/Stormwind">Stormwind</a>
    <ul>
        <li>Alliance</li>
    </ul>
    """

    document = parser.parse(
        html,
        content_model="html",
        content_format="text/html",
    )

    assert document.source_format == "html"
    assert document.text
    assert len(document.sections) == 1
    assert document.sections[0].title == "History"

    assert len(document.links) == 1
    assert document.links[0].target == "/wiki/Stormwind"
    assert document.links[0].link_type == "internal"

    assert len(document.lists) == 1
    assert document.lists[0].items[0].text == "Alliance"


def test_parse_wikitext_document(parser):
    content = dedent("""
    Introduction text.

    == History ==
    Historical information.
""").strip()

    document = parser.parse(
        content,
        content_model="wikitext",
        content_format="text/x-wiki",
    )

    assert document.source_format == "wikitext"
    assert document.lead_text
    assert "Introduction text." in document.lead_text

    assert len(document.sections) == 1
    assert document.sections[0].title == "History"


def test_parse_wikitext_internal_and_external_links(parser):
    content = """
    [[Stormwind|Stormwind City]]
    [https://example.com Example]
    """

    document = parser.parse(
        content,
        content_model="wikitext",
    )

    assert len(document.links) == 2
    assert document.links[0].link_type == "internal"
    assert document.links[1].link_type == "external"


def test_parse_rejects_unsupported_format(parser):
    with pytest.raises(ValueError):
        parser.parse(
            "Some content",
            content_model="unknown",
        )


def test_parse_rejects_conflicting_formats(parser):
    with pytest.raises(ValueError):
        parser.parse(
            "Some content",
            content_model="wikitext",
            content_format="text/html",
        )


def test_parse_requires_format_metadata(parser):
    with pytest.raises(ValueError):
        parser.parse("Some content")


def test_parse_rejects_non_string_content(parser):
    with pytest.raises(TypeError):
        parser.parse(
            None,
            content_model="html",
        )


def test_parse_preserves_format_metadata(parser):
    document = parser.parse(
        "<p>Content</p>",
        content_model="html",
        content_format="text/html",
    )

    assert document.metadata["content_model"] == "html"
    assert document.metadata["content_format"] == "text/html"
