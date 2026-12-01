"""Filter parsing utilities for HubSpot search API."""

import re
import shlex

import click

OPERATORS = {
    "!=": "NEQ",
    "<=": "LTE",
    ">=": "GTE",
    "<": "LT",
    ">": "GT",
    "~": "CONTAINS_TOKEN",
    "=": "EQ",
}
FILTER_EXPRESSION = re.compile(r"([^<>!=~]+)(!=|<=|>=|[=<>~])(.*)", re.DOTALL)
PROPERTY_NAME = re.compile(r"[a-zA-Z0-9_]+")


def parse_filters(filter_strings: tuple[str, ...]) -> list[dict] | None:
    """Parse filter strings like 'prop=value' or 'prop!=value' into HubSpot filters.

    Supported operators: = != < > <= >= ~ (CONTAINS_TOKEN)
    """
    if not filter_strings:
        return None

    filters = []
    for expression in filter_strings:
        match = FILTER_EXPRESSION.fullmatch(expression)
        if not match or not match[1].strip():
            raise click.UsageError(
                f"Invalid filter format: {expression} (expected property=value)"
            )
        property_name, operator, value = match.groups()
        filters.append(
            {
                "propertyName": property_name.strip(),
                "operator": OPERATORS[operator],
                "value": value,
            }
        )
    return filters


def parse_or_filters(expressions: tuple[str, ...]) -> list[list[dict]]:
    """Parse each alternative into a group of ANDed filter expressions."""
    groups = []
    for expression in expressions:
        try:
            filters = parse_filters(tuple(shlex.split(expression)))
        except ValueError as e:
            raise click.UsageError(f"Invalid --or-filter group: {e}") from e
        if not filters:
            raise click.UsageError("--or-filter requires at least one filter.")
        groups.append(filters)
    return groups


def parse_sort(expression: str | None) -> dict[str, str] | None:
    """Parse a property and optional direction into a HubSpot sort rule."""
    if expression is None:
        return None
    property_name, separator, direction = expression.partition(":")
    directions = {"asc": "ASCENDING", "desc": "DESCENDING"}
    direction = direction.lower() if separator else "asc"
    if not PROPERTY_NAME.fullmatch(property_name) or direction not in directions:
        raise click.UsageError(
            "--sort expects PROPERTY, PROPERTY:asc or PROPERTY:desc."
        )
    return {"propertyName": property_name, "direction": directions[direction]}
