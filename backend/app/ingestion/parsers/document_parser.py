from urllib.parse import urlsplit

from app.ingestion.parsers.document_models import (
    DocumentCategory,
    DocumentImage,
    DocumentLink,
    DocumentLinkType,
    DocumentList,
    DocumentListItem,
    DocumentReference,
    DocumentSection,
    DocumentTable,
    DocumentTableCell,
    DocumentTableRow,
    DocumentTemplate,
    ParsedDocument,
)
from app.ingestion.parsers.html_parser import (
    HtmlDocument,
    HtmlParser,
)
from app.ingestion.parsers.wikitext_parser import (
    WikitextDocument,
    WikitextParser,
)


class DocumentParser:
    """Integrates specialized parsers into a unified document model."""

    WIKITEXT_FORMATS = {"wikitext", "text/x-wiki"}
    HTML_FORMATS = {"html", "text/html"}

    def __init__(
        self,
        wikitext_parser: WikitextParser | None = None,
        html_parser: HtmlParser | None = None,
        internal_domains: set[str] | None = None,
    ) -> None:
        self.wikitext_parser = wikitext_parser or WikitextParser()
        self.html_parser = html_parser or HtmlParser()
        self.internal_domains = {
            domain.strip().lower()
            for domain in (internal_domains or set())
            if domain.strip()
        }

    def parse(
        self,
        content: str,
        content_model: str | None = None,
        content_format: str | None = None,
    ) -> ParsedDocument:
        """
        Parse content using the appropriate specialized parser.

        Format selection uses MediaWiki content_model and content_format.
        At least one recognized format identifier is required.
        """
        if not isinstance(content, str):
            raise TypeError("Document content must be a string.")

        source_format = self._resolve_format(
            content_model=content_model,
            content_format=content_format,
        )

        if source_format == "wikitext":
            document = self.wikitext_parser.parse(content)
            return self._convert_wikitext(document, content_model, content_format)

        document = self.html_parser.parse(content)
        return self._convert_html(document, content_model, content_format)

    def _resolve_format(
        self,
        content_model: str | None,
        content_format: str | None,
    ) -> str:
        """Resolve and validate the source document format."""
        hints = []

        if content_model:
            hints.append(content_model.strip().lower())

        if content_format:
            hints.append(content_format.strip().lower())

        recognized = set()

        for hint in hints:
            if hint in self.WIKITEXT_FORMATS:
                recognized.add("wikitext")
            elif hint in self.HTML_FORMATS:
                recognized.add("html")

        if len(recognized) > 1:
            raise ValueError(
                "Conflicting document format metadata: "
                f"content_model={content_model!r}, "
                f"content_format={content_format!r}."
            )

        if not recognized:
            raise ValueError(
                "Unsupported or missing document format. "
                f"Received content_model={content_model!r}, "
                f"content_format={content_format!r}."
            )

        return recognized.pop()

    def _convert_wikitext(
        self,
        document: WikitextDocument,
        content_model: str | None,
        content_format: str | None,
    ) -> ParsedDocument:
        """Convert a WikitextDocument into the unified representation."""
        links = tuple(
            DocumentLink(
                target=link.target,
                text=link.text,
                link_type="internal",
            )
            for link in document.internal_links
        )

        external_links = tuple(
            DocumentLink(
                target=link.url,
                text=link.text,
                link_type="external",
            )
            for link in document.external_links
        )

        return ParsedDocument(
            text=document.text,
            source_format="wikitext",
            lead_text=document.lead_text,
            sections=tuple(
                self._convert_section(section)
                for section in document.sections
            ),
            links=links + external_links,
            categories=tuple(
                DocumentCategory(name=category)
                for category in document.categories
            ),
            references=tuple(
                DocumentReference(
                    name=reference.name,
                    group=reference.group,
                    content=reference.content,
                )
                for reference in document.references
            ),
            templates=tuple(
                DocumentTemplate(name=template.name)
                for template in document.templates
            ),
            metadata=self._build_metadata(
                content_model,
                content_format,
            ),
        )

    def _convert_html(
        self,
        document: HtmlDocument,
        content_model: str | None,
        content_format: str | None,
    ) -> ParsedDocument:
        """Convert an HtmlDocument into the unified representation."""
        return ParsedDocument(
            text=document.text,
            source_format="html",
            lead_text=document.lead_text or None,
            sections=tuple(
                self._convert_section(section)
                for section in document.sections
            ),
            links=tuple(
                DocumentLink(
                    target=link.url,
                    text=link.text,
                    link_type=self._classify_html_link(link.url),
                )
                for link in document.links
            ),
            images=tuple(
                DocumentImage(
                    src=image.src,
                    alt=image.alt,
                    title=image.title,
                )
                for image in document.images
            ),
            lists=tuple(
                self._convert_list(item)
                for item in document.lists
            ),
            tables=tuple(
                self._convert_table(table)
                for table in document.tables
            ),
            metadata=self._build_metadata(
                content_model,
                content_format,
            ),
        )

    def _convert_section(self, section) -> DocumentSection:
        """Convert a parser-specific section recursively."""
        return DocumentSection(
            title=section.title,
            level=section.level,
            text=section.text,
            children=tuple(
                self._convert_section(child)
                for child in section.children
            ),
        )

    def _convert_list(self, html_list) -> DocumentList:
        """Convert a list and its nested items recursively."""
        return DocumentList(
            ordered=html_list.ordered,
            items=tuple(
                DocumentListItem(
                    text=item.text,
                    children=tuple(
                        self._convert_list(child)
                        for child in item.children
                    ),
                )
                for item in html_list.items
            ),
        )

    def _convert_table(self, html_table) -> DocumentTable:
        """Convert a table while preserving its row and cell structure."""
        return DocumentTable(
            rows=tuple(
                DocumentTableRow(
                    cells=tuple(
                        DocumentTableCell(
                            text=cell.text,
                            is_header=cell.is_header,
                            colspan=cell.colspan,
                            rowspan=cell.rowspan,
                        )
                        for cell in row.cells
                    )
                )
                for row in html_table.rows
            )
        )

    def _classify_html_link(self, url: str) -> DocumentLinkType:
        """Classify relative and same-domain links as internal, others as external."""
        parsed = urlsplit(url)

        if not parsed.scheme and not parsed.netloc:
            return "internal"

        if parsed.hostname and parsed.hostname.lower() in self.internal_domains:
            return "internal"

        return "external"

    def _build_metadata(
        self,
        content_model: str | None,
        content_format: str | None,
    ) -> dict[str, object]:
        """Preserve the original format metadata."""
        return {
            "content_model": content_model,
            "content_format": content_format,
        }