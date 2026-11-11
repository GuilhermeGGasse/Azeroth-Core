
from dataclasses import dataclass
import re

import tiktoken

from app.ingestion.parsers.document_models import (
    DocumentSection,
    ParsedDocument,
)


@dataclass(frozen=True)
class TextChunk:
    content: str
    chunk_index: int
    section_path: tuple[str, ...]
    token_count: int
    metadata: dict[str, object]


class Chunker:
    """Split normalized documents into context-aware text chunks."""

    CHUNKING_VERSION = "1.0"
    ENCODING_NAME = "cl100k_base"

    def __init__(
        self,
        max_tokens: int = 800,
        overlap_tokens: int = 100,
    ) -> None:
        if isinstance(max_tokens, bool) or not isinstance(max_tokens, int):
            raise TypeError("max_tokens must be an integer.")

        if isinstance(overlap_tokens, bool) or not isinstance(
            overlap_tokens, int
        ):
            raise TypeError("overlap_tokens must be an integer.")

        if max_tokens <= 0:
            raise ValueError("max_tokens must be greater than zero.")

        if overlap_tokens < 0:
            raise ValueError("overlap_tokens cannot be negative.")

        if overlap_tokens >= max_tokens:
            raise ValueError(
                "overlap_tokens must be smaller than max_tokens."
            )

        self.max_tokens = max_tokens
        self.overlap_tokens = overlap_tokens
        self.encoding = tiktoken.get_encoding(self.ENCODING_NAME)

    def chunk_document(
        self,
        document: ParsedDocument,
    ) -> tuple[TextChunk, ...]:
        if not isinstance(document, ParsedDocument):
            raise TypeError("document must be a ParsedDocument instance.")

        sections = self._collect_sections(document)

        if not sections:
            sections = [((), document.text)]

        chunks: list[TextChunk] = []

        for section_path, text in sections:
            if not text or not text.strip():
                continue

            section_chunks = self._chunk_text(
                text=text,
                section_path=section_path,
                source_format=document.source_format,
            )

            chunks.extend(section_chunks)

        return tuple(
            TextChunk(
                content=chunk.content,
                chunk_index=index,
                section_path=chunk.section_path,
                token_count=chunk.token_count,
                metadata=chunk.metadata,
            )
            for index, chunk in enumerate(chunks)
        )

    def _collect_sections(
        self,
        document: ParsedDocument,
    ) -> list[tuple[tuple[str, ...], str]]:
        """Extract introductory text and section text without duplication."""

        result: list[tuple[tuple[str, ...], str]] = []

        if not document.sections:
            return result

        if document.lead_text and document.lead_text.strip():
            result.append(((), document.lead_text))

        def visit(
            sections: tuple[DocumentSection, ...],
            parent_path: tuple[str, ...],
        ) -> None:
            for section in sections:
                current_path = parent_path + (section.title,)

                if section.text and section.text.strip():
                    result.append((current_path, section.text))

                visit(section.children, current_path)

        visit(document.sections, ())

        return result

    def _chunk_text(
        self,
        text: str,
        section_path: tuple[str, ...],
        source_format: str,
    ) -> list[TextChunk]:
        prefix = self._build_prefix(section_path)
        prefix_tokens = len(self._encode(prefix)) if prefix else 0

        content_capacity = self.max_tokens - prefix_tokens

        if content_capacity <= self.overlap_tokens:
            raise ValueError(
                "The section prefix is too long for the configured "
                "token limit and overlap."
            )

        token_ids = self._encode(text)

        if not token_ids:
            return []

        chunks: list[TextChunk] = []
        start = 0

        while start < len(token_ids):
            hard_end = min(
                start + content_capacity,
                len(token_ids),
            )

            end = hard_end

            if hard_end < len(token_ids):
                end = self._find_preferred_boundary(
                    token_ids=token_ids,
                    start=start,
                    hard_end=hard_end,
                )

            # Prevent an excessively short chunk caused by a nearby
            # preferred boundary.
            if end - start <= self.overlap_tokens:
                end = hard_end

            body = self.encoding.decode(token_ids[start:end])
            content = self._add_prefix(prefix, body)
            token_count = len(self._encode(content))

            # Account for tokenization differences introduced by
            # concatenating the contextual prefix and the body.
            while token_count > self.max_tokens and end > start + 1:
                end -= 1
                body = self.encoding.decode(token_ids[start:end])
                content = self._add_prefix(prefix, body)
                token_count = len(self._encode(content))

            if token_count > self.max_tokens:
                raise ValueError(
                    "Unable to produce a chunk within the configured "
                    "token limit."
                )

            chunks.append(
                TextChunk(
                    content=content,
                    chunk_index=len(chunks),
                    section_path=section_path,
                    token_count=token_count,
                    metadata={
                        "chunking_version": self.CHUNKING_VERSION,
                        "source_format": source_format,
                    },
                )
            )

            if end >= len(token_ids):
                break

            next_start = end - self.overlap_tokens

            # Always advance, even if a preferred boundary was found
            # unusually close to the beginning of the current window.
            start = max(start + 1, next_start)

        return chunks

    def _find_preferred_boundary(
        self,
        token_ids: list[int],
        start: int,
        hard_end: int,
    ) -> int:
        """Prefer paragraph, sentence and word boundaries, in that order."""

        candidate_ids = token_ids[start:hard_end]
        candidate_text = self.encoding.decode(candidate_ids)

        minimum_position = len(candidate_text) * 0.5

        patterns = (
            r"\n\s*\n+",
            r"""(?<=[.!?])(?:["')\]]*)\s+""",
            r"\s+",
        )

        for pattern in patterns:
            matches = list(re.finditer(pattern, candidate_text))

            for match in reversed(matches):
                if match.end() < minimum_position:
                    continue

                boundary_position = match.end()

                low = start + 1
                high = hard_end
                best = None

                while low <= high:
                    middle = (low + high) // 2

                    decoded = self.encoding.decode(
                        token_ids[start:middle]
                    )

                    if len(decoded) <= boundary_position:
                        best = middle
                        low = middle + 1
                    else:
                        high = middle - 1

                if best is not None:
                    return best

        return hard_end


    def _build_prefix(
        self,
        section_path: tuple[str, ...],
    ) -> str:
        if not section_path:
            return ""

        hierarchy = " > ".join(section_path)
        return f"Section: {hierarchy}"

    @staticmethod
    def _add_prefix(prefix: str, body: str) -> str:
        if not prefix:
            return body

        return f"{prefix}\n\n{body}"

    def _encode(self, text: str) -> list[int]:
        return self.encoding.encode(
            text,
            disallowed_special=(),
        )
