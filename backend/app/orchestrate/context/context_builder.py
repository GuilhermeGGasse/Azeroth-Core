
from collections.abc import Sequence

from app.orchestrate.schemas.retrieval import RetrievedChunk


class ContextBuilder:
    """
    Organizes retrieved chunks into a structured context
    that can be consumed by the prompt builder.
    """

    def build(self, chunks: Sequence[RetrievedChunk]) -> str:
        """
        Builds a textual context from retrieved chunks.

        The original retrieval order is preserved, so chunks
        with higher similarity remain first.

        Returns an empty string when no chunks are provided.
        """

        if not chunks:
            return ""

        context_sections: list[str] = []

        for index, chunk in enumerate(chunks, start=1):
            section = self._format_chunk(index, chunk)
            context_sections.append(section)

        return "\n\n".join(context_sections)

    def _format_chunk(
        self,
        index: int,
        chunk: RetrievedChunk,
    ) -> str:
        """Formats an individual retrieved chunk."""

        section_path = (
            " > ".join(chunk.section_path)
            if chunk.section_path
            else "Not specified"
        )

        source_url = chunk.source_url or "Not available"

        return (
            f"[SOURCE {index}]\n"
            f"Title: {chunk.source_title}\n"
            f"Source key: {chunk.source_key}\n"
            f"Section: {section_path}\n"
            f"Similarity: {chunk.similarity:.4f}\n"
            f"URL: {source_url}\n"
            f"Content:\n"
            f"{chunk.content}"
        )
