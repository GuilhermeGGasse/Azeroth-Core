
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models.source_revision import SourceRevision


class RevisionContentConflictError(ValueError):
    """Raised when an existing wiki revision has a different content hash."""


class SourceRevisionRepository:
    def __init__(self, session: Session) -> None:
        if not isinstance(session, Session):
            raise TypeError("session must be a SQLAlchemy Session.")

        self._session = session

    def get_by_id(self, revision_id: uuid.UUID) -> SourceRevision | None:
        if not isinstance(revision_id, uuid.UUID):
            raise TypeError("revision_id must be a UUID.")

        return self._session.get(SourceRevision, revision_id)

    def get_by_source_and_wiki_revision(
        self,
        source_id: uuid.UUID,
        wiki_revision_id: int,
    ) -> SourceRevision | None:
        self._validate_source_id(source_id)
        self._validate_wiki_revision_id(wiki_revision_id)

        statement = select(SourceRevision).where(
            SourceRevision.source_id == source_id,
            SourceRevision.wiki_revision_id == wiki_revision_id,
        )

        return self._session.scalar(statement)

    def create(
        self,
        *,
        source_id: uuid.UUID,
        wiki_revision_id: int,
        parent_revision_id: int | None,
        revision_timestamp: datetime,
        revision_user: str | None,
        comment: str | None,
        content_size: int,
        wiki_sha1: str | None,
        content_hash: str,
        content_model: str,
        content_format: str,
        content: str,
        metadata_: dict[str, Any] | None = None,
    ) -> SourceRevision:
        self._validate_revision_data(
            source_id=source_id,
            wiki_revision_id=wiki_revision_id,
            parent_revision_id=parent_revision_id,
            revision_timestamp=revision_timestamp,
            revision_user=revision_user,
            comment=comment,
            content_size=content_size,
            wiki_sha1=wiki_sha1,
            content_hash=content_hash,
            content_model=content_model,
            content_format=content_format,
            content=content,
            metadata_=metadata_,
        )

        revision = SourceRevision(
            source_id=source_id,
            wiki_revision_id=wiki_revision_id,
            parent_revision_id=parent_revision_id,
            revision_timestamp=revision_timestamp,
            revision_user=revision_user,
            comment=comment,
            content_size=content_size,
            wiki_sha1=wiki_sha1,
            content_hash=content_hash,
            content_model=content_model,
            content_format=content_format,
            content=content,
            metadata_=metadata_ if metadata_ is not None else {},
        )

        self._session.add(revision)
        self._session.flush()

        return revision

    def get_or_create(
        self,
        *,
        source_id: uuid.UUID,
        wiki_revision_id: int,
        parent_revision_id: int | None,
        revision_timestamp: datetime,
        revision_user: str | None,
        comment: str | None,
        content_size: int,
        wiki_sha1: str | None,
        content_hash: str,
        content_model: str,
        content_format: str,
        content: str,
        metadata_: dict[str, Any] | None = None,
    ) -> tuple[SourceRevision, bool]:
        self._validate_revision_data(
            source_id=source_id,
            wiki_revision_id=wiki_revision_id,
            parent_revision_id=parent_revision_id,
            revision_timestamp=revision_timestamp,
            revision_user=revision_user,
            comment=comment,
            content_size=content_size,
            wiki_sha1=wiki_sha1,
            content_hash=content_hash,
            content_model=content_model,
            content_format=content_format,
            content=content,
            metadata_=metadata_,
        )

        existing = self.get_by_source_and_wiki_revision(
            source_id=source_id,
            wiki_revision_id=wiki_revision_id,
        )

        if existing is not None:
            if existing.content_hash.lower() != content_hash.lower():
                raise RevisionContentConflictError(
                    "The content hash differs from the stored version of "
                    f"wiki revision {wiki_revision_id}."
                )

            return existing, False

        revision = self.create(
            source_id=source_id,
            wiki_revision_id=wiki_revision_id,
            parent_revision_id=parent_revision_id,
            revision_timestamp=revision_timestamp,
            revision_user=revision_user,
            comment=comment,
            content_size=content_size,
            wiki_sha1=wiki_sha1,
            content_hash=content_hash,
            content_model=content_model,
            content_format=content_format,
            content=content,
            metadata_=metadata_,
        )

        return revision, True

    @staticmethod
    def _validate_source_id(source_id: uuid.UUID) -> None:
        if not isinstance(source_id, uuid.UUID):
            raise TypeError("source_id must be a UUID.")

    @staticmethod
    def _validate_wiki_revision_id(wiki_revision_id: int) -> None:
        if (
            not isinstance(wiki_revision_id, int)
            or isinstance(wiki_revision_id, bool)
            or wiki_revision_id <= 0
        ):
            raise ValueError("wiki_revision_id must be a positive integer.")

    @classmethod
    def _validate_revision_data(
        cls,
        *,
        source_id: uuid.UUID,
        wiki_revision_id: int,
        parent_revision_id: int | None,
        revision_timestamp: datetime,
        revision_user: str | None,
        comment: str | None,
        content_size: int,
        wiki_sha1: str | None,
        content_hash: str,
        content_model: str,
        content_format: str,
        content: str,
        metadata_: dict[str, Any] | None,
    ) -> None:
        cls._validate_source_id(source_id)
        cls._validate_wiki_revision_id(wiki_revision_id)

        if parent_revision_id is not None:
            if (
                not isinstance(parent_revision_id, int)
                or isinstance(parent_revision_id, bool)
                or parent_revision_id <= 0
            ):
                raise ValueError(
                    "parent_revision_id must be a positive integer."
                )

        if not isinstance(revision_timestamp, datetime):
            raise TypeError("revision_timestamp must be a datetime.")

        if (
            revision_timestamp.tzinfo is None
            or revision_timestamp.utcoffset() is None
        ):
            raise ValueError("revision_timestamp must be timezone-aware.")

        if (
            not isinstance(content_size, int)
            or isinstance(content_size, bool)
            or content_size < 0
        ):
            raise ValueError("content_size must be a non-negative integer.")

        if not isinstance(content_hash, str):
            raise TypeError("content_hash must be a string.")

        if len(content_hash) != 64:
            raise ValueError("content_hash must contain exactly 64 characters.")

        try:
            int(content_hash, 16)
        except ValueError as exc:
            raise ValueError("content_hash must be a hexadecimal SHA-256 hash.") from exc

        cls._validate_required_string(
            content_model,
            "content_model",
            max_length=50,
        )
        cls._validate_required_string(
            content_format,
            "content_format",
            max_length=100,
        )

        if not isinstance(content, str):
            raise TypeError("content must be a string.")

        cls._validate_optional_string(revision_user, "revision_user")
        cls._validate_optional_string(comment, "comment")
        cls._validate_optional_string(wiki_sha1, "wiki_sha1", max_length=40)

        if metadata_ is not None and not isinstance(metadata_, dict):
            raise TypeError("metadata_ must be a dictionary or None.")

    @staticmethod
    def _validate_required_string(
        value: str,
        field_name: str,
        *,
        max_length: int,
    ) -> None:
        if not isinstance(value, str):
            raise TypeError(f"{field_name} must be a string.")

        if not value.strip():
            raise ValueError(f"{field_name} cannot be empty.")

        if len(value) > max_length:
            raise ValueError(
                f"{field_name} cannot exceed {max_length} characters."
            )

    @staticmethod
    def _validate_optional_string(
        value: str | None,
        field_name: str,
        *,
        max_length: int | None = None,
    ) -> None:
        if value is not None and not isinstance(value, str):
            raise TypeError(f"{field_name} must be a string or None.")

        if value is not None and max_length is not None:
            if len(value) > max_length:
                raise ValueError(
                    f"{field_name} cannot exceed {max_length} characters."
                )