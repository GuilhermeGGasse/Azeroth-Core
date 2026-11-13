
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True, slots=True)
class EmbeddingResult:
    chunk_index: int
    embedding: tuple[float, ...]
    model: str

    def __post_init__(self) -> None:
        if isinstance(self.chunk_index, bool) or self.chunk_index < 0:
            raise ValueError("chunk_index must be a non-negative integer")

        if not isinstance(self.embedding, tuple) or not self.embedding:
            raise ValueError("embedding must be a non-empty tuple")

        if not all(
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and isfinite(value)
            for value in self.embedding
        ):
            raise ValueError("embedding must contain only finite numbers")

        if not isinstance(self.model, str) or not self.model.strip():
            raise ValueError("model must be a non-empty string")
