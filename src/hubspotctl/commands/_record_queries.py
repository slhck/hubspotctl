"""Shared options and output for CRM record lists and searches."""

from collections.abc import Callable

import click

from hubspotctl.commands._filters import parse_filters, parse_or_filters, parse_sort
from hubspotctl.output import OutputFormat, format_output, print_info
from hubspotctl.pagination import SEARCH_RESULT_LIMIT, collect_pages


def record_query_options(function: Callable[..., None]) -> Callable[..., None]:
    """Apply the common list and search options to a command."""
    options = [
        click.option(
            "--limit",
            "-l",
            type=click.IntRange(min=1),
            help="Total records (default 20)",
        ),
        click.option("--all", "all_records", is_flag=True, help="Fetch all pages"),
        click.option("--after", help="Resume at a pagination cursor"),
        click.option(
            "--property",
            "-P",
            "properties",
            multiple=True,
            help="Additional properties",
        ),
        click.option(
            "--filter",
            "-F",
            "filters",
            multiple=True,
            help="ANDed filter (e.g. amount>=1000 or associations.company=301)",
        ),
        click.option(
            "--or-filter",
            "or_filters",
            multiple=True,
            help="Alternative group of space-separated ANDed filters",
        ),
        click.option("--sort", help="Sort by PROPERTY[:asc|desc]"),
    ]
    for option in reversed(options):
        function = option(function)
    return function


def show_records(
    *,
    fmt: OutputFormat,
    list_page: Callable[..., dict],
    search_page: Callable[..., dict],
    format_record: Callable[[dict, list[str]], dict],
    columns: list[tuple[str, str]],
    title: str,
    template: str,
    limit: int | None,
    all_records: bool,
    after: str | None,
    properties: tuple[str, ...],
    filters: tuple[str, ...],
    or_filters: tuple[str, ...],
    sort: str | None,
    query: str | None = None,
    search: bool = False,
) -> None:
    """Fetch records, then render them without mixing cursor hints into stdout."""
    if all_records and limit is not None:
        raise click.UsageError("Choose either --all or --limit.")

    primary_filters = parse_filters(filters)
    alternate_filters = parse_or_filters(or_filters)
    sort_rule = parse_sort(sort)
    use_search = search or bool(primary_filters or alternate_filters or sort_rule)
    if use_search and limit is not None and limit > SEARCH_RESULT_LIMIT:
        raise click.UsageError(
            "HubSpot search supports at most 10,000 results per query."
        )

    filter_properties = [
        entry["propertyName"]
        for group in [primary_filters or [], *alternate_filters]
        for entry in group
        if not entry["propertyName"].startswith("associations.")
    ]
    extra_properties = list(dict.fromkeys([*properties, *filter_properties]))

    def fetch_page(page_size: int, cursor: str | None) -> dict:
        if use_search:
            return search_page(
                query=query,
                filters=primary_filters,
                or_filters=alternate_filters,
                sort=sort_rule,
                limit=page_size,
                after=cursor,
                properties=extra_properties or None,
            )
        return list_page(
            limit=page_size, after=cursor, properties=extra_properties or None
        )

    try:
        result = collect_pages(
            fetch_page,
            page_size=200 if use_search else 100,
            limit=None if all_records else limit or 20,
            after=after,
            search=use_search,
        )
    except Exception as e:
        raise click.ClickException(f"Failed to fetch {title.lower()}: {e}") from e

    if search:
        title = f"Search: {query}" if query else f"Search {title.lower()}"
    existing_columns = {name for name, _ in columns}
    extra_columns = [
        (name, name) for name in extra_properties if name not in existing_columns
    ]
    format_output(
        [format_record(record, extra_properties) for record in result.results],
        fmt,
        columns=[*columns, *extra_columns],
        title=title,
        template=template,
    )
    if result.next_after is not None:
        summary = "More results available."
        if search and result.total is not None:
            summary = f"Showing {len(result.results)} of {result.total}."
        print_info(f"{summary} Use --after {result.next_after}")
