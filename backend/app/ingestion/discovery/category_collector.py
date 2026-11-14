
"""Discovers Wiki pages recursively through MediaWiki categories."""

import logging
from collections import deque
from dataclasses import dataclass
from typing import Any

from app.ingestion.collectors.wiki_client import (
    WikiClient,
    WikiResponseError,
)


logger = logging.getLogger(__name__)

CATEGORY_NAMESPACE = 14
FILE_NAMESPACE = 6
DEFAULT_CATEGORY_MEMBER_LIMIT = 500


@dataclass(frozen=True, slots=True)
class CategoryPage:
    """
    Reference to a page discovered inside a category.
    """

    page_id: int
    namespace: int
    title: str


class CategoryCollector:
    """
    Discovers pages recursively through MediaWiki categories.

    Only category membership is followed. Links inside page content
    are not inspected.
    """

    def __init__(
        self,
        wiki_client: WikiClient,
        page_limit: int = DEFAULT_CATEGORY_MEMBER_LIMIT,
    ) -> None:
        if not 1 <= page_limit <= 500:
            raise ValueError(
                "Category member limit must be between 1 and 500."
            )

        self._wiki_client = wiki_client
        self._page_limit = page_limit

    async def collect(self, category: str) -> tuple[CategoryPage, ...]:
        """
        Collect all pages belonging to a category and its subcategories.

        Pages are deduplicated by MediaWiki page ID.
        Categories are visited only once.
        """
        root_category = self._normalize_category_title(category)

        pending_categories = deque([root_category])

        queued_categories = {
            self._category_key(root_category)
        }

        visited_categories: set[str] = set()

        collected_pages: dict[int, CategoryPage] = {}

        logger.info(
            "Starting category discovery: %s",
            root_category,
        )

        while pending_categories:
            current_category = pending_categories.popleft()
            current_key = self._category_key(current_category)

            queued_categories.discard(current_key)

            if current_key in visited_categories:
                continue

            visited_categories.add(current_key)

            pages_before = len(collected_pages)

            logger.info(
                "Discovering category: %s | "
                "Categories visited: %d | "
                "Categories queued: %d | "
                "Pages discovered: %d",
                current_category,
                len(visited_categories),
                len(pending_categories),
                len(collected_pages),
            )

            continuation: dict[str, Any] | None = None
            seen_continuations: set[
                tuple[tuple[str, str], ...]
            ] = set()

            while True:
                response = await self._wiki_client.get_category_members(
                    category=current_category,
                    limit=self._page_limit,
                    continuation=continuation,
                    member_types=("page", "subcat"),
                )

                if not isinstance(response, dict):
                    raise WikiResponseError(
                        "Invalid category members response."
                    )

                items = response.get("items")

                if not isinstance(items, list):
                    raise WikiResponseError(
                        "Category members response must contain a list."
                    )

                for item in items:
                    page = self._parse_member(item)

                    if page.namespace == CATEGORY_NAMESPACE:
                        subcategory = self._normalize_category_title(
                            page.title
                        )

                        subcategory_key = self._category_key(subcategory)

                        if (
                            subcategory_key not in visited_categories
                            and subcategory_key not in queued_categories
                        ):
                            pending_categories.append(subcategory)
                            queued_categories.add(subcategory_key)

                        continue

                    if page.namespace == FILE_NAMESPACE:
                        continue

                    collected_pages.setdefault(page.page_id, page)

                next_continuation = response.get("continuation")

                if not next_continuation:
                    break

                if not isinstance(next_continuation, dict):
                    raise WikiResponseError(
                        "Invalid category continuation token."
                    )

                continuation_key = tuple(
                    sorted(
                        (str(key), str(value))
                        for key, value in next_continuation.items()
                    )
                )

                if continuation_key in seen_continuations:
                    raise WikiResponseError(
                        "MediaWiki returned a repeated category "
                        "continuation token."
                    )

                seen_continuations.add(continuation_key)
                continuation = next_continuation

            logger.info(
                "Category completed: %s | "
                "New pages: %d | "
                "Total pages discovered: %d | "
                "Categories visited: %d | "
                "Categories remaining: %d",
                current_category,
                len(collected_pages) - pages_before,
                len(collected_pages),
                len(visited_categories),
                len(pending_categories),
            )

        result = tuple(collected_pages.values())

        logger.info(
            "Category discovery completed: %s | "
            "Categories visited: %d | "
            "Total unique pages: %d",
            root_category,
            len(visited_categories),
            len(result),
        )

        return result

    @staticmethod
    def _normalize_category_title(category: str) -> str:
        if not isinstance(category, str):
            raise ValueError("Category must be a string.")

        title = category.strip().replace("_", " ")

        if not title:
            raise ValueError("Category cannot be empty.")

        if title.casefold().startswith("category:"):
            title = title.split(":", 1)[1].strip()

        if not title:
            raise ValueError("Category name cannot be empty.")

        return f"Category:{title}"

    @classmethod
    def _category_key(cls, category: str) -> str:
        return cls._normalize_category_title(category).casefold()

    @staticmethod
    def _parse_member(item: Any) -> CategoryPage:
        if not isinstance(item, dict):
            raise WikiResponseError(
                "Category member must be an object."
            )

        page_id = item.get("pageid")
        namespace = item.get("ns")
        title = item.get("title")

        if (
            isinstance(page_id, bool)
            or not isinstance(page_id, int)
            or page_id <= 0
        ):
            raise WikiResponseError(
                "Category member has an invalid page ID."
            )

        if isinstance(namespace, bool) or not isinstance(namespace, int):
            raise WikiResponseError(
                "Category member has an invalid namespace."
            )

        if not isinstance(title, str) or not title.strip():
            raise WikiResponseError(
                "Category member has an invalid title."
            )

        return CategoryPage(
            page_id=page_id,
            namespace=namespace,
            title=title.strip(),
        )
