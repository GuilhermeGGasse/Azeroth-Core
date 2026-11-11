
import hashlib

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
from app.ingestion.processors.hasher import Hasher


def make_document(**kwargs) -> ParsedDocument:
    kwargs.setdefault("text", "")
    kwargs.setdefault("source_format", "wikitext")
    return ParsedDocument(**kwargs)


@pytest.fixture
def hasher():
    return Hasher()


class TestTextHashing:

    def test_hash_text_matches_sha256(self, hasher):
        text = "Warcraft Lore"

        result = hasher.hash_text(text)

        expected = hashlib.sha256(
            text.encode("utf-8")
        ).hexdigest()

        assert result == expected

    def test_hash_text_has_64_hexadecimal_characters(self, hasher):
        result = hasher.hash_text("Warcraft")

        assert len(result) == 64
        assert all(
            character in "0123456789abcdef"
            for character in result
        )

    def test_same_text_produces_same_hash(self, hasher):
        first_hash = hasher.hash_text("Arthas Menethil")
        second_hash = hasher.hash_text("Arthas Menethil")

        assert first_hash == second_hash

    def test_different_text_produces_different_hash(self, hasher):
        first_hash = hasher.hash_text("Arthas")
        second_hash = hasher.hash_text("Jaina")

        assert first_hash != second_hash

    def test_hash_text_is_sensitive_to_whitespace(self, hasher):
        first_hash = hasher.hash_text("Arthas Menethil")
        second_hash = hasher.hash_text("Arthas  Menethil")

        assert first_hash != second_hash

    def test_hash_text_is_sensitive_to_case(self, hasher):
        first_hash = hasher.hash_text("Warcraft")
        second_hash = hasher.hash_text("warcraft")

        assert first_hash != second_hash

    def test_hash_text_supports_unicode(self, hasher):
        text = "Café — Warcraft"

        result = hasher.hash_text(text)

        expected = hashlib.sha256(
            text.encode("utf-8")
        ).hexdigest()

        assert result == expected

    def test_hash_text_accepts_empty_string(self, hasher):
        result = hasher.hash_text("")

        expected = hashlib.sha256(b"").hexdigest()

        assert result == expected

    @pytest.mark.parametrize(
        "invalid_value",
        [None, 123, 12.5, True, [], {}],
    )
    def test_hash_text_rejects_non_string_values(
        self,
        hasher,
        invalid_value,
    ):
        with pytest.raises(TypeError, match="text must be a string"):
            hasher.hash_text(invalid_value)


class TestChunkHashing:

    def test_hash_chunk_matches_sha256(self, hasher):
        content = "The Lich King"

        result = hasher.hash_chunk(content)

        expected = hashlib.sha256(
            content.encode("utf-8")
        ).hexdigest()

        assert result == expected

    def test_identical_chunks_produce_same_hash(self, hasher):
        first_hash = hasher.hash_chunk("Arthas became the Lich King.")
        second_hash = hasher.hash_chunk("Arthas became the Lich King.")

        assert first_hash == second_hash

    def test_different_chunks_produce_different_hashes(self, hasher):
        first_hash = hasher.hash_chunk("Arthas")
        second_hash = hasher.hash_chunk("Ner'zhul")

        assert first_hash != second_hash

    def test_chunk_hash_is_independent_of_position(self, hasher):
        first_content = "Arthas became the Lich King."
        second_content = "Arthas became the Lich King."

        first_hash = hasher.hash_chunk(first_content)
        second_hash = hasher.hash_chunk(second_content)

        assert first_hash == second_hash

    @pytest.mark.parametrize(
        "invalid_value",
        [None, 123, 12.5, True, [], {}],
    )
    def test_hash_chunk_rejects_non_string_values(
        self,
        hasher,
        invalid_value,
    ):
        with pytest.raises(TypeError, match="text must be a string"):
            hasher.hash_chunk(invalid_value)


