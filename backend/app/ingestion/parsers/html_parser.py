from dataclasses import dataclass
from urllib.parse import urlsplit

from bs4 import BeautifulSoup, Comment, NavigableString, Tag


@dataclass(frozen=True)
class HtmlLink:
    """Represents a hyperlink extracted from an HTML document."""

    url: str
    text: str | None = None


@dataclass(frozen=True)
class HtmlImage:
    """Represents an image extracted from an HTML document."""

    src: str
    alt: str | None = None
    title: str | None = None


@dataclass(frozen=True)
class HtmlListItem:
    """Represents an individual item in an HTML list."""

    text: str
    children: tuple["HtmlList", ...] = ()


@dataclass(frozen=True)
class HtmlList:
    """Represents an ordered or unordered HTML list."""

    ordered: bool
    items: tuple[HtmlListItem, ...]


@dataclass(frozen=True)
class HtmlTableCell:
    """Represents a cell in an HTML table."""

    text: str
    is_header: bool = False
    colspan: int = 1
    rowspan: int = 1


@dataclass(frozen=True)
class HtmlTableRow:
    """Represents a row in an HTML table."""

    cells: tuple[HtmlTableCell, ...]


@dataclass(frozen=True)
class HtmlTable:
    """Represents an HTML table and its rows."""

    rows: tuple[HtmlTableRow, ...]


@dataclass(frozen=True)
class HtmlSection:
    """Represents a document section and its nested subsections."""

    title: str
    level: int
    text: str
    children: tuple["HtmlSection", ...] = ()


@dataclass(frozen=True)
class HtmlDocument:
    """Represents the structured content extracted from an HTML document."""

    text: str
    lead_text: str
    sections: tuple[HtmlSection, ...]
    links: tuple[HtmlLink, ...]
    images: tuple[HtmlImage, ...]
    lists: tuple[HtmlList, ...]
    tables: tuple[HtmlTable, ...]


@dataclass
class _HtmlSectionBuilder:
    """Mutable internal representation used to build section hierarchy."""

    title: str
    level: int
    text_parts: list[str]
    children: list["_HtmlSectionBuilder"]


