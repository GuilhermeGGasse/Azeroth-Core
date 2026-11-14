
import asyncio
import logging
import random
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any

import httpx

from app.core.config import settings


logger = logging.getLogger(__name__)


class WikiClientError(Exception):
    """Base exception for WikiClient errors."""


class WikiAPIError(WikiClientError):
    """Error returned by the MediaWiki API."""


class WikiResponseError(WikiClientError):
    """Unexpected or invalid response from MediaWiki."""


class WikiClient:
    RETRYABLE_STATUS_CODES = {
        429,
        500,
        502,
        503,
        504,
    }

    def __init__(self) -> None:
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(
                connect=settings.WIKI_CONNECT_TIMEOUT,
                read=settings.WIKI_TIMEOUT,
                write=settings.WIKI_WRITE_TIMEOUT,
                pool=settings.WIKI_POOL_TIMEOUT,
            ),
            headers={
                "User-Agent": settings.WIKI_USER_AGENT,
                "Accept": "application/json",
            },
        )

    async def __aenter__(self) -> "WikiClient":
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: Any,
    ) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        await self._client.aclose()

    @property
    def is_closed(self) -> bool:
        return self._client.is_closed

    async def get_site_info(self) -> dict[str, Any]:
        """
        Retrieve general information about the MediaWiki installation.
        """
        params = {
            "action": "query",
            "meta": "siteinfo",
            "siprop": "general",
            "format": "json",
            "formatversion": "2",
        }

        response = await self._request(params)

        try:
            query = response["query"]

            if not isinstance(query, dict):
                raise TypeError("The query field is not an object.")

            return query

        except (KeyError, TypeError) as exc:
            raise WikiResponseError(
                "MediaWiki response is missing site information."
            ) from exc

    async def get_category_members(
        self,
        category: str,
        limit: int = 100,
        continuation: dict[str, Any] | None = None,
        member_types: tuple[str, ...] | None = None,
    ) -> dict[str, Any]:
        """
        Retrieve members of a MediaWiki category.
        """
        params = {
            "action": "query",
            "list": "categorymembers",
            "cmtitle": category,
            "cmlimit": limit,
            "format": "json",
            "formatversion": "2",
        }

        if member_types is not None:
            allowed_types = {"page", "subcat", "file"}

            if (
                not isinstance(member_types, tuple)
                or not member_types
                or any(
                    member_type not in allowed_types
                    for member_type in member_types
                )
                or len(set(member_types)) != len(member_types)
            ):
                raise ValueError(
                    "member_types must contain unique valid values: "
                    "page, subcat, file."
                )

            params["cmtype"] = "|".join(member_types)

        if continuation:
            params.update(continuation)

        response = await self._request(params)

        try:
            items = response["query"]["categorymembers"]

            if not isinstance(items, list):
                raise TypeError("Category members are not a list.")

        except (KeyError, TypeError) as exc:
            raise WikiResponseError(
                "MediaWiki response is missing category members."
            ) from exc

        return {
            "items": items,
            "continuation": response.get("continue"),
        }

    async def get_page(self, title: str) -> dict[str, Any]:
        """
        Retrieve page metadata and its latest Wikitext revision.
        """
        params = {
            "action": "query",
            "prop": "info|revisions",
            "titles": title,
            "rvprop": "ids|timestamp|content",
            "rvslots": "main",
            "rvlimit": 1,
            "inprop": "url",
            "format": "json",
            "formatversion": "2",
        }

        response = await self._request(params)

        try:
            pages = response["query"]["pages"]
            page = pages[0]

            if not isinstance(page, dict):
                raise TypeError("Page data is not an object.")

            if "missing" in page:
                raise WikiResponseError(f"Wiki page not found: {title}")

            revision = page["revisions"][0]

            return {
                "page": {
                    "pageid": page["pageid"],
                    "ns": page["ns"],
                    "title": page["title"],
                    "contentmodel": page["contentmodel"],
                    "pagelanguage": page["pagelanguage"],
                    "touched": page["touched"],
                    "lastrevid": page["lastrevid"],
                    "length": page["length"],
                    "fullurl": page["fullurl"],
                },
                "revision": {
                    "revid": revision["revid"],
                    "parentid": revision["parentid"],
                    "timestamp": revision["timestamp"],
                    "content": revision["slots"]["main"]["content"],
                },
            }

        except WikiResponseError:
            raise
        except (KeyError, IndexError, TypeError) as exc:
            raise WikiResponseError(
                "MediaWiki response is missing page information."
            ) from exc

    async def get_page_revisions(
        self,
        title: str,
        limit: int = 50,
        continuation: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Retrieve revision metadata for a page, without revision content.

        Pagination is controlled by the caller through the continuation token.
        """
        if not 1 <= limit <= 50:
            raise ValueError("Revision limit must be between 1 and 50.")

        params = {
            "action": "query",
            "prop": "revisions",
            "titles": title,
            "rvlimit": limit,
            "rvprop": "ids|timestamp|user|comment|size|sha1|contentmodel",
            "rvslots": "main",
            "format": "json",
            "formatversion": "2",
        }

        if continuation:
            params.update(continuation)

        response = await self._request(params)

        try:
            pages = response["query"]["pages"]
            page = pages[0]

            if not isinstance(page, dict):
                raise TypeError("Page data is not an object.")

            if "missing" in page:
                raise WikiResponseError(f"Wiki page not found: {title}")

            items = page.get("revisions", [])

            if not isinstance(items, list):
                raise TypeError("Page revisions are not a list.")

        except WikiResponseError:
            raise
        except (KeyError, IndexError, TypeError) as exc:
            raise WikiResponseError(
                "MediaWiki response is missing page revisions."
            ) from exc

        return {
            "items": items,
            "continuation": response.get("continue"),
        }

    async def get_revision(self, revid: int) -> dict[str, Any]:
        """
        Retrieve metadata and Wikitext content for one exact revision ID.
        """
        params = {
            "action": "query",
            "prop": "revisions",
            "revids": revid,
            "rvprop": "ids|timestamp|user|comment|size|sha1|contentmodel|content",
            "rvslots": "main",
            "format": "json",
            "formatversion": "2",
        }

        response = await self._request(params)

        try:
            pages = response["query"]["pages"]
            page = pages[0]

            if not isinstance(page, dict):
                raise TypeError("Page data is not an object.")

            revisions = page.get("revisions", [])

            if not revisions:
                raise WikiResponseError(f"Wiki revision not found: {revid}")

            revision = revisions[0]

            if not isinstance(revision, dict):
                raise TypeError("Revision data is not an object.")

            main_slot = revision["slots"]["main"]

            if not isinstance(main_slot, dict) or "content" not in main_slot:
                raise TypeError("Revision content is missing.")

            return {
                "page": {
                    "pageid": page["pageid"],
                    "ns": page["ns"],
                    "title": page["title"],
                },
                "revision": {
                    "revid": revision["revid"],
                    "parentid": revision.get("parentid"),
                    "timestamp": revision["timestamp"],
                    "user": revision.get("user"),
                    "comment": revision.get("comment"),
                    "size": revision.get("size"),
                    "sha1": revision.get("sha1"),
                    "contentmodel": main_slot.get("contentmodel"),
                    "content": main_slot["content"],
                },
            }

        except WikiResponseError:
            raise
        except (KeyError, IndexError, TypeError) as exc:
            raise WikiResponseError(
                "MediaWiki response is missing revision information."
            ) from exc

    async def get_page_links(
        self,
        title: str,
        limit: int = 100,
        continuation: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Retrieve internal links from a MediaWiki page.
        """
        params = {
            "action": "query",
            "prop": "links",
            "titles": title,
            "pllimit": limit,
            "format": "json",
            "formatversion": "2",
        }

        if continuation:
            params.update(continuation)

        response = await self._request(params)

        try:
            page = response["query"]["pages"][0]

            if not isinstance(page, dict):
                raise TypeError("Page data is not an object.")

            if "missing" in page:
                raise WikiResponseError(f"Wiki page not found: {title}")

            items = page.get("links", [])

            if not isinstance(items, list):
                raise TypeError("Page links are not a list.")

        except WikiResponseError:
            raise
        except (KeyError, IndexError, TypeError) as exc:
            raise WikiResponseError(
                "MediaWiki response is missing page links."
            ) from exc

        return {
            "items": items,
            "continuation": response.get("continue"),
        }

    async def get_page_categories(
        self,
        title: str,
        limit: int = 100,
        continuation: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Retrieve categories associated with a MediaWiki page.
        """
        params = {
            "action": "query",
            "prop": "categories",
            "titles": title,
            "cllimit": limit,
            "format": "json",
            "formatversion": "2",
        }

        if continuation:
            params.update(continuation)

        response = await self._request(params)

        try:
            page = response["query"]["pages"][0]

            if not isinstance(page, dict):
                raise TypeError("Page data is not an object.")

            if "missing" in page:
                raise WikiResponseError(f"Wiki page not found: {title}")

            items = page.get("categories", [])

            if not isinstance(items, list):
                raise TypeError("Page categories are not a list.")

        except WikiResponseError:
            raise
        except (KeyError, IndexError, TypeError) as exc:
            raise WikiResponseError(
                "MediaWiki response is missing page categories."
            ) from exc

        return {
            "items": items,
            "continuation": response.get("continue"),
        }

    async def _request(self, params: dict[str, Any]) -> dict[str, Any]:
        """
        Send a request to the MediaWiki API with retry handling.
        """
        max_retries = settings.WIKI_MAX_RETRIES

        for attempt in range(max_retries + 1):
            try:
                response = await self._client.get(
                    settings.WIKI_API_URL,
                    params=params,
                )

                if response.status_code in self.RETRYABLE_STATUS_CODES:
                    if attempt >= max_retries:
                        response.raise_for_status()

                    delay = (
                        self._get_retry_after(response)
                        if response.status_code in {429, 503}
                        else None
                    )

                    if delay is None:
                        delay = self._get_retry_delay(attempt)
                    else:
                        delay = min(
                            delay,
                            settings.WIKI_RETRY_MAX_DELAY,
                        )

                    logger.warning(
                        "MediaWiki HTTP %s. Retry %d/%d in %.1f seconds.",
                        response.status_code,
                        attempt + 1,
                        max_retries,
                        delay,
                    )

                    await asyncio.sleep(delay)
                    continue

                response.raise_for_status()

                try:
                    data = response.json()
                except ValueError as exc:
                    raise WikiResponseError(
                        "MediaWiki returned invalid JSON."
                    ) from exc

                if not isinstance(data, dict):
                    raise WikiResponseError(
                        "Unexpected MediaWiki response format."
                    )

                if "error" in data:
                    raise WikiAPIError(
                        f"MediaWiki API error: {data['error']}"
                    )

                return data

            except httpx.TransportError as exc:
                if attempt >= max_retries:
                    raise

                delay = self._get_retry_delay(attempt)

                logger.warning(
                    "Wiki transport error: %s. "
                    "Retry %d/%d in %.1f seconds.",
                    exc,
                    attempt + 1,
                    max_retries,
                    delay,
                )

                await asyncio.sleep(delay)

        raise WikiClientError("Request failed after retries.")

    def _get_retry_after(
        self,
        response: httpx.Response,
    ) -> float | None:
        """
        Parse Retry-After as seconds or an HTTP date.
        """
        value = response.headers.get("Retry-After")

        if not value:
            return None

        try:
            return max(0.0, float(value))
        except ValueError:
            pass

        try:
            retry_date = parsedate_to_datetime(value)

            if retry_date.tzinfo is None:
                retry_date = retry_date.replace(tzinfo=timezone.utc)

            delay = (
                retry_date - datetime.now(timezone.utc)
            ).total_seconds()

            return max(0.0, delay)

        except (TypeError, ValueError, OverflowError):
            return None

    def _get_retry_delay(self, attempt: int) -> float:
        """
        Calculate exponential backoff with jitter, capped at the configured
        maximum delay.
        """
        base_delay = settings.WIKI_RETRY_BASE_DELAY
        max_delay = settings.WIKI_RETRY_MAX_DELAY

        delay = min(
            base_delay * (2 ** attempt),
            max_delay,
        )

        jitter = random.uniform(0, min(delay * 0.2, 1.0))

        return min(delay + jitter, max_delay)
