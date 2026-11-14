
from unittest.mock import AsyncMock, Mock

import pytest

from app.ingestion.collectors.wiki_client import (
    WikiClient,
    WikiResponseError,
)
from app.ingestion.discovery.category_collector import (
    CategoryCollector,
)


def member(page_id: int, namespace: int, title: str) -> dict:
    return {
        "pageid": page_id,
        "ns": namespace,
        "title": title,
    }


def response(items, continuation=None):
    return {
        "items": items,
        "continuation": continuation,
    }


@pytest.fixture
def wiki_client():
    client = Mock(spec=WikiClient)
    client.get_category_members = AsyncMock()
    return client


@pytest.fixture
def collector(wiki_client):
    return CategoryCollector(wiki_client), wiki_client


@pytest.mark.asyncio
async def test_collects_pages_recursively_and_deduplicates(collector):
    service, client = collector

    responses = {
        "Category:Planets": [
            response([
                member(1, 0, "Azeroth"),
                member(2, 14, "Category:Moons"),
                member(3, 0, "Argus"),
            ], {
                "continue": "||",
                "cmcontinue": "next-page",
            }),
            response([
                member(3, 0, "Argus"),
                member(4, 14, "Category:Worlds"),
            ]),
        ],
        "Category:Moons": [
            response([
                member(5, 0, "Draenor"),
                member(10, 14, "Category:Planets"),
            ]),
        ],
        "Category:Worlds": [
            response([
                member(1, 0, "Azeroth"),
            ]),
        ],
    }

    calls = {}

    async def get_members(
        category,
        limit,
        continuation,
        member_types,
    ):
        calls.setdefault(category, 0)
        index = calls[category]
        calls[category] += 1

        assert limit == 500
        assert member_types == ("page", "subcat")

        return responses[category][index]

    client.get_category_members.side_effect = get_members

    pages = await service.collect("Planets")

    assert [page.title for page in pages] == [
        "Azeroth",
        "Argus",
        "Draenor",
    ]

    assert len(pages) == 3
    assert calls == {
        "Category:Planets": 2,
        "Category:Moons": 1,
        "Category:Worlds": 1,
    }


@pytest.mark.asyncio
async def test_preserves_namespace_information(collector):
    service, client = collector

    client.get_category_members.return_value = response([
        member(1, 0, "Azeroth"),
        member(2, 10, "Template:Example"),
    ])

    pages = await service.collect("Planets")

    assert [(page.title, page.namespace) for page in pages] == [
        ("Azeroth", 0),
        ("Template:Example", 10),
    ]


@pytest.mark.asyncio
async def test_ignores_file_namespace(collector):
    service, client = collector

    client.get_category_members.return_value = response([
        member(1, 0, "Azeroth"),
        member(2, 6, "File:Planet.jpg"),
    ])

    pages = await service.collect("Planets")

    assert [page.title for page in pages] == ["Azeroth"]


@pytest.mark.asyncio
async def test_does_not_repeat_categories(collector):
    service, client = collector

    async def get_members(category, **kwargs):
        if category == "Category:Planets":
            return response([
                member(1, 14, "Category:Worlds"),
                member(2, 14, "Category:Worlds"),
            ])

        if category == "Category:Worlds":
            return response([
                member(3, 14, "Category:Planets"),
                member(4, 0, "Azeroth"),
            ])

        raise AssertionError(f"Unexpected category: {category}")

    client.get_category_members.side_effect = get_members

    pages = await service.collect("Planets")

    assert [page.title for page in pages] == ["Azeroth"]

    queried_categories = [
        call.kwargs["category"]
        for call in client.get_category_members.await_args_list
    ]

    assert queried_categories.count("Category:Planets") == 1
    assert queried_categories.count("Category:Worlds") == 1


@pytest.mark.asyncio
async def test_rejects_repeated_continuation_token(collector):
    service, client = collector

    token = {
        "continue": "||",
        "cmcontinue": "repeated",
    }

    client.get_category_members.side_effect = [
        response([], token),
        response([], token),
    ]

    with pytest.raises(
        WikiResponseError,
        match="repeated category continuation",
    ):
        await service.collect("Planets")


@pytest.mark.asyncio
async def test_rejects_invalid_category_member(collector):
    service, client = collector

    client.get_category_members.return_value = response([
        {"pageid": 1, "ns": 0},
    ])

    with pytest.raises(WikiResponseError, match="invalid title"):
        await service.collect("Planets")


@pytest.mark.asyncio
async def test_empty_category_returns_empty_tuple(collector):
    service, client = collector

    client.get_category_members.return_value = response([])

    pages = await service.collect("Planets")

    assert pages == ()


@pytest.mark.asyncio
async def test_normalizes_category_input(collector):
    service, client = collector

    client.get_category_members.return_value = response([])

    await service.collect("  Planets  ")

    client.get_category_members.assert_awaited_once()

    assert (
        client.get_category_members.await_args.kwargs["category"]
        == "Category:Planets"
    )


@pytest.mark.asyncio
async def test_rejects_empty_category(collector):
    service, client = collector

    with pytest.raises(ValueError, match="cannot be empty"):
        await service.collect("   ")

    client.get_category_members.assert_not_awaited()


def test_rejects_invalid_page_limit(wiki_client):
    with pytest.raises(ValueError):
        CategoryCollector(wiki_client, page_limit=501)
