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

    CHUNKING_VERSION = "1.2"
    ENCODING_NAME = "cl100k_base"
    MAX_PREFIX_RATIO = 0.4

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
            raise ValueError("overlap_tokens must be smaller than max_tokens.")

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

            chunks.extend(
                self._chunk_text(
                    text=text,
                    section_path=section_path,
                    source_format=document.source_format,
                )
            )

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

    def _fit_prefix(self, section_path: tuple[str, ...]) -> tuple[str, int]:
        """Build a section prefix that fits within safe token bounds."""
        if not section_path:
            return "", 0

        max_prefix_tokens = min(
            int(self.max_tokens * self.MAX_PREFIX_RATIO),
            self.max_tokens - self.overlap_tokens - 1,
        )
        if max_prefix_tokens <= 0:
            return "", 0

        for start_idx in range(len(section_path)):
            candidate_path = section_path[start_idx:]
            prefix = self._build_prefix(candidate_path)
            tokens = self._encode(prefix)
            if len(tokens) <= max_prefix_tokens:
                return prefix, len(tokens)

        raise ValueError("Section prefix exceeds the maximum allowed token budget.")

    def _chunk_text(
        self,
        text: str,
        section_path: tuple[str, ...],
        source_format: str,
    ) -> list[TextChunk]:
        prefix, prefix_tokens = self._fit_prefix(section_path)
        capacity = self.max_tokens - prefix_tokens
        units = self._split_semantic_units(text)

        chunks: list[TextChunk] = []
        current_units: list[str] = []

        for unit in units:
            unit_tokens = len(self._encode(unit))

            if unit_tokens > capacity:
                if current_units:
                    chunks.append(
                        self._build_chunk(
                            units=current_units,
                            prefix=prefix,
                            section_path=section_path,
                            source_format=source_format,
                            index=len(chunks),
                        )
                    )
                    current_units = []

                # Oversized sentences retain the existing sentence/word/token
                # fallback. No partial-sentence overlap is introduced here.
                for body, strategy in self._split_oversized_unit(unit, capacity):
                    content = self._add_prefix(prefix, body)
                    chunks.append(
                        TextChunk(
                            content=content,
                            chunk_index=len(chunks),
                            section_path=section_path,
                            token_count=len(self._encode(content)),
                            metadata={
                                "chunking_version": self.CHUNKING_VERSION,
                                "source_format": source_format,
                                "overlap_strategy": strategy,
                            },
                        )
                    )
                continue

            if current_units:
                candidate_body = "".join(current_units + [unit])

                if len(self._encode(candidate_body)) > capacity:
                    chunks.append(
                        self._build_chunk(
                            units=current_units,
                            prefix=prefix,
                            section_path=section_path,
                            source_format=source_format,
                            index=len(chunks),
                        )
                    )

                    overlap_units = self._select_overlap_units(current_units)

                    # Tokenization is not strictly additive across sentence
                    # boundaries. Drop the oldest overlap sentences until the
                    # next complete sentence fits alongside the overlap.
                    while overlap_units and len(
                        self._encode("".join(overlap_units) + unit)
                    ) > capacity:
                        overlap_units.pop(0)

                    current_units = overlap_units

            current_units.append(unit)

        if current_units:
            chunks.append(
                self._build_chunk(
                    units=current_units,
                    prefix=prefix,
                    section_path=section_path,
                    source_format=source_format,
                    index=len(chunks),
                )
            )

        return chunks

    def _split_oversized_unit(
        self,
        unit: str,
        capacity: int,
    ) -> list[tuple[str, str]]:
        """Split an oversized paragraph while preserving sentence boundaries."""
        sentences = [
            sentence.strip()
            for sentence in re.split(r"(?<=[.!?])\s+", unit.strip())
            if sentence.strip()
        ]

        # If sentence segmentation did not produce multiple pieces, the
        # paragraph is likely one unusually long sentence.
        if len(sentences) <= 1:
            return [
                (piece, strategy)
                for piece, strategy in self._split_oversized_sentence(
                    unit.strip(), capacity
                )
            ]

        result: list[tuple[str, str]] = []
        current_sentences: list[str] = []
        current_tokens = 0

        for sentence in sentences:
            sentence_tokens = len(self._encode(sentence))

            if sentence_tokens > capacity:
                if current_sentences:
                    result.append((" ".join(current_sentences), "oversized_paragraph_sentences"))
                    current_sentences = []
                    current_tokens = 0

                result.extend(self._split_oversized_sentence(sentence, capacity))
                continue

            candidate_tokens = len(self._encode(" ".join(current_sentences + [sentence])))
            if current_sentences and candidate_tokens > capacity:
                result.append((" ".join(current_sentences), "oversized_paragraph_sentences"))
                current_sentences = [sentence]
                current_tokens = sentence_tokens
            else:
                current_sentences.append(sentence)
                current_tokens = candidate_tokens

        if current_sentences:
            result.append((" ".join(current_sentences), "oversized_paragraph_sentences"))

        return result

    def _split_oversized_sentence(
        self,
        sentence: str,
        capacity: int,
    ) -> list[tuple[str, str]]:
        """Split an oversized sentence by words, using tokens only as fallback."""
        words = sentence.split()
        if not words:
            return []

        result: list[tuple[str, str]] = []
        current_words: list[str] = []

        for word in words:
            candidate = " ".join(current_words + [word])
            if len(self._encode(candidate)) <= capacity:
                current_words.append(word)
                continue

            if current_words:
                result.append((" ".join(current_words), "oversized_sentence_words"))
                current_words = []

            # A single word can exceed the remaining token budget (for
            # example, an unusually long URL or identifier). Only then use
            # token slicing, and keep every produced piece within capacity.
            if len(self._encode(word)) > capacity:
                token_ids = self._encode(word)
                for start in range(0, len(token_ids), capacity):
                    token_piece = self._decode_clean(token_ids[start:start + capacity]).strip()
                    if token_piece:
                        result.append((token_piece, "oversized_sentence_tokens"))
            else:
                current_words = [word]

        if current_words:
            result.append((" ".join(current_words), "oversized_sentence_words"))

        return result

    def _split_semantic_units(self, text: str) -> list[str]:
        """Split into sentence-level units while preserving all separators.

        Whitespace is attached to the following sentence. Joining the units
        therefore reproduces the original text exactly when overlap is off.
        """
        if not text:
            return []

        sentence_parts = re.split(r"(?<=[.!?])(\s+)", text)
        units: list[str] = []
        pending_separator = ""

        for part in sentence_parts:
            if not part:
                continue
            if part.isspace():
                pending_separator += part
                continue

            units.append(pending_separator + part)
            pending_separator = ""

        if pending_separator:
            if units:
                units[-1] += pending_separator
            else:
                units.append(pending_separator)

        return units or [text]

    def _select_overlap_units(self, units: list[str]) -> list[str]:
        """Select a contiguous suffix of complete sentences within the budget."""
        if self.overlap_tokens == 0 or not units:
            return []

        overlap: list[str] = []
        for unit in reversed(units):
            candidate = [unit] + overlap
            candidate_tokens = len(self._encode("".join(candidate)))

            # Never include a sentence that exceeds the overlap budget.
            if candidate_tokens > self.overlap_tokens:
                break

            overlap = candidate

        return overlap

    def _build_chunk(
        self,
        units: list[str],
        prefix: str,
        section_path: tuple[str, ...],
        source_format: str,
        index: int,
    ) -> TextChunk:
        # Units already carry their original separators. Do not synthesize
        # paragraph breaks here: with overlap disabled, chunk concatenation
        # must preserve the source text byte-for-byte at the string level.
        body = "".join(units)
        content = self._add_prefix(prefix, body)
        token_count = len(self._encode(content))

        return TextChunk(
            content=content,
            chunk_index=index,
            section_path=section_path,
            token_count=token_count,
            metadata={
                "chunking_version": self.CHUNKING_VERSION,
                "source_format": source_format,
                "overlap_strategy": "semantic_units",
            },
        )

    def _build_prefix(self, section_path: tuple[str, ...]) -> str:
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
        return self.encoding.encode(text, disallowed_special=())

    def _decode_clean(self, token_ids: list[int]) -> str:
        """Decode tokens safely, stripping incomplete trailing multi-byte characters."""
        decoded = self.encoding.decode(token_ids)
        return decoded.rstrip("\ufffd")
