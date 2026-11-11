
from dataclasses import FrozenInstanceError

import pytest

import tiktoken

from app.ingestion.parsers.document_models import (
    ParsedDocument,
    DocumentSection,
)
from app.ingestion.processors.chunker import (
    Chunker,
    TextChunk,
)


def make_document(**kwargs) -> ParsedDocument:
    kwargs.setdefault("text", "")
    kwargs.setdefault("source_format", "wikitext")
    return ParsedDocument(**kwargs)


@pytest.fixture
def chunker():
    return Chunker()


@pytest.fixture
def encoding():
    return tiktoken.get_encoding("cl100k_base")


class TestChunkerInitialization:

    def test_default_configuration(self, chunker):
        assert chunker.max_tokens == 800
        assert chunker.overlap_tokens == 100

    def test_custom_configuration(self):
        chunker = Chunker(
            max_tokens=500,
            overlap_tokens=50,
        )

        assert chunker.max_tokens == 500
        assert chunker.overlap_tokens == 50

    @pytest.mark.parametrize(
        "max_tokens, overlap_tokens",
        [
            (0, 100),
            (-1, 100),
            (800, -1),
            (100, 100),
            (100, 150),
        ],
    )
    def test_invalid_configuration_raises_value_error(
        self,
        max_tokens,
        overlap_tokens,
    ):
        with pytest.raises(ValueError):
            Chunker(
                max_tokens=max_tokens,
                overlap_tokens=overlap_tokens,
            )

    @pytest.mark.parametrize(
        "max_tokens, overlap_tokens",
        [
            ("800", 100),
            (800, "100"),
            (True, 100),
            (800, False),
        ],
    )
    def test_invalid_configuration_types_raise_type_error(
        self,
        max_tokens,
        overlap_tokens,
    ):
        with pytest.raises(TypeError):
            Chunker(
                max_tokens=max_tokens,
                overlap_tokens=overlap_tokens,
            )


class TestDocumentChunking:

    def test_chunk_empty_document(self, chunker):
        document = make_document(text="")

        result = chunker.chunk_document(document)

        assert result == ()

    def test_chunk_short_document(self, chunker):
        document = make_document(
            text="Arthas was the prince of Lordaeron."
        )

        result = chunker.chunk_document(document)

        assert len(result) == 1
        assert result[0].content == document.text
        assert result[0].chunk_index == 0
        assert result[0].section_path == ()

    def test_chunk_document_without_sections(self, chunker):
        document = make_document(
            text="Warcraft lore document."
        )

        result = chunker.chunk_document(document)

        assert len(result) == 1
        assert "Warcraft lore document." in result[0].content

    def test_chunk_document_with_lead_text_and_sections(self, chunker):
        document = make_document(
            text="Complete document text.",
            lead_text="Introduction to the Warcraft universe.",
            sections=(
                DocumentSection(
                    title="History",
                    level=1,
                    text="The history of Azeroth.",
                ),
            ),
        )

        result = chunker.chunk_document(document)

        assert len(result) == 2
        assert result[0].content == document.lead_text
        assert "The history of Azeroth." in result[1].content

    def test_chunk_document_ignores_empty_sections(self, chunker):
        document = make_document(
            lead_text="Introduction.",
            sections=(
                DocumentSection(
                    title="Empty Section",
                    level=1,
                    text="   ",
                ),
                DocumentSection(
                    title="History",
                    level=1,
                    text="Historical content.",
                ),
            ),
        )

        result = chunker.chunk_document(document)

        assert len(result) == 2
        assert all(chunk.content.strip() for chunk in result)


class TestSectionHierarchy:

    def test_preserves_section_path(self, chunker):
        document = make_document(
            sections=(
                DocumentSection(
                    title="History",
                    level=1,
                    text="Historical content.",
                ),
            ),
        )

        result = chunker.chunk_document(document)

        assert result[0].section_path == ("History",)

    def test_preserves_nested_section_hierarchy(self, chunker):
        document = make_document(
            sections=(
                DocumentSection(
                    title="History",
                    level=1,
                    text="Main historical content.",
                    children=(
                        DocumentSection(
                            title="First War",
                            level=2,
                            text="The First War began.",
                            children=(
                                DocumentSection(
                                    title="Aftermath",
                                    level=3,
                                    text="The aftermath of the war.",
                                ),
                            ),
                        ),
                    ),
                ),
            ),
        )

        result = chunker.chunk_document(document)

        assert len(result) == 3

        assert result[0].section_path == ("History",)

        assert result[1].section_path == (
            "History",
            "First War",
        )

        assert result[2].section_path == (
            "History",
            "First War",
            "Aftermath",
        )

    def test_includes_hierarchical_prefix_in_content(self, chunker):
        document = make_document(
            sections=(
                DocumentSection(
                    title="History",
                    level=1,
                    text="Historical content.",
                    children=(
                        DocumentSection(
                            title="First War",
                            level=2,
                            text="The First War began.",
                        ),
                    ),
                ),
            ),
        )

        result = chunker.chunk_document(document)

        child_chunk = result[1]

        assert child_chunk.content.startswith(
            "Section: History > First War"
        )

    def test_does_not_duplicate_document_text(self, chunker):
        document = make_document(
            text="Complete document text.",
            lead_text="Introduction.",
            sections=(
                DocumentSection(
                    title="History",
                    level=1,
                    text="Historical content.",
                ),
            ),
        )

        result = chunker.chunk_document(document)

        all_content = "\n".join(
            chunk.content for chunk in result
        )

        assert "Complete document text." not in all_content
        assert all_content.count("Introduction.") == 1
        assert all_content.count("Historical content.") == 1


