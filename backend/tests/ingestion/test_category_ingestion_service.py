from unittest.mock import AsyncMock, Mock

import pytest

from app.ingestion.batch.batch_ingestion_service import (
    BatchIngestionResult,
    BatchIngestionService,
)
from app.ingestion.category.category_ingestion_service import (
    CategoryIngestionService,
    CategoryIngestionResult,
)
from app.ingestion.discovery.category_collector import (
    CategoryCollector,
    CategoryPage,
)


def make_pages():
    return (
        CategoryPage(page_id=101, namespace=0, title="Azeroth"),
        CategoryPage(page_id=102, namespace=0, title="Kalimdor"),
        CategoryPage(page_id=103, namespace=0, title="Eastern Kingdoms"),
    )


def make_batch_result(total=3, succeeded=3, failed=0):
    return BatchIngestionResult(
        total=total,
        succeeded=succeeded,
        failed=failed,
        items=(),
    )


@pytest.fixture
def dependencies():
    category_collector = Mock(spec=CategoryCollector)
    category_collector.collect = AsyncMock(return_value=make_pages())

    batch_service = Mock(spec=BatchIngestionService)
    batch_service.ingest = AsyncMock(return_value=make_batch_result())

    service = CategoryIngestionService(
        category_collector=category_collector,
        batch_ingestion_service=batch_service,
    )

    return service, category_collector, batch_service


@pytest.mark.asyncio
async def test_ingest_discovers_category_and_ingests_page_titles(dependencies):
    service, collector, batch_service = dependencies

    result = await service.ingest("World")

    collector.collect.assert_awaited_once_with("World")
    batch_service.ingest.assert_awaited_once_with(
        ("Azeroth", "Kalimdor", "Eastern Kingdoms")
    )

    assert isinstance(result, CategoryIngestionResult)
    assert result.category == "World"
    assert result.discovered_pages == make_pages()
    assert result.batch_result.total == 3
    assert result.batch_result.succeeded == 3
    assert result.batch_result.failed == 0


@pytest.mark.asyncio
async def test_ingest_trims_category_before_discovery(dependencies):
    service, collector, _ = dependencies

    result = await service.ingest("  World  ")

    collector.collect.assert_awaited_once_with("World")
    assert result.category == "World"


@pytest.mark.asyncio
async def test_empty_category_discovery_returns_empty_batch_result():
    collector = Mock(spec=CategoryCollector)
    collector.collect = AsyncMock(return_value=())

    batch_result = make_batch_result(total=0, succeeded=0, failed=0)
    batch_service = Mock(spec=BatchIngestionService)
    batch_service.ingest = AsyncMock(return_value=batch_result)

    service = CategoryIngestionService(collector, batch_service)

    result = await service.ingest("Empty category")

    collector.collect.assert_awaited_once_with("Empty category")
    batch_service.ingest.assert_awaited_once_with(())
    assert result.discovered_pages == ()
    assert result.batch_result is batch_result
    assert result.batch_result.total == 0


@pytest.mark.asyncio
async def test_discovered_pages_are_preserved_in_result(dependencies):
    service, collector, _ = dependencies
    pages = (
        CategoryPage(page_id=201, namespace=0, title="Page A"),
        CategoryPage(page_id=202, namespace=6, title="File:Example.jpg"),
        CategoryPage(page_id=203, namespace=14, title="Category:Nested"),
    )
    collector.collect.return_value = pages

    result = await service.ingest("Mixed")

    assert result.discovered_pages == pages


@pytest.mark.asyncio
async def test_batch_result_is_preserved_without_modification(dependencies):
    service, _, batch_service = dependencies
    expected = make_batch_result(total=3, succeeded=1, failed=2)
    batch_service.ingest.return_value = expected

    result = await service.ingest("World")

    assert result.batch_result is expected
    assert result.batch_result.succeeded == 1
    assert result.batch_result.failed == 2


@pytest.mark.asyncio
async def test_discovery_exception_is_propagated_and_batch_is_not_called(
    dependencies,
):
    service, collector, batch_service = dependencies
    collector.collect.side_effect = RuntimeError("Wiki API unavailable")

    with pytest.raises(RuntimeError, match="Wiki API unavailable"):
        await service.ingest("World")

    batch_service.ingest.assert_not_awaited()


@pytest.mark.asyncio
async def test_batch_failure_summary_is_returned_normally(dependencies):
    service, _, batch_service = dependencies
    batch_result = make_batch_result(total=2, succeeded=1, failed=1)
    batch_service.ingest.return_value = batch_result

    result = await service.ingest("World")

    assert result.batch_result.failed == 1
    assert result.batch_result.succeeded == 1


@pytest.mark.parametrize("category", ["", "   "])
@pytest.mark.asyncio
async def test_rejects_empty_category_before_discovery(dependencies, category):
    service, collector, batch_service = dependencies

    with pytest.raises(ValueError, match="cannot be empty"):
        await service.ingest(category)

    collector.collect.assert_not_awaited()
    batch_service.ingest.assert_not_awaited()


@pytest.mark.parametrize("category", [None, 123, b"World"])
@pytest.mark.asyncio
async def test_rejects_non_string_category_before_discovery(
    dependencies,
    category,
):
    service, collector, batch_service = dependencies

    with pytest.raises(TypeError, match="must be a string"):
        await service.ingest(category)

    collector.collect.assert_not_awaited()
    batch_service.ingest.assert_not_awaited()


@pytest.mark.asyncio
async def test_rejects_category_with_control_characters(dependencies):
    service, collector, batch_service = dependencies

    with pytest.raises(ValueError, match="invalid characters"):
        await service.ingest("World\nCategory")

    collector.collect.assert_not_awaited()
    batch_service.ingest.assert_not_awaited()


def test_constructor_rejects_collector_without_collect_method():
    batch_service = Mock(spec=BatchIngestionService)

    with pytest.raises(TypeError, match="collect"):
        CategoryIngestionService(
            category_collector=object(),
            batch_ingestion_service=batch_service,
        )


def test_constructor_rejects_batch_service_without_ingest_method():
    collector = Mock(spec=CategoryCollector)

    with pytest.raises(TypeError, match="ingest"):
        CategoryIngestionService(
            category_collector=collector,
            batch_ingestion_service=object(),
        )