class TestDocumentHashing:

    def test_hash_document_is_deterministic(self, hasher):
        document = make_document(
            text="Warcraft lore",
            lead_text="Introduction",
            sections=(
                DocumentSection(
                    title="History",
                    level=1,
                    text="Historical content",
                ),
            ),
        )

        first_hash = hasher.hash_document(document)
        second_hash = hasher.hash_document(document)

        assert first_hash == second_hash

    def test_hash_document_has_64_hexadecimal_characters(self, hasher):
        document = make_document(text="Warcraft")

        result = hasher.hash_document(document)

        assert len(result) == 64
        assert all(
            character in "0123456789abcdef"
            for character in result
        )

    def test_identical_documents_produce_same_hash(self, hasher):
        first_document = make_document(
            text="Warcraft lore",
            sections=(
                DocumentSection(
                    title="History",
                    level=1,
                    text="Historical content",
                ),
            ),
        )

        second_document = make_document(
            text="Warcraft lore",
            sections=(
                DocumentSection(
                    title="History",
                    level=1,
                    text="Historical content",
                ),
            ),
        )

        assert (
            hasher.hash_document(first_document)
            == hasher.hash_document(second_document)
        )

    def test_document_hash_changes_when_text_changes(self, hasher):
        first_document = make_document(text="Original content")
        second_document = make_document(text="Modified content")

        assert (
            hasher.hash_document(first_document)
            != hasher.hash_document(second_document)
        )

    def test_document_hash_changes_when_structure_changes(self, hasher):
        first_document = make_document(
            text="Warcraft lore",
            sections=(
                DocumentSection(
                    title="History",
                    level=1,
                    text="Historical content",
                ),
            ),
        )

        second_document = make_document(
            text="Warcraft lore",
            sections=(
                DocumentSection(
                    title="History",
                    level=2,
                    text="Historical content",
                ),
            ),
        )

        assert (
            hasher.hash_document(first_document)
            != hasher.hash_document(second_document)
        )

    def test_document_hash_changes_when_section_order_changes(self, hasher):
        first_document = make_document(
            sections=(
                DocumentSection("History", 1, "History content"),
                DocumentSection("Characters", 1, "Character content"),
            ),
        )

        second_document = make_document(
            sections=(
                DocumentSection("Characters", 1, "Character content"),
                DocumentSection("History", 1, "History content"),
            ),
        )

        assert (
            hasher.hash_document(first_document)
            != hasher.hash_document(second_document)
        )

    def test_document_hash_ignores_metadata(self, hasher):
        first_document = make_document(
            text="Warcraft lore",
            metadata={"revision_id": 100, "collected_at": "2026-01-01"},
        )

        second_document = make_document(
            text="Warcraft lore",
            metadata={"revision_id": 200, "collected_at": "2026-02-01"},
        )

        assert (
            hasher.hash_document(first_document)
            == hasher.hash_document(second_document)
        )

    def test_document_hash_preserves_source_format(self, hasher):
        wikitext_document = make_document(
            text="Warcraft lore",
            source_format="wikitext",
        )

        html_document = make_document(
            text="Warcraft lore",
            source_format="html",
        )

        assert (
            hasher.hash_document(wikitext_document)
            != hasher.hash_document(html_document)
        )

    def test_document_hash_includes_structural_elements(self, hasher):
        document = make_document(
            text="Warcraft lore",
            sections=(
                DocumentSection("History", 1, "History"),
            ),
            links=(
                DocumentLink("Arthas", "The Lich King"),
            ),
            images=(
                DocumentImage(
                    src="https://example.com/arthas.png",
                    alt="Arthas",
                ),
            ),
            lists=(
                DocumentList(
                    ordered=False,
                    items=(
                        DocumentListItem("First item"),
                    ),
                ),
            ),
            tables=(
                DocumentTable(
                    rows=(
                        DocumentTableRow(
                            cells=(
                                DocumentTableCell(
                                    "Character",
                                    is_header=True,
                                ),
                            ),
                        ),
                    ),
                ),
            ),
            categories=(
                DocumentCategory("Characters"),
            ),
            references=(
                DocumentReference(
                    name="Reference",
                    content="Reference content",
                ),
            ),
            templates=(
                DocumentTemplate("Infobox Character"),
            ),
        )

        result = hasher.hash_document(document)

        assert len(result) == 64

    @pytest.mark.parametrize(
        "invalid_value",
        [None, "Warcraft", 123, {}, []],
    )
    def test_hash_document_rejects_invalid_types(
        self,
        hasher,
        invalid_value,
    ):
        with pytest.raises(
            TypeError,
            match="document must be an instance of ParsedDocument",
        ):
            hasher.hash_document(invalid_value)

    def test_hash_document_does_not_modify_original(self, hasher):
        metadata = {"revision_id": 123}

        document = make_document(
            text="Warcraft lore",
            metadata=metadata,
            sections=(
                DocumentSection(
                    title="History",
                    level=1,
                    text="Historical content",
                ),
            ),
        )

        original_text = document.text
        original_sections = document.sections
        original_metadata = document.metadata

        hasher.hash_document(document)

        assert document.text == original_text
        assert document.sections == original_sections
        assert document.metadata is original_metadata
        assert document.metadata == metadata
