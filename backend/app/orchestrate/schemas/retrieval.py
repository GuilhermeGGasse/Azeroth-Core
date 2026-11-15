from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class RetrievedChunk:
    chunk_id: UUID
    revision_id: UUID
    content: str
    section_path: tuple[str, ...]
    similarity: float
    source_title: str
    source_key: str
    source_url: str | None