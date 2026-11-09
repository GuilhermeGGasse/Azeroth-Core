
import pytest

from app.ingestion.collectors.wiki_client import (
    WikiClient,
    WikiResponseError,
)

@pytest.mark.asyncio
async def test_wiki_client_lifecycle():
    async with WikiClient() as client:
        assert client.is_closed is False

    assert client.is_closed is True


@pytest.mark.asyncio
async def test_wiki_client_siteinfo_request():
    async with WikiClient() as client:
        response = await client.get_site_info()

    assert "general" in response
    assert response["general"]["sitename"] == "Warcraft Wiki"
@pytest.mark.asyncio
async def test_wiki_client_category_members_request():
    async with WikiClient() as client:
        response = await client.get_category_members(
            category="Category:Characters",
            limit=10,
        )

    assert len(response["items"]) > 0
    assert "pageid" in response["items"][0]
    assert "ns" in response["items"][0]
    assert "title" in response["items"][0]

@pytest.mark.asyncio
async def test_wiki_client_category_members_continuation():
    async with WikiClient() as client:
        first_response = await client.get_category_members(
            category="Category:Characters",
            limit=10,
        )

        continuation = first_response["continuation"]

        assert continuation is not None

        second_response = await client.get_category_members(
            category="Category:Characters",
            limit=10,
            continuation=continuation,
        )

    assert len(second_response["items"]) > 0
    assert (
        first_response["items"][0]["pageid"]
        != second_response["items"][0]["pageid"]
    )

@pytest.mark.asyncio
async def test_wiki_client_page_request():
    async with WikiClient() as client:
        response = await client.get_page("Arthas Menethil")

    page = response["page"]
    revision = response["revision"]

    assert page["title"] == "Arthas Menethil"
    assert page["pageid"] == 148394
    assert page["contentmodel"] == "wikitext"
    assert page["fullurl"].startswith("https://warcraft.wiki.gg/")

    assert revision["revid"] > 0
    assert revision["timestamp"]
    assert len(revision["content"]) > 0
@pytest.mark.asyncio
async def test_wiki_client_page_not_found():
    async with WikiClient() as client:
        with pytest.raises(WikiResponseError):
            await client.get_page(
                "AzerothCorePageThatDoesNotExist123456"
            )

@pytest.mark.asyncio
async def test_wiki_client_page_links_request():
    async with WikiClient() as client:
        response = await client.get_page_links(
            title="Arthas Menethil",
            limit=10,
        )

    assert len(response["items"]) > 0
    assert "ns" in response["items"][0]
    assert "title" in response["items"][0]
@pytest.mark.asyncio
async def test_wiki_client_page_links_continuation():
    async with WikiClient() as client:
        first_response = await client.get_page_links(
            title="Arthas Menethil",
            limit=10,
        )

        continuation = first_response["continuation"]

        assert continuation is not None

        second_response = await client.get_page_links(
            title="Arthas Menethil",
            limit=10,
            continuation=continuation,
        )

    assert len(second_response["items"]) > 0
    assert (
        first_response["items"][0]["title"]
        != second_response["items"][0]["title"]
    )

    @pytest.mark.asyncio
    async def test_wiki_client_page_links_not_found():
        async with WikiClient() as client:
            with pytest.raises(WikiResponseError):
                await client.get_page_links(
                    title="AzerothCorePageThatDoesNotExist123456"
                )

@pytest.mark.asyncio
async def test_wiki_client_page_categories_request():
    async with WikiClient() as client:
        response = await client.get_page_categories(
            title="Arthas Menethil",
            limit=10,
        )
        
    assert len(response["items"]) > 0
    assert "ns" in response["items"][0]
    assert "title" in response["items"][0]
    assert response["items"][0]["ns"] == 14
    
@pytest.mark.asyncio
async def test_wiki_client_page_categories_continuation():
    async with WikiClient() as client:
        first_response = await client.get_page_categories(
            title="Arthas Menethil",
            limit=10,
        )

        continuation = first_response["continuation"]

        assert continuation is not None

        second_response = await client.get_page_categories(
            title="Arthas Menethil",
            limit=10,
            continuation=continuation,
        )

    assert len(second_response["items"]) > 0
    assert (
        first_response["items"][0]["title"]
        != second_response["items"][0]["title"]
    )

@pytest.mark.asyncio
async def test_wiki_client_page_categories_not_found():
    async with WikiClient() as client:
        with pytest.raises(WikiResponseError):
            await client.get_page_categories(
                title="AzerothCorePageThatDoesNotExist123456"
            )
