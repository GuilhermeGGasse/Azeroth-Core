from sqlalchemy import text

from app.database.connection import SessionLocal
from app.ingestion.parsers.wikitext_parser import WikitextParser


REVISION_ID = "958a076b-6494-42c8-9e53-dc44cc798428"


def print_sections(sections, level=0):
    for section in sections:
        print(f"\n{'  ' * level}SEÇÃO: {section.title}")
        print(f"{'  ' * level}{section.text!r}")

        print_sections(section.children, level + 1)


def main():
    with SessionLocal() as db:
        result = db.execute(
            text("""
                SELECT content
                FROM source_revisions
                WHERE id = :revision_id
            """),
            {"revision_id": REVISION_ID},
        ).scalar_one_or_none()

    if result is None:
        raise RuntimeError("Revision not found.")

    document = WikitextParser().parse(result)

    print("\n========== DOCUMENT TEXT ==========")
    print(document.text[-1000:])

    print("\n========== EXTERNAL LINKS SECTION ==========")
    external_sections = [
        section
        for section in document.sections
        if section.title.casefold() == "external links"
    ]
    print_sections(external_sections)

    print("\n========== CATEGORIES ==========")
    for category in document.categories:
        print(repr(category))


if __name__ == "__main__":
    main()