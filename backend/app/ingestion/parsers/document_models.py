
from dataclasses import dataclass, field
from typing import Literal


DocumentSourceFormat = Literal["wikitext", "html"]
DocumentLinkType = Literal["internal", "external"]


@dataclass(frozen=True)
class DocumentSection:
    """Represents a document section and its nested subsections."""

    title: str
    level: int
    text: str
    children: tuple["DocumentSection", ...] = ()


@dataclass(frozen=True)
class DocumentLink:
    """Represents an internal or external document link."""

    target: str
    text: str | None = None
    link_type: DocumentLinkType = "internal"


@dataclass(frozen=True)
class DocumentImage:
    """Represents an image referenced by a document."""

    src: str
    alt: str | None = None
    title: str | None = None


@dataclass(frozen=True)
class DocumentListItem:
    """Represents an individual item in a document list."""

    text: str
    children: tuple["DocumentList", ...] = ()


@dataclass(frozen=True)
class DocumentList:
    """Represents an ordered or unordered document list."""

    ordered: bool
    items: tuple[DocumentListItem, ...]


@dataclass(frozen=True)
class DocumentTableCell:
    """Represents a cell in a document table."""

    text: str
    is_header: bool = False
    colspan: int = 1
    rowspan: int = 1


@dataclass(frozen=True)
class DocumentTableRow:
    """Represents a row in a document table."""

    cells: tuple[DocumentTableCell, ...]


@dataclass(frozen=True)
class DocumentTable:
    """Represents a structured document table."""

    rows: tuple[DocumentTableRow, ...]


@dataclass(frozen=True)
class DocumentCategory:
    """Represents a wiki category."""

    name: str
    sort_key: str | None = None


@dataclass(frozen=True)
class DocumentReference:
    """Represents a document reference."""

    name: str | None = None
    group: str | None = None
    content: str | None = None


@dataclass(frozen=True)
class DocumentTemplate:
    """Represents a wiki template."""

    name: str


@dataclass(frozen=True)
class ParsedDocument:
    """Unified structured representation of parsed document content."""

    text: str
    source_format: DocumentSourceFormat

    lead_text: str | None = None

    sections: tuple[DocumentSection, ...] = ()
    links: tuple[DocumentLink, ...] = ()
    images: tuple[DocumentImage, ...] = ()
    lists: tuple[DocumentList, ...] = ()
    tables: tuple[DocumentTable, ...] = ()

    categories: tuple[DocumentCategory, ...] = ()
    references: tuple[DocumentReference, ...] = ()
    templates: tuple[DocumentTemplate, ...] = ()

    metadata: dict[str, object] = field(default_factory=dict)
