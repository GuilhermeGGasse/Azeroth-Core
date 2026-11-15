
import hashlib
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from urllib.parse import unquote, urlsplit

from app.database.models.source import Source
from app.database.models.source_revision import SourceRevision
from app.ingestion.collectors.page_collector import PageCollector
from app.ingestion.parsers.document_parser import DocumentParser
from app.ingestion.persistence.source_repository import SourceRepository
from app.ingestion.persistence.source_revision_repository import (
    SourceRevisionRepository,
)
from app.ingestion.pipeline import IngestionPipeline, IngestionResult


@dataclass(frozen=True, slots=True)
class WikiIngestionResult:
    source: Source
    revision: SourceRevision
    source_created: bool
    revision_created: bool
    pipeline_result: IngestionResult | None


class WikiIngestionService:
    WIKI_HOST = "warcraft.wiki.gg"
    WIKI_PATH_PREFIX = "/wiki/"
    CONTENT_FORMAT = "text/x-wiki"

    def __init__(
        self,
        page_collector: PageCollector,
        source_repository: SourceRepository,
        source_revision_repository: SourceRevisionRepository,
        document_parser: DocumentParser,
        ingestion_pipeline: IngestionPipeline,
    ) -> None:
        self._page_collector = page_collector
        self._source_repository = source_repository
        self._source_revision_repository = source_revision_repository
        self._document_parser = document_parser
        self._ingestion_pipeline = ingestion_pipeline

    async def ingest(
        self,
        identifier: str,
        force_reprocess: bool = False,
    ) -> WikiIngestionResult:
        """
        Ingest a Warcraft Wiki page identified by its title or URL.

        Transaction management is delegated to the caller.
        """

        title = self._resolve_title(identifier)

        page_response = await self._page_collector.collect_page(title)

        page = self._require_mapping(
            page_response.get("page"),
            "page",
        )

        latest_revision = self._require_mapping(
            page_response.get("revision"),
            "revision",
        )

        page_id = self._require_positive_integer(
            page.get("pageid"),
            "pageid",
        )

        wiki_revision_id = self._require_positive_integer(
            latest_revision.get("revid"),
            "revid",
        )

        if page.get("lastrevid") != wiki_revision_id:
            raise ValueError(
                "The page's lastrevid does not match its collected revision."
            )

        revision_response = await self._page_collector.collect_revision(
            wiki_revision_id
        )

        revision_page = self._require_mapping(
            revision_response.get("page"),
            "page",
        )

        revision = self._require_mapping(
            revision_response.get("revision"),
            "revision",
        )

        self._validate_revision_identity(
            expected_page_id=page_id,
            expected_revision_id=wiki_revision_id,
            revision_page=revision_page,
            revision=revision,
        )

        content = self._require_string(
            revision.get("content"),
            "content",
        )

        content_model = self._require_string(
            revision.get("contentmodel"),
            "contentmodel",
        )

        content_size = self._require_non_negative_integer(
            revision.get("size"),
            "size",
        )

        revision_timestamp = self._parse_timestamp(
            revision.get("timestamp")
        )

        parent_revision_id = self._normalize_parent_revision_id(
            revision.get("parentid")
        )

        content_hash = hashlib.sha256(
            content.encode("utf-8")
        ).hexdigest()

        collected_at = datetime.now(timezone.utc)

        source, source_created = self._source_repository.get_or_create(
            title=self._require_string(page.get("title"), "title"),
            source_type="wiki",
            source_key=f"warcraft-wiki:page:{page_id}",
            url=page.get("fullurl"),
            language=page.get("pagelanguage") or "en",
            status="pending",
            last_fetched_at=collected_at,
            metadata_={
                "namespace": page.get("ns"),
                "content_model": content_model,
            },
        )

        stored_revision, revision_created = (
            self._source_revision_repository.get_or_create(
                source_id=source.id,
                wiki_revision_id=wiki_revision_id,
                parent_revision_id=parent_revision_id,
                revision_timestamp=revision_timestamp,
                revision_user=revision.get("user"),
                comment=revision.get("comment"),
                content_size=content_size,
                wiki_sha1=revision.get("sha1"),
                content_hash=content_hash,
                content_model=content_model,
                content_format=self.CONTENT_FORMAT,
                content=content,
                metadata_={
                    "page_id": page_id,
                    "page_title": page.get("title"),
                    "namespace": page.get("ns"),
                },
            )
        )

        pipeline_result = None

        if revision_created or force_reprocess:
            document = self._document_parser.parse(
                content=stored_revision.content,
                content_model=stored_revision.content_model,
                content_format=stored_revision.content_format,
            )

            pipeline_result = await self._ingestion_pipeline.process(
                revision_id=stored_revision.id,
                document=document,
            )

        self._source_repository.update(
            source,
            title=page["title"],
            url=page.get("fullurl"),
            language=page.get("pagelanguage") or "en",
            status="completed",
            last_fetched_at=collected_at,
            metadata_={
                "namespace": page.get("ns"),
                "content_model": content_model,
            },
        )

        return WikiIngestionResult(
            source=source,
            revision=stored_revision,
            source_created=source_created,
            revision_created=revision_created,
            pipeline_result=pipeline_result,
        )

    @classmethod
    def _resolve_title(cls, identifier: str) -> str:
        """Resolve a page title or a Warcraft Wiki URL."""

        if not isinstance(identifier, str):
            raise TypeError("identifier must be a string.")

        identifier = identifier.strip()

        if not identifier:
            raise ValueError("identifier cannot be empty.")

        if "://" not in identifier and not identifier.startswith("//"):
            return cls._normalize_title(identifier)

        try:
            parsed = urlsplit(identifier)
            hostname = parsed.hostname
            port = parsed.port
        except ValueError as exc:
            raise ValueError("Invalid Wiki URL.") from exc

        if parsed.scheme.lower() not in {"http", "https"}:
            raise ValueError("Wiki URL must use HTTP or HTTPS.")

        if hostname is None or hostname.lower() != cls.WIKI_HOST:
            raise ValueError(
                f"URL host must be {cls.WIKI_HOST}."
            )

        if parsed.username is not None or parsed.password is not None:
            raise ValueError("Wiki URL cannot contain credentials.")

        expected_port = 443 if parsed.scheme.lower() == "https" else 80

        if port is not None and port != expected_port:
            raise ValueError("Unexpected port in Wiki URL.")

        if not parsed.path.startswith(cls.WIKI_PATH_PREFIX):
            raise ValueError(
                f"Wiki URL path must start with {cls.WIKI_PATH_PREFIX!r}."
            )

        raw_title = parsed.path[len(cls.WIKI_PATH_PREFIX):]
        decoded_title = unquote(raw_title)

        return cls._normalize_title(decoded_title)

    @staticmethod
    def _normalize_title(title: str) -> str:
        """Normalize a MediaWiki page title."""

        normalized = title.strip().replace("_", " ")

        if not normalized:
            raise ValueError("Wiki page title cannot be empty.")

        if any(ord(character) < 32 for character in normalized):
            raise ValueError("Wiki page title contains invalid characters.")

        return normalized

    @staticmethod
    def _require_mapping(
        data: Any,
        field_name: str,
    ) -> dict[str, Any]:
        if not isinstance(data, dict):
            raise TypeError(
                f"{field_name} must be a dictionary."
            )

        return data

    @staticmethod
    def _require_string(
        value: Any,
        field_name: str,
    ) -> str:
        if not isinstance(value, str):
            raise TypeError(
                f"{field_name} must be a string."
            )

        if not value.strip():
            raise ValueError(
                f"{field_name} cannot be empty."
            )

        return value

    @staticmethod
    def _require_positive_integer(
        value: Any,
        field_name: str,
    ) -> int:
        if (
            not isinstance(value, int)
            or isinstance(value, bool)
            or value <= 0
        ):
            raise ValueError(
                f"{field_name} must be a positive integer."
            )

        return value

    @staticmethod
    def _require_non_negative_integer(
        value: Any,
        field_name: str,
    ) -> int:
        if (
            not isinstance(value, int)
            or isinstance(value, bool)
            or value < 0
        ):
            raise ValueError(
                f"{field_name} must be a non-negative integer."
            )

        return value

    @classmethod
    def _parse_timestamp(cls, value: Any) -> datetime:
        """Parse a MediaWiki ISO 8601 timestamp."""

        timestamp = cls._require_string(value, "timestamp")

        try:
            parsed = datetime.fromisoformat(
                timestamp.replace("Z", "+00:00")
            )
        except ValueError as exc:
            raise ValueError(
                "Invalid revision timestamp."
            ) from exc

        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError(
                "Revision timestamp must be timezone-aware."
            )

        return parsed.astimezone(timezone.utc)

    @classmethod
    def _normalize_parent_revision_id(
        cls,
        value: Any,
    ) -> int | None:
        """Normalize MediaWiki's zero parent ID to None."""

        if value is None or value == 0:
            return None

        return cls._require_positive_integer(
            value,
            "parentid",
        )

    @classmethod
    def _validate_revision_identity(
        cls,
        *,
        expected_page_id: int,
        expected_revision_id: int,
        revision_page: dict[str, Any],
        revision: dict[str, Any],
    ) -> None:
        """Ensure the exact revision belongs to the collected page."""

        actual_page_id = cls._require_positive_integer(
            revision_page.get("pageid"),
            "revision pageid",
        )

        actual_revision_id = cls._require_positive_integer(
            revision.get("revid"),
            "revision revid",
        )

        if actual_page_id != expected_page_id:
            raise ValueError(
                "Collected revision belongs to a different Wiki page."
            )

        if actual_revision_id != expected_revision_id:
            raise ValueError(
                "Collected revision ID does not match the requested revision."
            )