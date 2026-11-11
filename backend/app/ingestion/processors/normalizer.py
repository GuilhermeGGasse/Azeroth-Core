
import re
import unicodedata

from dataclasses import replace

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


class Normalizer:
    """
    Normalizes parsed documents while preserving their structure.

    The normalizer is independent of persistence, embeddings, hashing,
    chunking, and external data sources.

    Normalization is idempotent:
        normalize(normalize(document)) == normalize(document)
    """

    def normalize(self, document: ParsedDocument) -> ParsedDocument:
        """
        Normalize all textual fields in a ParsedDocument.

        Structural information, URLs, metadata, and source format
        are preserved.
        """
        return replace(
            document,
            text=self._normalize_block_text(
                document.text,
                preserve_outer_indentation=True,
            ),
            lead_text=self._normalize_block_text(document.lead_text),
            sections=tuple(
                self._normalize_section(section)
                for section in document.sections
            ),
            links=tuple(
                self._normalize_link(link)
                for link in document.links
            ),
            images=tuple(
                self._normalize_image(image)
                for image in document.images
            ),
            lists=tuple(
                self._normalize_list(item)
                for item in document.lists
            ),
            tables=tuple(
                self._normalize_table(table)
                for table in document.tables
            ),
            categories=tuple(
                self._normalize_category(category)
                for category in document.categories
            ),
            references=tuple(
                self._normalize_reference(reference)
                for reference in document.references
            ),
            templates=tuple(
                self._normalize_template(template)
                for template in document.templates
            ),
        )

    # ------------------------------------------------------------------
    # Text normalization
    # ------------------------------------------------------------------

    def _prepare_text(self, text: str) -> str:
        """Apply Unicode and line-ending normalization."""
        text = unicodedata.normalize("NFC", text)
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        text = text.replace("\u00a0", " ")
        return text

    def _normalize_inline_text(self, text: str | None) -> str | None:
        """
        Normalize short textual values.

        All whitespace sequences are replaced with a single space.
        """
        if text is None:
            return None

        text = self._prepare_text(text)
        return re.sub(r"\s+", " ", text).strip()

    def _normalize_block_text(
    self,
    text: str | None,
    preserve_outer_indentation: bool = False,
) -> str | None:
        """
        Normalize multiline text while preserving paragraph structure.

        When preserve_outer_indentation is True, indentation on the
        first and last non-empty lines is preserved.

        Otherwise, leading and trailing whitespace is removed.
        """
        if text is None:
            return None

        text = self._prepare_text(text)

        lines = [
            line.rstrip()
            for line in text.split("\n")
        ]

        normalized_lines = []
        consecutive_blank_lines = 0

        for line in lines:
            if not line.strip():
                consecutive_blank_lines += 1

                if consecutive_blank_lines <= 1:
                    normalized_lines.append("")

                continue

            consecutive_blank_lines = 0
            normalized_lines.append(line)

        if preserve_outer_indentation and "\n" in text:
            while normalized_lines and not normalized_lines[0].strip():
                normalized_lines.pop(0)

            while normalized_lines and not normalized_lines[-1].strip():
                normalized_lines.pop()

            return "\n".join(normalized_lines)

        return "\n".join(normalized_lines).strip()

    # ------------------------------------------------------------------
    # Structural normalization
    # ------------------------------------------------------------------

    def _normalize_section(
        self,
        section: DocumentSection,
    ) -> DocumentSection:
        return replace(
            section,
            title=self._normalize_inline_text(section.title) or "",
            text=self._normalize_block_text(section.text) or "",
            children=tuple(
                self._normalize_section(child)
                for child in section.children
            ),
        )

    def _normalize_link(self, link: DocumentLink) -> DocumentLink:
        return replace(
            link,
            text=self._normalize_inline_text(link.text),
        )

    def _normalize_image(self, image: DocumentImage) -> DocumentImage:
        return replace(
            image,
            alt=self._normalize_inline_text(image.alt),
            title=self._normalize_inline_text(image.title),
        )

    def _normalize_list(self, document_list: DocumentList) -> DocumentList:
        return replace(
            document_list,
            items=tuple(
                self._normalize_list_item(item)
                for item in document_list.items
            ),
        )

    def _normalize_list_item(
        self,
        item: DocumentListItem,
    ) -> DocumentListItem:
        return replace(
            item,
            text=self._normalize_inline_text(item.text) or "",
            children=tuple(
                self._normalize_list(child)
                for child in item.children
            ),
        )

    def _normalize_table(self, table: DocumentTable) -> DocumentTable:
        return replace(
            table,
            rows=tuple(
                self._normalize_table_row(row)
                for row in table.rows
            ),
        )

    def _normalize_table_row(
        self,
        row: DocumentTableRow,
    ) -> DocumentTableRow:
        return replace(
            row,
            cells=tuple(
                self._normalize_table_cell(cell)
                for cell in row.cells
            ),
        )

    def _normalize_table_cell(
        self,
        cell: DocumentTableCell,
    ) -> DocumentTableCell:
        return replace(
            cell,
            text=self._normalize_inline_text(cell.text) or "",
        )

    def _normalize_category(
        self,
        category: DocumentCategory,
    ) -> DocumentCategory:
        return replace(
            category,
            name=self._normalize_inline_text(category.name) or "",
            sort_key=self._normalize_inline_text(category.sort_key),
        )

    def _normalize_reference(
        self,
        reference: DocumentReference,
    ) -> DocumentReference:
        return replace(
            reference,
            name=self._normalize_inline_text(reference.name),
            group=self._normalize_inline_text(reference.group),
            content=self._normalize_block_text(reference.content),
        )

    def _normalize_template(
        self,
        template: DocumentTemplate,
    ) -> DocumentTemplate:
        return replace(
            template,
            name=self._normalize_inline_text(template.name) or "",
        )
