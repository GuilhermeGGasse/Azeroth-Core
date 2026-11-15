
import pytest

import mwparserfromhell

from app.ingestion.parsers.wikitext_parser import (
    ExternalLink,
    WikiLink,
    WikiReference,
    WikiTemplate,
    WikitextDocument,
    WikitextParser,
)

@pytest.fixture
def parser():
    return WikitextParser()


# ---------------------------------------------------------
# Basic content parsing
# ---------------------------------------------------------


def test_parse_simple_paragraph(parser):
    result = parser.parse("Stormwind is a human city.")

    assert isinstance(result, WikitextDocument)
    assert result.text == "Stormwind is a human city."
    assert result.lead_text == "Stormwind is a human city."


def test_parse_multiple_paragraphs(parser):
    wikitext = """
First paragraph.

Second paragraph.
"""

    result = parser.parse(wikitext)

    assert "First paragraph." in result.text
    assert "Second paragraph." in result.text
    assert "First paragraph." in result.lead_text
    assert "Second paragraph." in result.lead_text


def test_parse_unicode_content(parser):
    wikitext = "The world of Azeroth contains many races."

    result = parser.parse(wikitext)

    assert result.text == wikitext


def test_parse_empty_content(parser):
    result = parser.parse("")

    assert result.text == ""
    assert result.lead_text == ""
    assert result.sections == ()
    assert result.internal_links == ()
    assert result.external_links == ()
    assert result.categories == ()
    assert result.references == ()
    assert result.templates == ()


def test_parse_non_string_content(parser):
    with pytest.raises(TypeError):
        parser.parse(None)


# ---------------------------------------------------------
# Section hierarchy
# ---------------------------------------------------------


def test_parse_single_heading(parser):
    wikitext = """
== History ==
Stormwind has a long history.
"""

    result = parser.parse(wikitext)

    assert len(result.sections) == 1

    section = result.sections[0]

    assert section.title == "History"
    assert section.level == 2
    assert "Stormwind has a long history." in section.text


def test_parse_nested_headings(parser):
    wikitext = """
== History ==
General historical information.

=== First War ===
The city was destroyed.

=== Second War ===
The city was rebuilt.
"""

    result = parser.parse(wikitext)

    history = result.sections[0]

    assert history.title == "History"
    assert len(history.children) == 2

    assert history.children[0].title == "First War"
    assert history.children[0].level == 3

    assert history.children[1].title == "Second War"
    assert history.children[1].level == 3


def test_preserve_section_hierarchy(parser):
    wikitext = """
== History ==
Historical information.

=== Early History ===
Early events.

==== Ancient Era ====
Ancient events.

== Geography ==
Geographical information.
"""

    result = parser.parse(wikitext)

    assert len(result.sections) == 2

    history = result.sections[0]
    geography = result.sections[1]

    assert history.title == "History"
    assert geography.title == "Geography"

    assert len(history.children) == 1

    early_history = history.children[0]

    assert early_history.title == "Early History"
    assert len(early_history.children) == 1

    ancient_era = early_history.children[0]

    assert ancient_era.title == "Ancient Era"
    assert ancient_era.level == 4


def test_parse_content_without_headings(parser):
    wikitext = "This document has no sections."

    result = parser.parse(wikitext)

    assert result.sections == ()
    assert result.lead_text == wikitext


def test_preserve_lead_text_before_sections(parser):
    wikitext = """
Stormwind is a human city.

== History ==
Historical information.
"""

    result = parser.parse(wikitext)

    assert "Stormwind is a human city." in result.lead_text
    assert len(result.sections) == 1

def test_parse_heading_with_skipped_level(parser):
    wikitext = """
== History ==
Historical information.

==== Ancient Era ====
Ancient events.
"""

    result = parser.parse(wikitext)

    assert len(result.sections) == 1

    history = result.sections[0]

    assert history.title == "History"
    assert len(history.children) == 1

    ancient_era = history.children[0]

    assert ancient_era.title == "Ancient Era"
    assert ancient_era.level == 4

