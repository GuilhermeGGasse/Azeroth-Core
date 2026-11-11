
from dataclasses import FrozenInstanceError

import pytest

from app.ingestion.parsers.document_models import (
    ParsedDocument,
    DocumentSection,
    DocumentLink,
    DocumentImage,
    DocumentList,
    DocumentListItem,
    DocumentTable,
    DocumentTableRow,
    DocumentTableCell,
    DocumentCategory,
    DocumentReference,
    DocumentTemplate,
)
from app.ingestion.processors.normalizer import Normalizer


def make_document(**kwargs) -> ParsedDocument:
    kwargs.setdefault("text", "")
    kwargs.setdefault("source_format", "wikitext")
    return ParsedDocument(**kwargs)


@pytest.fixture
def normalizer():
    return Normalizer()


class TestTextNormalization:

    def test_normalize_unicode_and_line_endings(self, normalizer):
        document = make_document(
            text="Cafe\u0301\r\nSecond line\rThird line"
        )

        result = normalizer.normalize(document)

        assert result.text == "Café\nSecond line\nThird line"

    def test_normalize_non_breaking_spaces(self, normalizer):
        document = make_document(
            text="First\u00a0Second"
        )

        result = normalizer.normalize(document)

        assert result.text == "First Second"

    def test_normalize_inline_whitespace(self, normalizer):
        document = make_document(
            links=(
                DocumentLink(
                    target="Article",
                    text="  Article\t  with\n   extra spaces  ",
                ),
            )
        )

        result = normalizer.normalize(document)

        assert result.links[0].text == "Article with extra spaces"

    def test_normalize_block_text_preserves_indentation(self, normalizer):
        document = make_document(
            text="  First line\n    Indented line\n\n\nSecond paragraph  "
        )

        result = normalizer.normalize(document)

        assert result.text == (
            "  First line\n"
            "    Indented line\n\n"
            "Second paragraph"
        )

    def test_normalize_removes_excessive_blank_lines(self, normalizer):
        document = make_document(
            text="First paragraph\n\n\n\nSecond paragraph"
        )

        result = normalizer.normalize(document)

        assert result.text == "First paragraph\n\nSecond paragraph"

    def test_normalize_none_values(self, normalizer):
        document = make_document(
            text="Document",
            lead_text=None,
            references=(
                DocumentReference(
                    name=None,
                    group=None,
                    content=None,
                ),
            ),
        )

        result = normalizer.normalize(document)

        assert result.lead_text is None
        assert result.references[0].name is None
        assert result.references[0].group is None
        assert result.references[0].content is None


