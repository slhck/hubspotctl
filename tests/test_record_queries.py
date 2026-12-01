"""Exercise record queries from the CLI through the HTTP request."""

import json
from collections.abc import Callable
from unittest.mock import patch

import httpx
import pytest
from click.testing import CliRunner, Result

from hubspotctl.cli import main
from hubspotctl.client import HubSpotClient


@pytest.fixture
def invoke_query(runner: CliRunner):
    def invoke(
        args: list[str], handler: Callable[[httpx.Request], httpx.Response]
    ) -> Result:
        client = HubSpotClient("test-token")
        with (
            client._client,
            httpx.Client(transport=httpx.MockTransport(handler)) as mock_http,
            patch.object(client, "_client", mock_http),
            patch("hubspotctl.cli.HubSpotClient", return_value=client),
            patch("hubspotctl.cli.Config") as config,
            patch("hubspotctl.client.time.sleep"),
        ):
            config.return_value.get_token.return_value = "test-token"
            return runner.invoke(main, ["--format", "json", *args])

    return invoke


def test_list_limit_is_total_and_cursor_is_kept_off_stdout(invoke_query) -> None:
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append((request.url.params["limit"], request.url.params["after"]))
        if len(calls) == 1:
            return httpx.Response(
                200,
                json={
                    "results": [{"id": str(i)} for i in range(100)],
                    "paging": {"next": {"after": "next/+"}},
                },
            )
        return httpx.Response(
            200,
            json={"results": [{"id": "100"}], "paging": {"next": {"after": "resume"}}},
        )

    result = invoke_query(
        ["contact", "list", "--limit", "101", "--after", "start"], handler
    )
    assert result.exit_code == 0, result.stderr
    assert [row["id"] for row in json.loads(result.stdout)] == [
        str(i) for i in range(101)
    ]
    assert calls == [("100", "start"), ("1", "next/+")]
    assert "--after resume" in result.stderr


def test_all_search_keeps_filters_sort_and_query_on_every_page(invoke_query) -> None:
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.method == "POST"
        assert request.url.path == "/crm/objects/2026-09/deals/search"
        calls.append(json.loads(request.content))
        page: dict[str, object] = {"results": [{"id": str(len(calls))}], "total": 2}
        if len(calls) == 1:
            page["paging"] = {"next": {"after": 1}}
        return httpx.Response(200, json=page)

    result = invoke_query(
        [
            "deal",
            "search",
            "proposal",
            "--all",
            "--sort",
            "closedate:desc",
            "-F",
            "associations.company=301",
            "-F",
            "dealstage=closedwon",
            "--or-filter",
            'pipeline=default dealname~"Renewal > 2026"',
        ],
        handler,
    )
    assert result.exit_code == 0, result.stderr
    assert [row["id"] for row in json.loads(result.stdout)] == ["1", "2"]
    assert len(calls) == 2
    first, second = calls
    assert second == {**first, "after": "1"}
    assert first["query"] == "proposal"
    assert first["limit"] == 200
    assert first["sorts"] == [{"propertyName": "closedate", "direction": "DESCENDING"}]
    assert first["filterGroups"] == [
        {
            "filters": [
                {
                    "propertyName": "associations.company",
                    "operator": "EQ",
                    "value": "301",
                },
                {"propertyName": "dealstage", "operator": "EQ", "value": "closedwon"},
            ]
        },
        {
            "filters": [
                {"propertyName": "pipeline", "operator": "EQ", "value": "default"},
                {
                    "propertyName": "dealname",
                    "operator": "CONTAINS_TOKEN",
                    "value": "Renewal > 2026",
                },
            ]
        },
    ]
    assert "associations.company" not in first["properties"]