def test_parse_empty_section(parser):
    wikitext = """
== History ==

== Geography ==
Geographical information.
"""

    result = parser.parse(wikitext)

    assert len(result.sections) == 2

    assert result.sections[0].title == "History"
    assert result.sections[0].text == ""

    assert result.sections[1].title == "Geography"
    assert result.sections[1].text == "Geographical information."

def test_parse_html_comments(parser):
    wikitext = """
Stormwind is a human city.
<!-- This is an internal comment. -->
"""

    result = parser.parse(wikitext)

    assert result.lead_text == "Stormwind is a human city."
    assert "internal comment" not in result.text
    assert "internal comment" not in result.lead_text

def test_parse_lists_and_tables(parser):
    wikitext = """
== Races ==

* Humans
* Dwarves
* Gnomes

{| class="wikitable"
! Race
! Capital
|-
| Human
| Stormwind
|-
| Dwarf
| Ironforge
|}
"""

    result = parser.parse(wikitext)

    assert "Humans" in result.sections[0].text
    assert "Dwarves" in result.sections[0].text
    assert "Gnomes" in result.sections[0].text
    assert "Stormwind" in result.sections[0].text
    assert "Ironforge" in result.sections[0].text

# ---------------------------------------------------------
# Internal links
# ---------------------------------------------------------


def test_extract_internal_links(parser):
    wikitext = "[[Stormwind]]"

    result = parser.parse(wikitext)

    assert len(result.internal_links) == 1
    assert result.internal_links[0] == WikiLink(
        target="Stormwind",
        text=None,
    )


def test_parse_link_with_display_text(parser):
    wikitext = "[[Stormwind Keep|The Keep]]"

    result = parser.parse(wikitext)

    assert result.internal_links[0] == WikiLink(
        target="Stormwind Keep",
        text="The Keep",
    )


def test_extract_multiple_internal_links(parser):
    wikitext = """
[[Stormwind]]
[[Ironforge]]
[[Darnassus]]
"""

    result = parser.parse(wikitext)

    targets = [
        link.target
        for link in result.internal_links
    ]

    assert targets == [
        "Stormwind",
        "Ironforge",
        "Darnassus",
    ]


def test_parse_internal_link_with_fragment(parser):
    wikitext = "[[Stormwind#History|History]]"

    result = parser.parse(wikitext)

    assert result.internal_links == (
        WikiLink(
            target="Stormwind#History",
            text="History",
        ),
    )


def test_parse_internal_link_with_namespace(parser):
    wikitext = "[[User:Example]]"

    result = parser.parse(wikitext)

    assert result.internal_links == (
        WikiLink(
            target="User:Example",
            text=None,
        ),
    )


def test_parse_interwiki_link(parser):
    wikitext = "[[Wowpedia:Stormwind]]"

    result = parser.parse(wikitext)

    assert result.internal_links == (
        WikiLink(
            target="Wowpedia:Stormwind",
            text=None,
        ),
    )


# ---------------------------------------------------------
# External links
# ---------------------------------------------------------


def test_extract_external_links(parser):
    wikitext = "[https://warcraft.wiki.gg Warcraft Wiki]"

    result = parser.parse(wikitext)

    assert len(result.external_links) == 1
    assert result.external_links[0] == ExternalLink(
        url="https://warcraft.wiki.gg",
        text="Warcraft Wiki",
    )


def test_parse_external_link_without_display_text(parser):
    wikitext = "[https://warcraft.wiki.gg]"

    result = parser.parse(wikitext)

    assert len(result.external_links) == 1
    assert result.external_links[0].url == "https://warcraft.wiki.gg"
    assert result.external_links[0].text is None


# ---------------------------------------------------------
# Categories
# ---------------------------------------------------------


