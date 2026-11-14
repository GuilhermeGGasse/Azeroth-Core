
"""Orchestrates independent Wiki page ingestions in a batch."""

import asyncio
import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from sqlalchemy.orm import Session, sessionmaker

from app.ingestion.wiki_ingestion_service import (
    WikiIngestionResult,
    WikiIngestionService,
)


logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class BatchIngestionItemResult:
    """Outcome of ingesting one identifier."""

    identifier: str
    success: bool
    result: WikiIngestionResult | None
    error: str | None


@dataclass(frozen=True, slots=True)
class BatchIngestionResult:
    """Aggregated outcome of a batch ingestion."""

    total: int
    succeeded: int
    failed: int
    items: tuple[BatchIngestionItemResult, ...]


class BatchIngestionService:
    """Ingest pages with an independent SQLAlchemy session per item."""

    def __init__(
        self,
        session_factory: sessionmaker[Session],
        ingestion_service_factory: Callable[[Session], WikiIngestionService],
        max_concurrency: int = 1,
    ) -> None:
        if isinstance(max_concurrency, bool) or not isinstance(
            max_concurrency, int
        ):
            raise TypeError("max_concurrency must be an integer.")
        if max_concurrency < 1:
            raise ValueError("max_concurrency must be greater than zero.")
        if not callable(session_factory):
            raise TypeError("session_factory must be callable.")
        if not callable(ingestion_service_factory):
            raise TypeError("ingestion_service_factory must be callable.")

        self._session_factory = session_factory
        self._ingestion_service_factory = ingestion_service_factory
        self._max_concurrency = max_concurrency

    async def ingest(
        self,
        identifiers: Sequence[str],
    ) -> BatchIngestionResult:
        """Ingest unique identifiers, preserving their input order.

        Item failures are captured and do not stop the remaining items.
        Cancellation is allowed to propagate to the caller.
        """
        unique_identifiers = self._validate_and_deduplicate(identifiers)

        if not unique_identifiers:
            return BatchIngestionResult(0, 0, 0, ())

        semaphore = asyncio.Semaphore(self._max_concurrency)
        progress_lock = asyncio.Lock()

        completed = 0
        total = len(unique_identifiers)

        async def process(
            identifier: str,
        ) -> BatchIngestionItemResult:
            nonlocal completed

            async with semaphore:
                item = await self._ingest_one(identifier)

                async with progress_lock:
                    completed += 1

                    status = "SUCCESS" if item.success else "FAILED"

                    logger.info(
                        "Ingestion progress: %d/%d | [%s] %s",
                        completed,
                        total,
                        status,
                        identifier,
                    )

                return item

        items = tuple(
            await asyncio.gather(
                *(process(identifier) for identifier in unique_identifiers)
            )
        )

        succeeded = sum(item.success for item in items)

        return BatchIngestionResult(
            total=len(items),
            succeeded=succeeded,
            failed=len(items) - succeeded,
            items=items,
        )

    async def _ingest_one(
        self,
        identifier: str,
    ) -> BatchIngestionItemResult:
        try:
            # Session.__exit__ closes the session. The transaction context
            # commits on success and rolls back when ingestion raises.
            with self._session_factory() as session:
                with session.begin():
                    service = self._ingestion_service_factory(session)
                    result = await service.ingest(identifier)

            return BatchIngestionItemResult(
                identifier=identifier,
                success=True,
                result=result,
                error=None,
            )

        except Exception as exc:
            return BatchIngestionItemResult(
                identifier=identifier,
                success=False,
                result=None,
                error=f"{type(exc).__name__}: {exc}",
            )

    @staticmethod
    def _validate_and_deduplicate(
        identifiers: Sequence[str],
    ) -> tuple[str, ...]:
        if isinstance(identifiers, (str, bytes)) or not isinstance(
            identifiers, Sequence
        ):
            raise TypeError("identifiers must be a sequence of strings.")

        unique: list[str] = []
        seen: set[str] = set()

        for identifier in identifiers:
            if not isinstance(identifier, str):
                raise TypeError("every identifier must be a string.")

            cleaned = identifier.strip()
            key = BatchIngestionService._deduplication_key(cleaned)

            if key in seen:
                continue

            seen.add(key)
            unique.append(cleaned)

        return tuple(unique)

    @staticmethod
    def _deduplication_key(identifier: str) -> str:
        # MediaWiki treats underscores and spaces interchangeably in titles.
        if "://" not in identifier:
            identifier = identifier.replace("_", " ")

        return identifier.casefold()
