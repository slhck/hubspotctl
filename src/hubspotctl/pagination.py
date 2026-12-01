"""Cursor pagination for HubSpot collection endpoints."""

from collections.abc import Callable
from dataclasses import dataclass

SEARCH_RESULT_LIMIT = 10_000
SEARCH_LIMIT_ERROR = (
    "HubSpot search can return only 10,000 results per query. "
    "Narrow the search with filters."
)


class PaginationError(Exception):
    """A collection could not be paged to the requested point."""


@dataclass
class PagedResults:
    results: list[dict]
    next_after: str | None
    total: int | None


def _search_offset(cursor: str | None) -> int | None:
    if cursor is not None and cursor.isascii() and cursor.isdecimal():
        return int(cursor)
    return None


def collect_pages(
    fetch_page: Callable[[int, str | None], dict],
    *,
    page_size: int,
    limit: int | None = None,
    after: str | None = None,
    search: bool = False,
) -> PagedResults:
    """Collect records up to the requested limit, following HubSpot's cursors."""
    results: list[dict] = []
    seen_cursors = {after}
    total = None

    while True:
        remaining = limit - len(results) if limit is not None else page_size
        request_size = min(page_size, remaining)
        if search and (offset := _search_offset(after or "0")) is not None:
            request_size = min(request_size, SEARCH_RESULT_LIMIT - offset)
            if request_size <= 0:
                raise PaginationError(SEARCH_LIMIT_ERROR)

        page = fetch_page(request_size, after)
        results.extend(page.get("results", []))
        total = page.get("total", total)

        cursor = page.get("paging", {}).get("next", {}).get("after")
        next_after = str(cursor) if cursor is not None and cursor != "" else None
        limit_reached = limit is not None and len(results) >= limit
        if search:
            next_offset = _search_offset(next_after)
            beyond_search_limit = total is not None and total > SEARCH_RESULT_LIMIT
            if next_offset is not None and next_offset >= SEARCH_RESULT_LIMIT:
                if not limit_reached and (total is None or beyond_search_limit):
                    raise PaginationError(SEARCH_LIMIT_ERROR)
                next_after = None
            elif next_after is None and beyond_search_limit and not limit_reached:
                raise PaginationError(SEARCH_LIMIT_ERROR)
        if next_after is None:
            return PagedResults(results, None, total)
        if next_after in seen_cursors:
            raise PaginationError("HubSpot returned a repeated pagination cursor.")
        if limit_reached:
            return PagedResults(results, next_after, total)

        seen_cursors.add(next_after)
        after = next_after