def test_extract_categories(parser):
    wikitext = "[[Category:Human kingdoms]]"

    result = parser.parse(wikitext)

    assert result.categories == ("Human kingdoms",)
    assert result.internal_links == ()


def test_extract_multiple_categories(parser):
    wikitext = """
[[Category:Human kingdoms]]
[[Category:Eastern Kingdoms]]
[[Category:Alliance locations]]
"""

    result = parser.parse(wikitext)

    assert result.categories == (
        "Human kingdoms",
        "Eastern Kingdoms",
        "Alliance locations",
    )


def test_remove_duplicate_categories(parser):
    wikitext = """
[[Category:Human kingdoms]]
[[Category:Human kingdoms]]
"""

    result = parser.parse(wikitext)

    assert result.categories == ("Human kingdoms",)


def test_extract_category_with_sort_key(parser):
    wikitext = "[[Category:Human kingdoms|Stormwind]]"

    result = parser.parse(wikitext)

    assert result.categories == ("Human kingdoms",)
    assert result.internal_links == ()


# ---------------------------------------------------------
# References
# ---------------------------------------------------------


def test_parse_named_reference(parser):
    wikitext = (
        '<ref name="source">Historical record.</ref>'
    )

    result = parser.parse(wikitext)

    assert len(result.references) == 1

    reference = result.references[0]

    assert reference == WikiReference(
        name="source",
        group=None,
        content="Historical record.",
    )


def test_parse_reference_with_group(parser):
    wikitext = (
        '<ref name="source" group="note">'
        "Historical record."
        "</ref>"
    )

    result = parser.parse(wikitext)

    reference = result.references[0]

    assert reference.name == "source"
    assert reference.group == "note"
    assert reference.content == "Historical record."


def test_parse_reference_without_name(parser):
    wikitext = "<ref>Historical record.</ref>"

    result = parser.parse(wikitext)

    assert len(result.references) == 1

    reference = result.references[0]

    assert reference.name is None
    assert reference.content == "Historical record."


def test_parse_reused_reference(parser):
    wikitext = (
        '<ref name="source">Historical record.</ref>\n'
        '<ref name="source" />'
    )

    result = parser.parse(wikitext)

    assert len(result.references) == 2

    assert result.references[0] == WikiReference(
        name="source",
        group=None,
        content="Historical record.",
    )


def test_parse_self_closing_reference(parser):
    wikitext = '<ref name="source" />'

    result = parser.parse(wikitext)

    assert result.references == (
        WikiReference(
            name="source",
            group=None,
            content=None,
        ),
    )


def test_parse_reference_with_internal_link(parser):
    wikitext = (
        '<ref>See [[Stormwind]] for historical context.</ref>'
    )

    result = parser.parse(wikitext)

    assert len(result.references) == 1

    assert result.references[0].content == (
        "See Stormwind for historical context."
    )

    assert result.internal_links == (
        WikiLink(
            target="Stormwind",
            text=None,
        ),
    )


# ---------------------------------------------------------
# Templates
# ---------------------------------------------------------


def test_extract_templates(parser):
    wikitext = "{{Infobox settlement}}"

    result = parser.parse(wikitext)

    assert result.templates == (
        WikiTemplate(name="Infobox settlement"),
    )


def test_extract_multiple_templates(parser):
    wikitext = """
{{Infobox settlement}}
{{Main|Stormwind}}
{{Citation needed}}
"""

    result = parser.parse(wikitext)

    template_names = [
        template.name
        for template in result.templates
    ]

    assert template_names == [
        "Infobox settlement",
        "Main",
        "Citation needed",
    ]


def test_extract_nested_templates(parser):
    wikitext = (
        "{{Infobox settlement"
        "| image = {{File link|Stormwind.jpg}}"
        "}}"
    )

    result = parser.parse(wikitext)

    template_names = [
        template.name
        for template in result.templates
    ]

    assert template_names == [
        "Infobox settlement",
        "File link",
    ]


