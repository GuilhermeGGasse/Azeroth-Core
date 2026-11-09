from typing import Any

from app.ingestion.collectors.wiki_client import WikiClient


class PageCollector:
    """
    Coordinates the collection of a single Warcraft Wiki page or revision.
    """

    def __init__(self, wiki_client: WikiClient) -> None:
        self._wiki_client = wiki_client

    async def collect_page(self, title: str) -> dict[str, Any]:
        """
        Collect page metadata and the latest revision content.

        The returned structure is the same structure provided by WikiClient.
        """
        return await self._wiki_client.get_page(title)

    async def collect_page_revisions(
        self,
        title: str,
        limit: int = 50,
        continuation: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Collect revision metadata for a page.

        Pagination is controlled by the caller through the continuation token.
        """
        return await self._wiki_client.get_page_revisions(
            title=title,
            limit=limit,
            continuation=continuation,
        )

    async def collect_revision(self, revid: int) -> dict[str, Any]:
        """
        Collect the metadata and Wikitext content of a specific revision.
        """
        return await self._wiki_client.get_revision(revid)