@pytest.mark.parametrize("command", ["list", "search"])
def test_filtered_query_accepts_no_search_text(invoke_query, command: str) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/crm/objects/2026-09/companies/search"
        body = json.loads(request.content)
        assert "query" not in body
        assert "custom_field" in body["properties"]
        assert body["filterGroups"] == [
            {
                "filters": [
                    {"propertyName": "custom_field", "operator": "EQ", "value": "a>b"}
                ]
            }
        ]
        return httpx.Response(
            200,
            json={"results": [{"id": "301", "properties": {"custom_field": "a>b"}}]},
        )

    result = invoke_query(["company", command, "-F", "custom_field=a>b"], handler)
    assert result.exit_code == 0, result.stderr
    assert json.loads(result.stdout)[0]["custom_field"] == "a>b"


@pytest.mark.parametrize("paging", [{}, {"next": {"after": "10000"}}])
def test_all_search_fails_at_hubspot_result_cap(invoke_query, paging: dict) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert body["after"] == "9999"
        assert body["limit"] == 1
        return httpx.Response(
            200, json={"results": [{"id": "1"}], "total": 10_001, "paging": paging}
        )

    result = invoke_query(["deal", "search", "x", "--all", "--after", "9999"], handler)
    assert result.exit_code == 1
    assert result.stdout == ""
    assert "Narrow the search with filters" in result.stderr


def test_pagination_rejects_repeated_cursor(invoke_query) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["after"] == "repeat"
        return httpx.Response(
            200,
            json={"results": [{"id": "1"}], "paging": {"next": {"after": "repeat"}}},
        )

    result = invoke_query(["deal", "list", "--all", "--after", "repeat"], handler)
    assert result.exit_code == 1
    assert result.stdout == ""
    assert "repeated pagination cursor" in result.stderr


def test_search_retries_a_rate_limited_page(invoke_query) -> None:
    cursors = []

    def handler(request: httpx.Request) -> httpx.Response:
        cursors.append(json.loads(request.content).get("after"))
        match len(cursors):
            case 1:
                return httpx.Response(200, json={"paging": {"next": {"after": "1"}}})
            case 2:
                return httpx.Response(429, headers={"Retry-After": "1"}, json={})
            case _:
                return httpx.Response(200, json={"results": [{"id": "1"}]})

    result = invoke_query(["contact", "search", "John", "--all"], handler)
    assert result.exit_code == 0, result.stderr
    assert json.loads(result.stdout)[0]["id"] == "1"
    assert cursors == [None, "1", "1"]


def test_notes_follow_association_pages_and_batch_by_100(invoke_query) -> None:
    cursors = []
    batches = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":
            assert request.url.path.endswith("/contacts/1/associations/notes")
            cursor = request.url.params.get("after")
            cursors.append(cursor)
            if cursor is None:
                return httpx.Response(
                    200,
                    json={
                        "results": [{"toObjectId": i} for i in range(1, 101)],
                        "paging": {"next": {"after": "next"}},
                    },
                )
            return httpx.Response(200, json={"results": [{"toObjectId": 101}]})

        assert request.url.path.endswith("/notes/batch/read")
        body = json.loads(request.content)
        batches.append(body["inputs"])
        return httpx.Response(200, json={"results": body["inputs"]})

    result = invoke_query(["contact", "notes", "1"], handler)
    assert result.exit_code == 0, result.stderr
    assert cursors == [None, "next"]
    assert [len(batch) for batch in batches] == [100, 1]
    assert len(json.loads(result.stdout)) == 101


def test_owner_listing_follows_cursor(invoke_query) -> None:
    cursors = []

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/crm/owners/2026-09"
        cursor = request.url.params.get("after")
        cursors.append(cursor)
        if cursor is None:
            return httpx.Response(
                200,
                json={
                    "results": [{"id": "1"}],
                    "paging": {"next": {"after": "owner-next"}},
                },
            )
        return httpx.Response(200, json={"results": [{"id": "2"}]})

    result = invoke_query(["deal", "owners"], handler)
    assert result.exit_code == 0, result.stderr
    assert cursors == [None, "owner-next"]
    assert [row["id"] for row in json.loads(result.stdout)] == ["1", "2"]