class HtmlParser:
    """Parses HTML content into a structured document representation."""

    IGNORED_TAGS = {
        "script",
        "style",
        "noscript",
        "nav",
        "form",
        "button",
        "svg",
        "template",
        "iframe",
        "object",
        "embed",
        "applet",
        "meta",
        "link",
    }

    DANGEROUS_SCHEMES = {
        "javascript",
        "vbscript",
        "data",
        "file",
        "about",
    }

    BLOCK_TEXT_TAGS = {
        "address",
        "article",
        "blockquote",
        "dd",
        "div",
        "dl",
        "dt",
        "fieldset",
        "figcaption",
        "figure",
        "footer",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "header",
        "hr",
        "li",
        "main",
        "ol",
        "p",
        "pre",
        "section",
        "table",
        "tbody",
        "td",
        "tfoot",
        "th",
        "thead",
        "tr",
        "ul",
    }

    HEADING_TAGS = ("h1", "h2", "h3", "h4", "h5", "h6")

    SECTION_CONTENT_TAGS = (
        "p",
        "blockquote",
        "pre",
        "li",
        "td",
        "th",
        "dt",
        "dd",
        "div",
    )

    SECTION_BLOCK_TAGS = (
        "p",
        "blockquote",
        "pre",
        "li",
        "td",
        "th",
        "dt",
        "dd",
        "div",
        "h1",
        "h2",
        "h3",
        "h4",
        "h5",
        "h6",
        "ul",
        "ol",
        "table",
    )

    def parse(self, content: str) -> HtmlDocument:
        """
        Parse HTML content and return a structured document.
        """
        if not isinstance(content, str):
            raise TypeError("HTML content must be a string.")

        soup = BeautifulSoup(content, "html.parser")
        self._remove_ignored_elements(soup)

        lead_text, sections = self._extract_lead_and_sections(soup)

        return HtmlDocument(
            text=self._extract_text(soup),
            lead_text=lead_text,
            sections=sections,
            links=self._extract_links(soup),
            images=self._extract_images(soup),
            lists=self._extract_lists(soup),
            tables=self._extract_tables(soup),
        )

    def _remove_ignored_elements(self, soup: BeautifulSoup) -> None:
        """Remove elements that do not contribute to document content."""
        for tag in soup.find_all(self.IGNORED_TAGS):
            tag.decompose()

    def _is_safe_url(self, url: str) -> bool:
        """Validate that the URL does not use dangerous schemes."""
        cleaned = "".join(url.split())
        if not cleaned:
            return False

        try:
            parsed = urlsplit(cleaned)
        except ValueError:
            return False

        if parsed.scheme and parsed.scheme.lower() in self.DANGEROUS_SCHEMES:
            return False

        return True

    # ------------------------------------------------------------------
    # Text extraction
    # ------------------------------------------------------------------

    def _extract_text(self, soup: BeautifulSoup) -> str:
        """Extract text while preserving HTML block boundaries."""
        parts: list[str] = []
        self._append_node_text(soup, parts)

        return self._normalize_block_text("".join(parts))

    def _append_node_text(self, node, parts: list[str]) -> None:
        """Recursively extract text and preserve block boundaries."""
        if isinstance(node, Comment):
            return

        if isinstance(node, NavigableString):
            parts.append(str(node))
            return

        if not isinstance(node, Tag):
            return

        if node.name == "br":
            parts.append("\n")
            return

        is_block = node.name in self.BLOCK_TEXT_TAGS

        if is_block:
            parts.append("\n\n")

        for child in node.children:
            self._append_node_text(child, parts)

        if is_block:
            parts.append("\n\n")

    def _normalize_block_text(self, text: str) -> str:
        """Normalize whitespace while preserving paragraph boundaries."""
        lines = [
            " ".join(line.split())
            for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        ]

        normalized: list[str] = []

        for line in lines:
            if line:
                normalized.append(line)
            elif normalized and normalized[-1] != "":
                normalized.append("")

        return "\n".join(normalized).strip()

    def _normalize_text(self, text: str) -> str:
        """Normalize inline whitespace."""
        return " ".join(text.split())

    # ------------------------------------------------------------------
    # Section & Lead extraction
    # ------------------------------------------------------------------

    def _extract_lead_and_sections(
        self,
        soup: BeautifulSoup,
    ) -> tuple[str, tuple[HtmlSection, ...]]:
        """Extract introductory text before the first heading and document sections."""
        lead_parts: list[str] = []
        root_sections: list[_HtmlSectionBuilder] = []
        stack: list[_HtmlSectionBuilder] = []
        current_section: _HtmlSectionBuilder | None = None

        elements = soup.find_all(
            list(self.HEADING_TAGS) + list(self.SECTION_CONTENT_TAGS)
        )

        for element in elements:
            if element.name in self.HEADING_TAGS:
                level = int(element.name[1])
                title = self._normalize_text(
                    element.get_text(separator="", strip=False)
                )

                # Ignore empty headings without interrupting the current section.
                if not title:
                    continue

                builder = _HtmlSectionBuilder(
                    title=title,
                    level=level,
                    text_parts=[],
                    children=[],
                )

                while stack and stack[-1].level >= level:
                    stack.pop()

                if stack:
                    stack[-1].children.append(builder)
                else:
                    root_sections.append(builder)

                stack.append(builder)
                current_section = builder
                continue

            if self._is_redundant_section_container(element):
                continue

            if self._is_nested_section_block(element):
                continue

            if element.name == "li":
                text = self._extract_list_item_text(element)
            elif element.name == "pre":
                text = element.get_text(separator="", strip=False).strip("\r\n")
            else:
                text = self._normalize_text(
                    element.get_text(separator="", strip=False)
                )

            if text:
                if current_section is None:
                    lead_parts.append(text)
                else:
                    current_section.text_parts.append(text)

        lead_text = "\n\n".join(lead_parts)
        sections = tuple(
            self._build_section(section)
            for section in root_sections
        )

        return lead_text, sections

    def _is_redundant_section_container(self, element: Tag) -> bool:
        """Skip div wrappers whose content is represented by child blocks."""
        if element.name != "div":
            return False

        return element.find(list(self.SECTION_BLOCK_TAGS)) is not None

    def _is_nested_section_block(self, element: Tag) -> bool:
        """Avoid counting text twice when a block is inside another block."""
        parent = element.parent

        while isinstance(parent, Tag):
            if parent.name in {
                "li",
                "td",
                "th",
                "blockquote",
                "pre",
                "dt",
                "dd",
                "p",
            }:
                if element.name == "li" and parent.name == "li":
                    parent = parent.parent
                    continue

                return True

            parent = parent.parent

        return False

    def _build_section(
        self,
        builder: _HtmlSectionBuilder,
    ) -> HtmlSection:
        """Convert a mutable section builder into an immutable section."""
        return HtmlSection(
            title=builder.title,
            level=builder.level,
            text="\n\n".join(builder.text_parts),
            children=tuple(
                self._build_section(child)
                for child in builder.children
            ),
        )

    # ------------------------------------------------------------------
    # Link extraction
    # ------------------------------------------------------------------

    def _extract_links(
        self,
        soup: BeautifulSoup,
    ) -> tuple[HtmlLink, ...]:
        """Extract safe hyperlinks from the HTML document."""
        links: list[HtmlLink] = []

        for tag in soup.find_all("a", href=True):
            url = tag.get("href")

            if not isinstance(url, str):
                continue

            cleaned_url = url.strip()
            if not cleaned_url or not self._is_safe_url(cleaned_url):
                continue

            text = self._normalize_text(
                tag.get_text(separator=" ", strip=True)
            )

            links.append(
                HtmlLink(
                    url=cleaned_url,
                    text=text or None,
                )
            )

        return tuple(links)

    # ------------------------------------------------------------------
    # Image extraction
    # ------------------------------------------------------------------

    def _extract_images(
        self,
        soup: BeautifulSoup,
    ) -> tuple[HtmlImage, ...]:
        """Extract safe image information from the HTML document."""
        images: list[HtmlImage] = []

        for tag in soup.find_all("img", src=True):
            src = tag.get("src")

            if not isinstance(src, str):
                continue

            cleaned_src = src.strip()
            if not cleaned_src or not self._is_safe_url(cleaned_src):
                continue

            alt = tag.get("alt")
            title = tag.get("title")

            images.append(
                HtmlImage(
                    src=cleaned_src,
                    alt=(
                        alt.strip()
                        if isinstance(alt, str) and alt.strip()
                        else None
                    ),
                    title=(
                        title.strip()
                        if isinstance(title, str) and title.strip()
                        else None
                    ),
                )
            )

        return tuple(images)

    # ------------------------------------------------------------------
    # List extraction
    # ------------------------------------------------------------------

    def _extract_lists(
        self,
        soup: BeautifulSoup,
    ) -> tuple[HtmlList, ...]:
        """Extract top-level lists from the HTML document."""
        lists: list[HtmlList] = []

        for tag in soup.find_all(["ul", "ol"]):
            if tag.find_parent(["ul", "ol"]) is not None:
                continue

            lists.append(self._build_list(tag))

        return tuple(lists)

    def _build_list(self, tag: Tag) -> HtmlList:
        """Build a list and recursively extract its nested lists."""
        items: list[HtmlListItem] = []

        for li in tag.find_all("li", recursive=False):
            text = self._extract_list_item_text(li)

            nested_lists = tuple(
                self._build_list(nested)
                for nested in li.find_all(["ul", "ol"])
                if nested.find_parent("li") is li
            )

            items.append(
                HtmlListItem(
                    text=text,
                    children=nested_lists,
                )
            )

        return HtmlList(
            ordered=tag.name == "ol",
            items=tuple(items),
        )

    def _extract_list_item_text(self, li: Tag) -> str:
        """Extract list item text without including nested list content."""
        parts: list[str] = []

        for descendant in li.descendants:
            if not isinstance(descendant, NavigableString):
                continue

            if isinstance(descendant, Comment):
                continue

            parent = descendant.parent
            inside_nested_list = False

            while parent is not None and parent is not li:
                if parent.name in {"ul", "ol"}:
                    inside_nested_list = True
                    break

                parent = parent.parent

            if not inside_nested_list:
                parts.append(str(descendant))

        return self._normalize_text(" ".join(parts))

    # ------------------------------------------------------------------
    # Table extraction
    # ------------------------------------------------------------------

    def _extract_tables(
        self,
        soup: BeautifulSoup,
    ) -> tuple[HtmlTable, ...]:
        """Extract independent tables from the HTML document."""
        tables: list[HtmlTable] = []

        for tag in soup.find_all("table"):
            if tag.find_parent("table") is not None:
                continue

            tables.append(self._build_table(tag))

        return tuple(tables)

    def _build_table(self, tag: Tag) -> HtmlTable:
        """Build a structured representation of an HTML table."""
        rows: list[HtmlTableRow] = []

        for row_tag in tag.find_all("tr"):
            if row_tag.find_parent("table") is not tag:
                continue

            cells: list[HtmlTableCell] = []

            for cell_tag in row_tag.find_all(["th", "td"]):
                if cell_tag.find_parent("tr") is not row_tag:
                    continue

                text = self._normalize_text(
                    cell_tag.get_text(separator=" ", strip=True)
                )

                cells.append(
                    HtmlTableCell(
                        text=text,
                        is_header=cell_tag.name == "th",
                        colspan=self._parse_cell_span(
                            cell_tag.get("colspan")
                        ),
                        rowspan=self._parse_cell_span(
                            cell_tag.get("rowspan"),
                            allow_zero=True,
                        ),
                    )
                )

            rows.append(HtmlTableRow(cells=tuple(cells)))

        return HtmlTable(rows=tuple(rows))

    def _parse_cell_span(
        self,
        value: str | list[str] | None,
        allow_zero: bool = False,
    ) -> int:
        """Parse a table cell span attribute safely."""
        if not isinstance(value, str):
            return 1

        try:
            span = int(value.strip())
        except ValueError:
            return 1

        if span < 0 or (span == 0 and not allow_zero):
            return 1

        return span