class TestTokenLimits:

    def test_chunks_respect_maximum_token_limit(
        self,
        chunker,
        encoding,
    ):
        document = make_document(
            text="abcdefghijklmnopqrstuvwxyz" * 2000
        )

        result = chunker.chunk_document(document)

        assert len(result) > 1

        for chunk in result:
            actual_tokens = len(
                encoding.encode(chunk.content)
            )

            assert actual_tokens <= chunker.max_tokens
            assert chunk.token_count == actual_tokens

    def test_token_count_includes_hierarchical_prefix(
        self,
        chunker,
        encoding,
    ):
        document = make_document(
            sections=(
                DocumentSection(
                    title="History",
                    level=1,
                    text="The history of Azeroth.",
                ),
            ),
        )

        result = chunker.chunk_document(document)

        chunk = result[0]

        assert chunk.token_count == len(
            encoding.encode(chunk.content)
        )

        assert chunk.token_count <= chunker.max_tokens

    def test_long_section_prefix_raises_value_error(self):
        chunker = Chunker(
            max_tokens=100,
            overlap_tokens=10,
        )

        document = make_document(
            sections=(
                DocumentSection(
                    title="History " * 200,
                    level=1,
                    text="Historical content.",
                ),
            ),
        )

        with pytest.raises(ValueError):
            chunker.chunk_document(document)


class TestChunkOverlap:

    def test_applies_configured_overlap(
        self,
        chunker,
        encoding,
    ):
        text = "abcdefghijklmnopqrstuvwxyz" * 2000

        document = make_document(text=text)

        result = chunker.chunk_document(document)

        assert len(result) > 1

        previous_tokens = encoding.encode(result[0].content)
        next_tokens = encoding.encode(result[1].content)

        assert previous_tokens[-100:] == next_tokens[:100]

    def test_overlap_can_be_disabled(self):
        chunker = Chunker(
            max_tokens=800,
            overlap_tokens=0,
        )

        text = " ".join(
            f"UniqueWord{i} describes event number {i}."
            for i in range(2000)
        )

        document = make_document(text=text)

        result = chunker.chunk_document(document)

        assert len(result) > 1

        reconstructed_text = "".join(
            chunk.content for chunk in result
        )

        assert reconstructed_text == text

class TestChunkMetadata:

    def test_generates_sequential_chunk_indexes(self, chunker):
        document = make_document(
            text="abcdefghijklmnopqrstuvwxyz" * 2000
        )

        result = chunker.chunk_document(document)

        assert [
            chunk.chunk_index for chunk in result
        ] == list(range(len(result)))

    def test_preserves_source_format(self, chunker):
        document = make_document(
            text="Warcraft lore.",
            source_format="html",
        )

        result = chunker.chunk_document(document)

        assert result[0].metadata["source_format"] == "html"

    def test_includes_chunking_version(self, chunker):
        document = make_document(
            text="Warcraft lore."
        )

        result = chunker.chunk_document(document)

        assert (
            result[0].metadata["chunking_version"]
            == Chunker.CHUNKING_VERSION
        )

    def test_returns_text_chunk_instances(self, chunker):
        document = make_document(
            text="Warcraft lore."
        )

        result = chunker.chunk_document(document)

        assert all(
            isinstance(chunk, TextChunk)
            for chunk in result
        )


class TestChunkerIntegrity:

    def test_does_not_modify_original_document(self, chunker):
        document = make_document(
            text="Original document text.",
            lead_text="Original introduction.",
            sections=(
                DocumentSection(
                    title="History",
                    level=1,
                    text="Original section content.",
                ),
            ),
        )

        result = chunker.chunk_document(document)

        assert document.text == "Original document text."
        assert document.lead_text == "Original introduction."
        assert document.sections[0].text == (
            "Original section content."
        )

        assert result

    def test_chunking_is_deterministic(self, chunker):
        document = make_document(
            text="abcdefghijklmnopqrstuvwxyz" * 2000
        )

        first_result = chunker.chunk_document(document)
        second_result = chunker.chunk_document(document)

        assert second_result == first_result

    def test_rejects_invalid_document_type(self, chunker):
        with pytest.raises(TypeError):
            chunker.chunk_document("Invalid document")

    def test_text_chunk_is_frozen(self):
        chunk = TextChunk(
            content="Test content.",
            chunk_index=0,
            section_path=("History",),
            token_count=5,
            metadata={},
        )

        with pytest.raises(FrozenInstanceError):
            chunk.content = "Modified content."