class TestStructuralNormalization:

    def test_normalize_sections_recursively(self, normalizer):
        document = make_document(
            text="Document",
            sections=(
                DocumentSection(
                    title="  Main   Section ",
                    level=1,
                    text="  Main   content  ",
                    children=(
                        DocumentSection(
                            title="  Subsection   ",
                            level=2,
                            text=" Subsection\r\n content ",
                        ),
                    ),
                ),
            ),
        )

        result = normalizer.normalize(document)

        section = result.sections[0]

        assert section.title == "Main Section"
        assert section.text == "Main   content"
        assert section.level == 1

        child = section.children[0]

        assert child.title == "Subsection"
        assert child.text == "Subsection\n content"
        assert child.level == 2

    def test_normalize_links_preserves_targets(self, normalizer):
        document = make_document(
            links=(
                DocumentLink(
                    target="  Warcraft_Wiki/Article ",
                    text="  Warcraft   Article ",
                    link_type="internal",
                ),
                DocumentLink(
                    target="https://example.com/path",
                    text=" External   Link ",
                    link_type="external",
                ),
            )
        )

        result = normalizer.normalize(document)

        assert result.links[0].target == "  Warcraft_Wiki/Article "
        assert result.links[0].text == "Warcraft Article"

        assert result.links[1].target == "https://example.com/path"
        assert result.links[1].text == "External Link"

    def test_normalize_images_preserves_sources(self, normalizer):
        document = make_document(
            images=(
                DocumentImage(
                    src="https://example.com/image.png",
                    alt="  Warcraft   Image ",
                    title="  Image   Title ",
                ),
            )
        )

        result = normalizer.normalize(document)

        image = result.images[0]

        assert image.src == "https://example.com/image.png"
        assert image.alt == "Warcraft Image"
        assert image.title == "Image Title"

    def test_normalize_nested_lists(self, normalizer):
        document = make_document(
            lists=(
                DocumentList(
                    ordered=False,
                    items=(
                        DocumentListItem(
                            text="  First   item ",
                            children=(
                                DocumentList(
                                    ordered=True,
                                    items=(
                                        DocumentListItem(
                                            text="  Nested   item ",
                                        ),
                                    ),
                                ),
                            ),
                        ),
                    ),
                ),
            )
        )

        result = normalizer.normalize(document)

        root_list = result.lists[0]
        root_item = root_list.items[0]
        nested_list = root_item.children[0]

        assert root_list.ordered is False
        assert root_item.text == "First item"
        assert nested_list.ordered is True
        assert nested_list.items[0].text == "Nested item"

    def test_normalize_tables(self, normalizer):
        document = make_document(
            tables=(
                DocumentTable(
                    rows=(
                        DocumentTableRow(
                            cells=(
                                DocumentTableCell(
                                    text="  Character   ",
                                    is_header=True,
                                ),
                                DocumentTableCell(
                                    text="  Arthas   Menethil ",
                                ),
                            ),
                        ),
                    ),
                ),
            )
        )

        result = normalizer.normalize(document)

        row = result.tables[0].rows[0]

        assert row.cells[0].text == "Character"
        assert row.cells[0].is_header is True
        assert row.cells[1].text == "Arthas Menethil"

    def test_normalize_categories(self, normalizer):
        document = make_document(
            categories=(
                DocumentCategory(
                    name="  Characters   of   Warcraft ",
                    sort_key="  Arthas   Menethil ",
                ),
            )
        )

        result = normalizer.normalize(document)

        category = result.categories[0]

        assert category.name == "Characters of Warcraft"
        assert category.sort_key == "Arthas Menethil"

    def test_normalize_references(self, normalizer):
        document = make_document(
            references=(
                DocumentReference(
                    name="  Reference   Name ",
                    group="  note   ",
                    content="  First line  \n\n\nSecond line  ",
                ),
            )
        )

        result = normalizer.normalize(document)

        reference = result.references[0]

        assert reference.name == "Reference Name"
        assert reference.group == "note"
        assert reference.content == "First line\n\nSecond line"

    def test_normalize_templates(self, normalizer):
        document = make_document(
            templates=(
                DocumentTemplate(
                    name="  Infobox   Character ",
                ),
            )
        )

        result = normalizer.normalize(document)

        assert result.templates[0].name == "Infobox Character"


class TestDocumentIntegrity:

    def test_preserves_metadata_and_source_format(self, normalizer):
        metadata = {
            "content_model": "wikitext",
            "content_format": "text/x-wiki",
            "revision_id": 12345,
        }

        document = make_document(
            text="  Document  ",
            source_format="wikitext",
            metadata=metadata,
        )

        result = normalizer.normalize(document)

        assert result.source_format == "wikitext"
        assert result.metadata == metadata
        assert result.metadata is metadata

    def test_does_not_modify_original_document(self, normalizer):
        document = make_document(
            text="  Original   content  ",
            sections=(
                DocumentSection(
                    title="  Original   title ",
                    level=1,
                    text="  Original   section ",
                ),
            ),
        )

        result = normalizer.normalize(document)

        assert document.text == "  Original   content  "
        assert document.sections[0].title == "  Original   title "
        assert document.sections[0].text == "  Original   section "

        assert result.text == "Original   content"
        assert result.sections[0].title == "Original title"

        assert result is not document

    def test_normalization_is_idempotent(self, normalizer):
        document = make_document(
            text="  First   paragraph  \r\n\n\nSecond paragraph ",
            lead_text="  Lead   text ",
            source_format="wikitext",
            sections=(
                DocumentSection(
                    title="  Main   Section ",
                    level=1,
                    text="  Section   content ",
                    children=(
                        DocumentSection(
                            title="  Child   Section ",
                            level=2,
                            text=" Child   content ",
                        ),
                    ),
                ),
            ),
            links=(
                DocumentLink(
                    target="Article",
                    text="  Article   title ",
                ),
            ),
            metadata={"revision_id": 123},
        )

        first_result = normalizer.normalize(document)
        second_result = normalizer.normalize(first_result)

        assert second_result == first_result

    def test_preserves_structural_attributes(self, normalizer):
        document = make_document(
            sections=(
                DocumentSection(
                    title="Section",
                    level=3,
                    text="Content",
                ),
            ),
            tables=(
                DocumentTable(
                    rows=(
                        DocumentTableRow(
                            cells=(
                                DocumentTableCell(
                                    text="Header",
                                    is_header=True,
                                    colspan=2,
                                    rowspan=3,
                                ),
                            ),
                        ),
                    ),
                ),
            ),
        )

        result = normalizer.normalize(document)

        assert result.sections[0].level == 3

        cell = result.tables[0].rows[0].cells[0]

        assert cell.is_header is True
        assert cell.colspan == 2
        assert cell.rowspan == 3