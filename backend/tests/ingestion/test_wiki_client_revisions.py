from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from app.ingestion.collectors.wiki_client import (
    WikiClient,
    WikiResponseError,
)


async def make_client(response_data, captured_params=None):
    def handler(request: httpx.Request) -> httpx.Response:
        if captured_params is not None:
            captured_params.update(
                {key: values[0] for key, values in parse_qs(urlparse(str(request.url)).query).items()}
            )
        return httpx.Response(200, json=response_data)

    client = WikiClient()
    await client.aclose()
    client._client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return client


@pytest.mark.asyncio
async def test_get_page_revisions_returns_metadata_and_continuation():
    payload = {
        "continue": {"rvcontinue": "token", "continue": "||"},
        "query": {
            "pages": [{
                "pageid": 148394,
                "ns": 0,
                "title": "Arthas Menethil",
                "revisions": [{
                    "revid": 6957134,
                    "parentid": 6918564,
                    "timestamp": "2026-11-01T17:10:54Z",
                    "user": "PeterWind",
                    "comment": "",
                    "size": 107092,
                    "sha1": "abc123",
                    "contentmodel": "wikitext",
                }],
            }]
        },
    }
    params = {}
    client = await make_client(payload, params)

    try:
        result = await client.get_page_revisions("Arthas Menethil", limit=2)
    finally:
        await client.aclose()

    assert result["items"] == payload["query"]["pages"][0]["revisions"]
    assert result["continuation"] == payload["continue"]
    assert params["rvprop"] == "ids|timestamp|user|comment|size|sha1|contentmodel"
    assert params["rvslots"] == "main"
    assert params["rvlimit"] == "2"


@pytest.mark.asyncio
async def test_get_page_revisions_passes_continuation():
    payload = {"query": {"pages": [{"revisions": []}]}}
    params = {}
    client = await make_client(payload, params)
    continuation = {"rvcontinue": "opaque-token", "continue": "||"}

    try:
        await client.get_page_revisions("Arthas Menethil", continuation=continuation)
    finally:
        await client.aclose()

    assert params["rvcontinue"] == "opaque-token"
    assert params["continue"] == "||"


@pytest.mark.asyncio
async def test_get_page_revisions_rejects_limit_above_50():
    client = WikiClient()
    try:
        with pytest.raises(ValueError, match="between 1 and 50"):
            await client.get_page_revisions("Arthas Menethil", limit=51)
    finally:
        await client.aclose()


@pytest.mark.asyncio
async def test_get_revision_returns_exact_revision_and_content():
    payload = {
        "query": {
            "pages": [{
                "pageid": 148394,
                "ns": 0,
                "title": "Arthas Menethil",
                "revisions": [{
                    "revid": 6918564,
                    "parentid": 6878574,
                    "timestamp": "2026-10-16T12:14:56Z",
                    "user": "Terradon",
                    "comment": "",
                    "size": 107083,
                    "sha1": "def456",
                    "slots": {
                        "main": {
                            "contentmodel": "wikitext",
                            "content": "== Biography ==\nExample Wikitext",
                        }
                    },
                }],
            }]
        }
    }
    params = {}
    client = await make_client(payload, params)

    try:
        result = await client.get_revision(6918564)
    finally:
        await client.aclose()

    assert result["page"] == {
        "pageid": 148394,
        "ns": 0,
        "title": "Arthas Menethil",
    }
    assert result["revision"]["revid"] == 6918564
    assert result["revision"]["parentid"] == 6878574
    assert result["revision"]["contentmodel"] == "wikitext"
    assert result["revision"]["content"] == "== Biography ==\nExample Wikitext"
    assert params["revids"] == "6918564"
    assert params["rvslots"] == "main"


@pytest.mark.asyncio
async def test_get_revision_raises_when_revision_is_not_found():
    payload = {"query": {"pages": [{"pageid": 148394, "ns": 0, "title": "Arthas Menethil", "revisions": []}]}}
    client = await make_client(payload)

    try:
        with pytest.raises(WikiResponseError, match="revision not found: 123"):
            await client.get_revision(123)
    finally:
        await client.aclose()
