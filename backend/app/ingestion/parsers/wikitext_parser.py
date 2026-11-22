from copy import deepcopy
from dataclasses import dataclass, field
import re

import mwparserfromhell
from mwparserfromhell.nodes import Heading
from mwparserfromhell.wikicode import Wikicode


@dataclass(frozen=True)
class WikiLink:
    target: str
    text: str | None = None


@dataclass(frozen=True)
class ExternalLink:
    url: str
    text: str | None = None


@dataclass(frozen=True)
class WikiReference:
    name: str | None
    group: str | None
    content: str | None


@dataclass(frozen=True)
class WikiTemplate:
    name: str


@dataclass(frozen=True)
class DocumentSection:
    title: str
    level: int
    text: str
    children: tuple["DocumentSection", ...] = ()


@dataclass(frozen=True)
class WikitextDocument:
    text: str
    lead_text: str
    sections: tuple[DocumentSection, ...]
    internal_links: tuple[WikiLink, ...]
    external_links: tuple[ExternalLink, ...]
    categories: tuple[str, ...]
    references: tuple[WikiReference, ...]
    templates: tuple[WikiTemplate, ...]


@dataclass
class _SectionBuilder:
    title: str
    level: int
    nodes: list = field(default_factory=list)
    children: list["_SectionBuilder"] = field(default_factory=list)


class WikitextParser:
    """
    Parses MediaWiki Wikitext into a structured document representation.
    """

    MEDIA_NAMESPACES = (
        "file:",
        "image:",
        "media:",
    )

    INLINE_TEMPLATE_MAP = {
        "vanilla-inline": "Classic",
        "bc-inline": "The Burning Crusade",
        "wotlk-inline": "Wrath of the Lich King",
        "cata-inline": "Cataclysm",
        "mop-inline": "Mists of Pandaria",
        "wod-inline": "Warlords of Draenor",
        "legion-inline": "Legion",
        "bfa-inline": "Battle for Azeroth",
        "sl-inline": "Shadowlands",
        "df-inline": "Dragonflight",
        "tww-inline": "The War Within",
    }

    def parse(self, content: str) -> WikitextDocument:
        """
        Parse Wikitext and extract its textual and structural elements.
        """
        if not isinstance(content, str):
            raise TypeError("Wikitext content must be a string.")

        code = mwparserfromhell.parse(content)

        lead_nodes = []
        root_sections = []
        section_stack = []

        # Build the document section hierarchy.
        for node in code.nodes:
            if isinstance(node, Heading):
                level = node.level
                title = node.title.strip_code().strip()

                section = _SectionBuilder(
                    title=title,
                    level=level,
                )

                while section_stack and section_stack[-1].level >= level:
                    section_stack.pop()

                if section_stack:
                    section_stack[-1].children.append(section)
                else:
                    root_sections.append(section)

                section_stack.append(section)

            elif section_stack:
                section_stack[-1].nodes.append(node)

            else:
                lead_nodes.append(node)

        lead_text = self._strip_code(lead_nodes)

        sections = tuple(
            self._build_section(section)
            for section in root_sections
        )

        internal_links = []
        categories = []

        for link in code.filter_wikilinks():
            target = str(link.title).strip()
            target_cf = target.casefold()

            if target_cf.startswith("category:"):
                category = target.split(":", 1)[1].strip()

                if category:
                    categories.append(category)

                continue

            if target_cf.startswith(self.MEDIA_NAMESPACES):
                continue

            display_text = (
                self._strip_code(list(link.text.nodes))
                if link.text is not None
                else None
            )

            internal_links.append(
                WikiLink(
                    target=target,
                    text=display_text or None,
                )
            )

        external_links = []

        for link in code.filter_external_links():
            display_text = (
                self._strip_code(list(link.title.nodes))
                if link.title is not None
                else None
            )

            external_links.append(
                ExternalLink(
                    url=str(link.url).strip(),
                    text=display_text or None,
                )
            )

        references = []

        for tag in code.filter_tags():
            if str(tag.tag).strip().casefold() != "ref":
                continue

            name = self._get_tag_attribute(tag, "name")
            group = self._get_tag_attribute(tag, "group")

            references.append(
                WikiReference(
                    name=self._attribute_value(name),
                    group=self._attribute_value(group),
                    content=(
                        (
                            self._strip_code(list(tag.contents.nodes))
                            or None
                        )
                        if tag.contents is not None
                        else None
                    ),
                )
            )

        templates = tuple(
            WikiTemplate(
                name=template.name.strip_code().strip()
            )
            for template in code.filter_templates()
        )

        return WikitextDocument(
            text=self._strip_code(list(code.nodes)),
            lead_text=lead_text,
            sections=sections,
            internal_links=tuple(internal_links),
            external_links=tuple(external_links),
            categories=tuple(dict.fromkeys(categories)),
            references=tuple(references),
            templates=templates,
        )

    def _build_section(
        self,
        section: _SectionBuilder,
    ) -> DocumentSection:
        return DocumentSection(
            title=section.title,
            level=section.level,
            text=self._strip_code(section.nodes),
            children=tuple(
                self._build_section(child)
                for child in section.children
            ),
        )

    @classmethod
    def _strip_code(cls, nodes: list) -> str:
        """
        Extract plain text while preserving paragraph boundaries,
        removing media embeds, category links, reference tags,
        and resolving inline templates.
        """
        if not nodes:
            return ""

        code = Wikicode(nodes=deepcopy(nodes))

        # 1. Empty <ref> tag contents
        for tag in code.filter_tags(recursive=True):
            if str(tag.tag).strip().casefold() == "ref":
                tag.contents = Wikicode(nodes=[])

        # 2. Remove media embeds and category links
        for link in list(code.filter_wikilinks(recursive=True)):
            target_cf = str(link.title).strip().casefold()

            if (
                target_cf.startswith(cls.MEDIA_NAMESPACES)
                or target_cf.startswith("category:")
            ):
                try:
                    code.remove(link)
                except ValueError:
                    pass

        # 3. Resolve common inline templates before strip_code()
        for template in list(code.filter_templates(recursive=True)):
            tpl_name = template.name.strip_code().strip().casefold()

            if tpl_name in cls.INLINE_TEMPLATE_MAP:
                try:
                    code.replace(template, cls.INLINE_TEMPLATE_MAP[tpl_name])
                except ValueError:
                    pass

            elif tpl_name in {"expac", "text"} and template.has(1):
                try:
                    val = template.get(1).value.strip_code().strip()
                    code.replace(template, val)
                except ValueError:
                    pass

        text = code.strip_code(collapse=False)
        text = re.sub(r"[ \t]{2,}", " ", text)

        return cls._normalize_block_text(text)

    @staticmethod
    def _normalize_block_text(text: str) -> str:
        """
        Normalize whitespace without collapsing paragraph boundaries.
        """
        text = text.replace("\r\n", "\n").replace("\r", "\n")

        lines = [
            line.rstrip()
            for line in text.split("\n")
        ]

        normalized = []

        for line in lines:
            if not line.strip():
                if normalized and normalized[-1] != "":
                    normalized.append("")
                continue

            normalized.append(line)

        return "\n".join(normalized).strip()

    @staticmethod
    def _attribute_value(attribute) -> str | None:
        if attribute is None:
            return None

        value = attribute.value.strip_code().strip()
        return value or None

    @staticmethod
    def _get_tag_attribute(tag, name: str):
        for attribute in reversed(tag.attributes):
            attribute_name = str(attribute.name).strip()

            if attribute_name.casefold() == name.casefold():
                return attribute

        return None