# ---------------------------------------------------------
# Combined document parsing
# ---------------------------------------------------------


def test_parse_complete_document(parser):
    wikitext = """
Stormwind is a human city.

== History ==
Stormwind has a long history.

=== First War ===
The city was destroyed.

[[Stormwind Keep|The Keep]]
[https://warcraft.wiki.gg Warcraft Wiki]

<ref name="source">Historical record.</ref>

{{Infobox settlement}}

[[Category:Human kingdoms]]
"""

    result = parser.parse(wikitext)

    assert isinstance(result, WikitextDocument)

    assert "Stormwind is a human city." in result.lead_text

    assert len(result.sections) == 1
    assert result.sections[0].title == "History"
    assert result.sections[0].children[0].title == "First War"

    assert any(
        link.target == "Stormwind Keep"
        for link in result.internal_links
    )

    assert any(
        link.url == "https://warcraft.wiki.gg"
        for link in result.external_links
    )

    assert "Human kingdoms" in result.categories

    assert any(
        reference.name == "source"
        for reference in result.references
    )

    assert any(
        template.name == "Infobox settlement"
        for template in result.templates
    )

def test_parse_preserves_paragraph_boundaries(parser):
    wikitext = (
        "First paragraph.\n\n"
        "Second paragraph.\n\n"
        "Third paragraph."
    )

    result = parser.parse(wikitext)

    expected = (
        "First paragraph.\n\n"
        "Second paragraph.\n\n"
        "Third paragraph."
    )

    assert result.text == expected
    assert result.lead_text == expected


def test_parse_preserves_paragraph_boundaries_inside_sections(parser):
    wikitext = (
        "== History ==\n"
        "First historical event.\n\n"
        "Second historical event."
    )

    result = parser.parse(wikitext)

    assert result.sections[0].text == (
        "First historical event.\n\n"
        "Second historical event."
    )


def test_parse_normalizes_excessive_blank_lines(parser):
    wikitext = (
        "First paragraph.\n\n\n\n"
        "Second paragraph."
    )

    result = parser.parse(wikitext)

    assert result.text == (
        "First paragraph.\n\n"
        "Second paragraph."
    )

def test_debug_wikitext_spacing():
    content = (
        "'''Theramore Isle''', also known as '''Theramore Keep''', "
        "'''Theramore City''' or simply '''Theramore''' was a "
        "[[Human]] city and port town located in a rocky island."
    )

    parser = WikitextParser()
    document = parser.parse(content)

    print("\n--- ORIGINAL ---")
    print(content)

    print("\n--- STRIP CODE ---")
    print(mwparserfromhell.parse(content).strip_code(collapse=False))

    print("\n--- PARSER OUTPUT ---")
    print(document.text)

    assert "Theramore City or simply" in document.text
    assert "located in a rocky island" in document.text


def test_parse_excludes_reference_content_from_main_text():
    content = (
        "Theramore City"
        "<ref>[[A Blaze of Glory (WC3 Orc)]]</ref>"
        " or simply Theramore."
    )

    document = WikitextParser().parse(content)

    assert document.text == "Theramore City or simply Theramore."
    assert "A Blaze of Glory" not in document.text


def test_parse_preserves_spacing_around_references():
    content = (
        "port town"
        "<ref>''[[Ultimate Visual Guide]]'', pg. 60</ref>"
        " located in a rocky island."
    )

    document = WikitextParser().parse(content)

    assert document.text == "port town located in a rocky island."
    assert "townlocated" not in document.text


def test_parse_preserves_reference_content_in_metadata():
    content = (
        "Theramore City"
        "<ref>[[A Blaze of Glory (WC3 Orc)]]</ref>"
        " or simply Theramore."
    )

    document = WikitextParser().parse(content)

    assert len(document.references) == 1
    assert document.references[0].content == "A Blaze of Glory (WC3 Orc)"
