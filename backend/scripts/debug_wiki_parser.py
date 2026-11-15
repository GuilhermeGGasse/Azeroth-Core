
import asyncio

import mwparserfromhell

from app.ingestion.collectors.page_collector import PageCollector
from app.ingestion.collectors.wiki_client import WikiClient
from app.ingestion.parsers.wikitext_parser import WikitextParser


def show_context(label: str, text: str, phrase: str, radius: int = 100):
    index = text.casefold().find(phrase.casefold())

    print(f"\n[{label}] {phrase}")

    if index == -1:
        print("Expressão não encontrada.")
        return

    start = max(0, index - radius)
    end = min(len(text), index + len(phrase) + radius)

    print(repr(text[start:end]))

def inspect_tag_contents(raw_content: str, phrase: str):
    code = mwparserfromhell.parse(raw_content)
    target = phrase.casefold()

    print(f"\n[STRUCTURE] {phrase}")

    found = False

    for tag in code.filter_tags(recursive=True):
        tag_name = str(tag.tag).strip().casefold()
        contents = str(tag.contents or "")

        if tag_name != "ref":
            continue

        if target not in contents.casefold():
            continue

        found = True

        print("\nFound reference:")
        print(f"Tag: {tag.tag!r}")
        print(f"Self-closing: {tag.self_closing}")
        print(f"Closing tag: {tag.closing_tag!r}")
        print(f"Content length: {len(contents)}")
        print(f"Content start: {contents[:300]!r}")
        print(f"Content end: {contents[-300:]!r}")

    if not found:
        print("Trecho não encontrado dentro das referências.")


def inspect_reference_boundaries(raw_content: str, phrase: str):
    code = mwparserfromhell.parse(raw_content)
    target = phrase.casefold()

    for tag in code.filter_tags(recursive=True):
        if str(tag.tag).strip().casefold() != "ref":
            continue

        contents = str(tag.contents or "")

        if target not in contents.casefold():
            continue

        opening = str(tag)[:300]
        closing = str(tag)[-300:]

        print("\n========== REFERENCE BOUNDARIES ==========")
        print(f"Opening: {opening!r}")
        print(f"Closing: {closing!r}")

        start = raw_content.find(opening[:30])
        print(f"Approximate position: {start}")

        if start >= 0:
            print("\nOriginal Wikitext around opening:")
            print(repr(raw_content[max(0, start - 100):start + 500]))

        return

    print("Problematic reference not found.")

def test_reference_parsing():
    samples = {
        "simple": (
            "Text before <ref>Reference</ref> text after."
        ),
        "consecutive": (
            "Text <ref>First reference</ref> "
            "middle <ref>Second reference</ref> end."
        ),
        "nested_link": (
            "Text <ref>[[Article|display text]]</ref> text after."
        ),
        "realistic": (
            "Text <ref>''[[Tides of War]]'' pg. 228 "
            "- ''My kingdom''</ref> "
            "Before its destruction, it was considered important."
        ),
    }

    print("\n========== ISOLATED REFERENCE TESTS ==========")

    for name, content in samples.items():
        code = mwparserfromhell.parse(content)

        print(f"\n[{name}]")

        for tag in code.filter_tags(recursive=True):
            if str(tag.tag).strip().casefold() == "ref":
                print(f"Reference content: {str(tag.contents)!r}")

        print(f"Extracted text: {code.strip_code(collapse=False)!r}")


def test_incremental_parsing(raw_content: str):
    print("\n========== INCREMENTAL PARSING ==========")

    positions = [1000, 1500, 1776, 2000, 3000, 5000]

    for position in positions:
        code = mwparserfromhell.parse(raw_content[:position])

        problematic_refs = []

        for tag in code.filter_tags(recursive=True):
            if str(tag.tag).strip().casefold() != "ref":
                continue

            contents = str(tag.contents or "")

            if len(contents) > 1000:
                problematic_refs.append(len(contents))

        print(
            f"Position: {position} | "
            f"Long references: {problematic_refs}"
        )
def inspect_sections(sections, phrase: str, parent_path=()):
    for section in sections:
        current_path = (*parent_path, section.title)

        if phrase.casefold() in section.text.casefold():
            print("\n[SECTION MATCH]")
            print(f"Path: {' > '.join(current_path)}")
            show_context("SECTION", section.text, phrase)

        inspect_sections(
            section.children,
            phrase,
            current_path,
        )


async def main():
    test_reference_parsing()

    async with WikiClient() as wiki_client:
        collector = PageCollector(wiki_client)

        page_response = await collector.collect_page("Theramore Isle")
        revision_id = page_response["page"]["lastrevid"]

        revision_response = await collector.collect_revision(revision_id)
        raw_content = revision_response["revision"]["content"]

    test_incremental_parsing(raw_content)

    parser = WikitextParser()
    document = parser.parse(raw_content)

    print("\n========== SECTION INSPECTION ==========")

    inspect_sections(document.sections, "center of the isle")

    phrases = [
        "Theramore City",
        "located in a rocky island",
        "center of the isle",
    ]

    print(f"\nWiki revision ID: {revision_id}")
    print(f"Raw content length: {len(raw_content)}")
    print(f"Parsed text length: {len(document.text)}")

    print("\n========== RAW WIKITEXT ==========")

    for phrase in phrases:
        show_context("RAW", raw_content, phrase)

    print("\n========== TAG INSPECTION ==========")

    for phrase in phrases:
        inspect_tag_contents(raw_content, phrase)

    print("\n========== REFERENCE BOUNDARIES ==========")

    inspect_reference_boundaries(raw_content, "center of the isle")

    print("\n========== PARSER OUTPUT ==========")

    for phrase in phrases:
        show_context("PARSER", document.text, phrase)


if __name__ == "__main__":
    asyncio.run(main())