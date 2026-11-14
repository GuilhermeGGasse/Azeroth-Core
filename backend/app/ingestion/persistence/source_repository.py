
import uuid
from datetime import datetime

from sqlalchemy import null, select
from sqlalchemy.orm import Session

from app.database.models.source import Source

class SourceRepository:
    """Handles persistence and retrieval of ingestion sources."""

    SOURCE_TYPES = {"wiki", "book", "other"}
    STATUSES = {"pending", "processing", "completed", "failed"}

    UPDATABLE_FIELDS = {
        "title",
        "source_type",
        "url",
        "language",
        "content_hash",
        "status",
        "last_fetched_at",
        "metadata_",
    }

    def __init__(self, session: Session) -> None:
        if not isinstance(session, Session):
            raise TypeError("session must be a SQLAlchemy Session")

        self.session = session

    # ------------------------------------------------------------------
    # Retrieval
    # ------------------------------------------------------------------

    def get_by_id(self, source_id: uuid.UUID) -> Source | None:
        self._validate_uuid(source_id, "source_id")

        return self.session.get(Source, source_id)

    def get_by_source_key(self, source_key: str) -> Source | None:
        self._validate_non_empty_string(source_key, "source_key")

        statement = select(Source).where(
            Source.source_key == source_key
        )

        return self.session.scalar(statement)

    # ------------------------------------------------------------------
    # Creation
    # ------------------------------------------------------------------

    def create(
        self,
        *,
        title: str,
        source_type: str,
        source_key: str,
        url: str | None = None,
        language: str | None = "en",
        content_hash: str | None = None,
        status: str = "pending",
        last_fetched_at: datetime | None = None,
        metadata_: dict | None = None,
    ) -> Source:
        self._validate_source_data(
            title=title,
            source_type=source_type,
            source_key=source_key,
            url=url,
            language=language,
            content_hash=content_hash,
            status=status,
            last_fetched_at=last_fetched_at,
            metadata_=metadata_,
        )

        source = Source(
            title=title,
            source_type=source_type,
            source_key=source_key,
            url=url,
            language=null() if language is None else language,
            content_hash=content_hash,
            status=status,
            last_fetched_at=last_fetched_at,
            metadata_=dict(metadata_) if metadata_ is not None else {},
        )

        self.session.add(source)
        self.session.flush()

        return source

    def get_or_create(
        self,
        *,
        title: str,
        source_type: str,
        source_key: str,
        url: str | None = None,
        language: str | None = "en",
        content_hash: str | None = None,
        status: str = "pending",
        last_fetched_at: datetime | None = None,
        metadata_: dict | None = None,
    ) -> tuple[Source, bool]:

        self._validate_source_data(
            title=title,
            source_type=source_type,
            source_key=source_key,
            url=url,
            language=language,
            content_hash=content_hash,
            status=status,
            last_fetched_at=last_fetched_at,
            metadata_=metadata_,
        )

        existing = self.get_by_source_key(source_key)

        if existing is not None:
            return existing, False

        source = self.create(
            title=title,
            source_type=source_type,
            source_key=source_key,
            url=url,
            language=language,
            content_hash=content_hash,
            status=status,
            last_fetched_at=last_fetched_at,
            metadata_=metadata_,
        )

        return source, True

    # ------------------------------------------------------------------
    # Update
    # ------------------------------------------------------------------

    def update(
        self,
        source: Source,
        **changes: object,
    ) -> Source:
        if not isinstance(source, Source):
            raise TypeError("source must be a Source instance")

        if not changes:
            return source

        invalid_fields = set(changes) - self.UPDATABLE_FIELDS

        if invalid_fields:
            invalid_names = ", ".join(sorted(invalid_fields))
            raise ValueError(
                f"Unsupported source fields: {invalid_names}"
            )

        self._validate_update_data(changes)

        for field, value in changes.items():
            setattr(source, field, value)

        self.session.add(source)
        self.session.flush()

        return source

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------

    def _validate_source_data(
        self,
        *,
        title: str,
        source_type: str,
        source_key: str,
        url: str | None,
        language: str | None,
        content_hash: str | None,
        status: str,
        last_fetched_at: datetime | None,
        metadata_: dict | None,
    ) -> None:
        self._validate_non_empty_string(title, "title")
        self._validate_non_empty_string(source_key, "source_key")
        self._validate_source_type(source_type)
        self._validate_status(status)

        self._validate_optional_string(url, "url")
        self._validate_optional_string(language, "language")
        self._validate_optional_string(content_hash, "content_hash")

        if language is not None and len(language) > 10:
            raise ValueError("language must contain at most 10 characters")

        if last_fetched_at is not None and not isinstance(
            last_fetched_at, datetime
        ):
            raise TypeError("last_fetched_at must be a datetime or None")

        if metadata_ is not None and not isinstance(metadata_, dict):
            raise TypeError("metadata_ must be a dictionary or None")

    def _validate_update_data(
        self,
        changes: dict[str, object],
    ) -> None:
        if "title" in changes:
            self._validate_non_empty_string(
                changes["title"], "title"
            )

        if "source_type" in changes:
            self._validate_source_type(changes["source_type"])

        if "status" in changes:
            self._validate_status(changes["status"])

        for field in ("url", "language", "content_hash"):
            if field in changes:
                self._validate_optional_string(
                    changes[field], field
                )

        if "language" in changes:
            language = changes["language"]

            if language is not None and len(language) > 10:
                raise ValueError(
                    "language must contain at most 10 characters"
                )

        if "last_fetched_at" in changes:
            value = changes["last_fetched_at"]

            if value is not None and not isinstance(value, datetime):
                raise TypeError(
                    "last_fetched_at must be a datetime or None"
                )

        if "metadata_" in changes:
            if not isinstance(changes["metadata_"], dict):
                raise TypeError("metadata_ must be a dictionary")

    @staticmethod
    def _validate_uuid(value: object, field: str) -> None:
        if not isinstance(value, uuid.UUID):
            raise TypeError(f"{field} must be a UUID")

    @staticmethod
    def _validate_non_empty_string(
        value: object,
        field: str,
    ) -> None:
        if not isinstance(value, str):
            raise TypeError(f"{field} must be a string")

        if not value.strip():
            raise ValueError(f"{field} cannot be empty")

    @staticmethod
    def _validate_optional_string(
        value: object,
        field: str,
    ) -> None:
        if value is not None and not isinstance(value, str):
            raise TypeError(f"{field} must be a string or None")

    def _validate_source_type(self, value: object) -> None:
        if not isinstance(value, str):
            raise TypeError("source_type must be a string")

        if value not in self.SOURCE_TYPES:
            raise ValueError(
                f"source_type must be one of {sorted(self.SOURCE_TYPES)}"
            )

    def _validate_status(self, value: object) -> None:
        if not isinstance(value, str):
            raise TypeError("status must be a string")

        if value not in self.STATUSES:
            raise ValueError(
                f"status must be one of {sorted(self.STATUSES)}"
            )