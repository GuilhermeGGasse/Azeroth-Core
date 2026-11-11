
import hashlib
import json

from dataclasses import fields, is_dataclass

from app.ingestion.parsers.document_models import ParsedDocument


class Hasher:
    """
    Generates deterministic SHA-256 hashes for text, documents,
    and document chunks.

    The hasher does not normalize or modify input data.
    """

    def hash_text(self, text: str) -> str:
        """
        Generate a SHA-256 hash from a text string.
        """
        self._validate_text(text)

        return self._sha256(text.encode("utf-8"))

    def hash_chunk(self, content: str) -> str:
        """
        Generate a SHA-256 hash from a chunk's textual content.

        Chunk position, index, and section path are not considered.
        """
        self._validate_text(content)

        return self._sha256(content.encode("utf-8"))

    def hash_document(self, document: ParsedDocument) -> str:
        """
        Generate a deterministic SHA-256 hash from a ParsedDocument.

        All document fields are considered except metadata.
        Structural ordering is preserved.
        """
        if not isinstance(document, ParsedDocument):
            raise TypeError(
                "document must be an instance of ParsedDocument"
            )

        payload = self._serialize(document)

        serialized = json.dumps(
            payload,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        )

        return self._sha256(serialized.encode("utf-8"))

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------

    @staticmethod
    def _validate_text(text: str) -> None:
        if not isinstance(text, str):
            raise TypeError("text must be a string")

    # ------------------------------------------------------------------
    # Serialization
    # ------------------------------------------------------------------

    def _serialize(self, value: object) -> object:
        """
        Convert dataclasses and collections into deterministic
        JSON-compatible structures.

        Metadata fields are intentionally excluded.
        """
        if is_dataclass(value) and not isinstance(value, type):
            return {
                field.name: self._serialize(
                    getattr(value, field.name)
                )
                for field in fields(value)
                if field.name != "metadata"
            }

        if isinstance(value, (tuple, list)):
            return [
                self._serialize(item)
                for item in value
            ]

        if isinstance(value, dict):
            return {
                key: self._serialize(item)
                for key, item in value.items()
            }

        return value

    # ------------------------------------------------------------------
    # Hash generation
    # ------------------------------------------------------------------

    @staticmethod
    def _sha256(content: bytes) -> str:
        return hashlib.sha256(content).hexdigest()
