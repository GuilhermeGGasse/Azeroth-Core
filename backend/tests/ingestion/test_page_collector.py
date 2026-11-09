from unittest.mock import AsyncMock

import pytest

from app.ingestion.collectors.page_collector import PageCollector
from app.ingestion.collectors.wiki_client import WikiClient, WikiClientError


@pytest.mark.asyncio
async def test_page_collector_returns_collected_page():
    expected_data = {
        "page": {
            "pageid": 148394,
            "ns": 0,
            "title": "Arthas Menethil",
            "contentmodel": "wikitext",
            "pagelanguage": "en",
            "touched": "2026-11-01T17:10:54Z",
            "lastrevid": 6957134,
            "length": 107092,
            "fullurl": "https://warcraft.wiki.gg/wiki/Arthas_Menethil",
        },
        "revision": {
            "revid": 6957134,
            "parentid": 6918564,
            "timestamp": "2026-11-01T17:10:54Z",
            "content": "Example Wikitext content.",
        },
    }

    wiki_client = AsyncMock(spec=WikiClient)
    wiki_client.get_page.return_value = expected_data

    collector = PageCollector(wiki_client)

    result = await collector.collect_page("Arthas Menethil")

    wiki_client.get_page.assert_awaited_once_with("Arthas Menethil")
    assert result == expected_data
    assert result is expected_data


@pytest.mark.asyncio
async def test_page_collector_passes_title_to_wiki_client():
    wiki_client = AsyncMock(spec=WikiClient)
    wiki_client.get_page.return_value = {
        "page": {"title": "Thrall"},
        "revision": {"content": "Example Wikitext"},
    }

    collector = PageCollector(wiki_client)

    await collector.collect_page("Thrall")

    wiki_client.get_page.assert_awaited_once_with("Thrall")


@pytest.mark.asyncio
async def test_page_collector_propagates_wiki_client_error():
    wiki_client = AsyncMock(spec=WikiClient)
    wiki_client.get_page.side_effect = WikiClientError("Wiki request failed")

    collector = PageCollector(wiki_client)

    with pytest.raises(WikiClientError, match="Wiki request failed"):
        await collector.collect_page("Arthas Menethil")

    wiki_client.get_page.assert_awaited_once_with("Arthas Menethil")


@pytest.mark.asyncio
async def test_page_collector_returns_page_revisions_and_continuation():
    expected_data = {
        "items": [
            {
                "revid": 6957134,
                "parentid": 6918564,
                "timestamp": "2026-11-01T17:10:54Z",
                "user": "PeterWind",
                "comment": "",
                "size": 107092,
                "sha1": "5a42d4e0a8d7de225208af68545ba57545b69f90",
                "contentmodel": "wikitext",
            }
        ],
        "continuation": {
            "rvcontinue": "20261016121456|6918564",
            "continue": "||",
        },
    }
    wiki_client = AsyncMock(spec=WikiClient)
    wiki_client.get_page_revisions.return_value = expected_data
    collector = PageCollector(wiki_client)

    result = await collector.collect_page_revisions("Arthas Menethil")

    wiki_client.get_page_revisions.assert_awaited_once_with(
        title="Arthas Menethil",
        limit=50,
        continuation=None,
    )
    assert result == expected_data
    assert result is expected_data


@pytest.mark.asyncio
async def test_page_collector_passes_revision_pagination_parameters():
    continuation = {
        "rvcontinue": "20260918213906|6878574",
        "continue": "||",
    }
    wiki_client = AsyncMock(spec=WikiClient)
    wiki_client.get_page_revisions.return_value = {
        "items": [],
        "continuation": None,
    }
    collector = PageCollector(wiki_client)

    await collector.collect_page_revisions(
        title="Arthas Menethil",
        limit=2,
        continuation=continuation,
    )

    wiki_client.get_page_revisions.assert_awaited_once_with(
        title="Arthas Menethil",
        limit=2,
        continuation=continuation,
    )


@pytest.mark.asyncio
async def test_page_collector_returns_specific_revision():
    expected_data = {
        "page": {
            "pageid": 148394,
            "ns": 0,
            "title": "Arthas Menethil",
        },
        "revision": {
            "revid": 6918564,
            "parentid": 6878574,
            "timestamp": "2026-10-16T12:14:56Z",
            "user": "Terradon",
            "comment": "",
            "size": 107083,
            "sha1": "76e5b2232fdec9b035fc168cb073aa21d9453808",
            "contentmodel": "wikitext",
            "content": "Historical Wikitext content.",
        },
    }
    wiki_client = AsyncMock(spec=WikiClient)
    wiki_client.get_revision.return_value = expected_data
    collector = PageCollector(wiki_client)

    result = await collector.collect_revision(6918564)

    wiki_client.get_revision.assert_awaited_once_with(6918564)
    assert result == expected_data
    assert result is expected_data


@pytest.mark.asyncio
async def test_page_collector_propagates_revision_collection_error():
    wiki_client = AsyncMock(spec=WikiClient)
    wiki_client.get_revision.side_effect = WikiClientError("Revision request failed")
    collector = PageCollector(wiki_client)

    with pytest.raises(WikiClientError, match="Revision request failed"):
        await collector.collect_revision(6918564)

    wiki_client.get_revision.assert_awaited_once_with(6918564)


@pytest.mark.asyncio
async def test_page_collector_propagates_page_revisions_collection_error():
    wiki_client = AsyncMock(spec=WikiClient)
    wiki_client.get_page_revisions.side_effect = WikiClientError(
        "Revision history request failed"
    )
    collector = PageCollector(wiki_client)

    with pytest.raises(WikiClientError, match="Revision history request failed"):
        await collector.collect_page_revisions("Arthas Menethil")

    wiki_client.get_page_revisions.assert_awaited_once_with(
        title="Arthas Menethil",
        limit=50,
        continuation=None,
    )
