"""Orchestrates discovery and batch ingestion for a Wiki category."""

from dataclasses import dataclass

from app.ingestion.batch.batch_ingestion_service import (
    BatchIngestionResult,
    BatchIngestionService,
)
from app.ingestion.discovery.category_collector import (
    CategoryCollector,
    CategoryPage,
)


@dataclass(frozen=True, slots=True)
class CategoryIngestionResult:
    """Discovery and ingestion outcome for one category."""

    category: str
    discovered_pages: tuple[CategoryPage, ...]
    batch_result: BatchIngestionResult


class CategoryIngestionService:
    """
    Coordinates category discovery and batch page ingestion.

    Discovery errors are propagated. Individual page ingestion errors are
    represented by BatchIngestionResult and do not stop the batch.
    """

    def __init__(
        self,
        category_collector: CategoryCollector,
        batch_ingestion_service: BatchIngestionService,
    ) -> None:
        if not callable(getattr(category_collector, "collect", None)):
            raise TypeError("category_collector must provide collect().")

        if not callable(getattr(batch_ingestion_service, "ingest", None)):
            raise TypeError("batch_ingestion_service must provide ingest().")

        self._category_collector = category_collector
        self._batch_ingestion_service = batch_ingestion_service

    async def ingest(self, category: str) -> CategoryIngestionResult:
        """
        Discover all pages belonging to category and ingest their titles.

        The collector owns recursive category traversal and page
        deduplication. The batch service owns page-level deduplication,
        transaction isolation, concurrency, and individual failure handling.
        """
        normalized_category = self._validate_category(category)

        discovered_pages = await self._category_collector.collect(
            normalized_category
        )

        pages = tuple(discovered_pages)
        identifiers = tuple(page.title for page in pages)

        batch_result = await self._batch_ingestion_service.ingest(
            identifiers
        )

        return CategoryIngestionResult(
            category=normalized_category,
            discovered_pages=pages,
            batch_result=batch_result,
        )

    @staticmethod
    def _validate_category(category: str) -> str:
        if not isinstance(category, str):
            raise TypeError("category must be a string.")

        normalized = category.strip()

        if not normalized:
            raise ValueError("category cannot be empty.")

        if any(ord(character) < 32 for character in normalized):
            raise ValueError("category contains invalid characters.")

        return normalized
