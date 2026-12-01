"""HubSpot CRM API client."""

import re
import time
from email.utils import parsedate_to_datetime
from typing import Any

import httpx

from hubspotctl.pagination import collect_pages

BASE_URL = "https://api.hubapi.com"

# Date-based HubSpot API version used in all endpoint paths
API_VERSION = "2026-09"
SEARCH_REQUEST_INTERVAL = 0.21

DEFAULT_CONTACT_PROPERTIES = [
    "email",
    "firstname",
    "lastname",
    "phone",
    "company",
    "jobtitle",
    "lifecyclestage",
]

DEFAULT_DEAL_PROPERTIES = [
    "dealname",
    "amount",
    "dealstage",
    "pipeline",
    "closedate",
    "hubspot_owner_id",
]

EMAIL_PROPERTIES = [
    "hs_timestamp",
    "hs_email_direction",
    "hs_email_status",
    "hs_email_subject",
    "hs_email_text",
    "hs_email_html",
    "hs_email_from_email",
    "hs_email_from_firstname",
    "hs_email_from_lastname",
    "hs_email_to_email",
    "hs_email_cc_email",
    "hs_email_bcc_email",
    "hubspot_owner_id",
]

# HubSpot-defined association type IDs from emails to other objects
EMAIL_ASSOCIATION_TYPE_IDS = {
    "contacts": 198,
    "companies": 186,
    "deals": 210,
}

DEFAULT_COMPANY_PROPERTIES = [
    "name",
    "domain",
    "industry",
    "phone",
    "city",
    "state",
    "country",
    "hubspot_owner_id",
]


class HubSpotAPIError(httpx.HTTPStatusError):
    """HTTP error from the HubSpot API, carrying the message HubSpot returned."""

    def __init__(self, error: httpx.HTTPStatusError) -> None:
        response = error.response
        try:
            body = response.json()
        except ValueError:
            body = None
        if not isinstance(body, dict):
            body = {}

        # Category such as VALIDATION_ERROR or MISSING_SCOPES
        self.category: str = body.get("category") or ""
        messages = [body.get("message") or ""]
        for detail in body.get("errors") or []:
            text = detail.get("message") if isinstance(detail, dict) else None
            if text and text not in messages[0]:
                messages.append(text)
        self.detail: str = "; ".join(m for m in messages if m)

        # Properties HubSpot requires but the request did not set
        match = re.search(
            r"required properties were missing: \[([^\]]*)\]", self.detail
        )
        self.missing_properties: list[str] = (
            [name.strip() for name in match.group(1).split(",") if name.strip()]
            if match
            else []
        )

        if self.detail:
            prefix = f"HTTP {response.status_code} {self.category}".strip()
            message = f"{prefix}: {self.detail}"
        else:
            message = str(error)
        super().__init__(message, request=error.request, response=response)


class HubSpotClient:
    """HTTP client for HubSpot CRM."""

    def __init__(self, token: str) -> None:
        self.token = token
        self._next_search_at = 0.0
        self._client = httpx.Client(
            timeout=30.0,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
        )

    def _request(
        self,
        method: str,
        path: str,
        params: dict | None = None,
        json: dict | list | None = None,
    ) -> Any:
        """Make an authenticated request to HubSpot API."""
        url = f"{BASE_URL}{path}"
        search = method == "POST" and path.endswith("/search")
        read_only = (
            search
            or method == "GET"
            or (method == "POST" and path.endswith("/batch/read"))
        )
        for attempt in range(3 if read_only else 1):
            if search:
                delay = self._next_search_at - time.monotonic()
                if delay > 0:
                    time.sleep(delay)
                self._next_search_at = time.monotonic() + SEARCH_REQUEST_INTERVAL
            response = self._client.request(method, url, params=params, json=json)
            if response.status_code != 429 or not read_only or attempt == 2:
                break
            delay = _rate_limit_delay(response, attempt)
            if delay is None:
                break
            time.sleep(delay)
        try:
            response.raise_for_status()
        except httpx.HTTPStatusError as e:
            raise HubSpotAPIError(e) from e

        if response.status_code == 204:
            return None
        return response.json()

    def get(self, path: str, params: dict | None = None) -> Any:
        """Make a GET request."""
        return self._request("GET", path, params=params)

    def post(
        self, path: str, params: dict | None = None, json: dict | None = None
    ) -> Any:
        """Make a POST request."""
        return self._request("POST", path, params=params, json=json)

    def patch(
        self, path: str, params: dict | None = None, json: dict | None = None
    ) -> Any:
        """Make a PATCH request."""
        return self._request("PATCH", path, params=params, json=json)

    def put(
        self, path: str, params: dict | None = None, json: dict | list | None = None
    ) -> Any:
        """Make a PUT request."""
        return self._request("PUT", path, params=params, json=json)

    def delete(self, path: str, params: dict | None = None) -> Any:
        """Make a DELETE request."""
        return self._request("DELETE", path, params=params)

    # Account
    def get_me(self) -> dict:
        """Get account info to verify token."""
        return self.get(f"/account-info/{API_VERSION}/details")

    def _search_records(
        self,
        object_type: str,
        default_properties: list[str],
        query: str | None,
        filters: list[dict] | None,
        properties: list[str] | None,
        limit: int,
        after: str | None,
        or_filters: list[list[dict]] | None,
        sort: dict[str, str] | None,
    ) -> dict:
        body: dict[str, Any] = {
            "properties": list(dict.fromkeys(default_properties + (properties or []))),
            "limit": limit,
        }
        if query:
            body["query"] = query
        filter_groups = [filters] if filters else []
        filter_groups.extend(or_filters or [])
        if filter_groups:
            body["filterGroups"] = [{"filters": group} for group in filter_groups]
        if sort:
            body["sorts"] = [sort]
        if after:
            body["after"] = after
        return self.post(f"/crm/objects/{API_VERSION}/{object_type}/search", json=body)

    def _list_records(
        self, path: str, page_size: int, limit: int | None = None
    ) -> list[dict]:
        def fetch_page(page_limit: int, after: str | None) -> dict:
            params: dict[str, Any] = {"limit": page_limit}
            if after is not None:
                params["after"] = after
            return self.get(path, params=params)

        return collect_pages(fetch_page, page_size=page_size, limit=limit).results

    # Contacts
    def list_contacts(
        self,
        limit: int = 20,
        after: str | None = None,
        properties: list[str] | None = None,
    ) -> dict:
        """List contacts with pagination."""
        props = list(dict.fromkeys(DEFAULT_CONTACT_PROPERTIES + (properties or [])))
        params: dict[str, Any] = {
            "limit": limit,
            "properties": ",".join(props),
        }
        if after:
            params["after"] = after
        return self.get(f"/crm/objects/{API_VERSION}/contacts", params=params)

    def get_contact(self, contact_id: str, properties: list[str] | None = None) -> dict:
        """Get a contact by ID or email."""
        props = list(dict.fromkeys(DEFAULT_CONTACT_PROPERTIES + (properties or [])))
        params = {"properties": ",".join(props)}
        return self.get(
            f"/crm/objects/{API_VERSION}/contacts/{contact_id}", params=params
        )

    def get_contact_by_email(
        self, email: str, properties: list[str] | None = None
    ) -> dict:
        """Get a contact by email address."""
        props = list(dict.fromkeys(DEFAULT_CONTACT_PROPERTIES + (properties or [])))
        params: dict[str, str] = {
            "properties": ",".join(props),
            "idProperty": "email",
        }
        return self.get(f"/crm/objects/{API_VERSION}/contacts/{email}", params=params)

    def create_contact(self, properties: dict[str, str]) -> dict:
        """Create a new contact."""
        return self.post(
            f"/crm/objects/{API_VERSION}/contacts", json={"properties": properties}
        )

    def update_contact(self, contact_id: str, properties: dict[str, str]) -> dict:
        """Update a contact."""
        return self.patch(
            f"/crm/objects/{API_VERSION}/contacts/{contact_id}",
            json={"properties": properties},
        )

    def delete_contact(self, contact_id: str) -> None:
        """Delete (archive) a contact."""
        self.delete(f"/crm/objects/{API_VERSION}/contacts/{contact_id}")

    def search_contacts(
        self,
        query: str | None = None,
        filters: list[dict] | None = None,
        properties: list[str] | None = None,
        limit: int = 20,
        after: str | None = None,
        *,
        or_filters: list[list[dict]] | None = None,
        sort: dict[str, str] | None = None,
    ) -> dict:
        """Search contacts."""
        return self._search_records(
            "contacts",
            DEFAULT_CONTACT_PROPERTIES,
            query,
            filters,
            properties,
            limit,
            after,
            or_filters,
            sort,
        )

    # Deals
    def list_deals(
        self,
        limit: int = 20,
        after: str | None = None,
        properties: list[str] | None = None,
    ) -> dict:
        """List deals with pagination."""
        props = list(dict.fromkeys(DEFAULT_DEAL_PROPERTIES + (properties or [])))
        params: dict[str, Any] = {
            "limit": limit,
            "properties": ",".join(props),
        }
        if after:
            params["after"] = after
        return self.get(f"/crm/objects/{API_VERSION}/deals", params=params)

    def get_deal(self, deal_id: str, properties: list[str] | None = None) -> dict:
        """Get a deal by ID."""
        props = list(dict.fromkeys(DEFAULT_DEAL_PROPERTIES + (properties or [])))
        params = {"properties": ",".join(props)}
        return self.get(f"/crm/objects/{API_VERSION}/deals/{deal_id}", params=params)

    def create_deal(self, properties: dict[str, str]) -> dict:
        """Create a new deal."""
        return self.post(
            f"/crm/objects/{API_VERSION}/deals", json={"properties": properties}
        )

    def update_deal(self, deal_id: str, properties: dict[str, str]) -> dict:
        """Update a deal."""
        return self.patch(
            f"/crm/objects/{API_VERSION}/deals/{deal_id}",
            json={"properties": properties},
        )

    def delete_deal(self, deal_id: str) -> None:
        """Delete (archive) a deal."""
        self.delete(f"/crm/objects/{API_VERSION}/deals/{deal_id}")

    def search_deals(
        self,
        query: str | None = None,
        filters: list[dict] | None = None,
        properties: list[str] | None = None,
        limit: int = 20,
        after: str | None = None,
        *,
        or_filters: list[list[dict]] | None = None,
        sort: dict[str, str] | None = None,
    ) -> dict:
        """Search deals."""
        return self._search_records(
            "deals",
            DEFAULT_DEAL_PROPERTIES,
            query,
            filters,
            properties,
            limit,
            after,
            or_filters,
            sort,
        )

    # Companies
    def list_companies(
        self,
        limit: int = 20,
        after: str | None = None,
        properties: list[str] | None = None,
    ) -> dict:
        """List companies with pagination."""
        props = list(dict.fromkeys(DEFAULT_COMPANY_PROPERTIES + (properties or [])))
        params: dict[str, Any] = {
            "limit": limit,
            "properties": ",".join(props),
        }
        if after:
            params["after"] = after
        return self.get(f"/crm/objects/{API_VERSION}/companies", params=params)

    def get_company(self, company_id: str, properties: list[str] | None = None) -> dict:
        """Get a company by ID."""
        props = list(dict.fromkeys(DEFAULT_COMPANY_PROPERTIES + (properties or [])))
        params = {"properties": ",".join(props)}
        return self.get(
            f"/crm/objects/{API_VERSION}/companies/{company_id}", params=params
        )

    def create_company(self, properties: dict[str, str]) -> dict:
        """Create a new company."""
        return self.post(
            f"/crm/objects/{API_VERSION}/companies", json={"properties": properties}
        )

    def update_company(self, company_id: str, properties: dict[str, str]) -> dict:
        """Update a company."""
        return self.patch(
            f"/crm/objects/{API_VERSION}/companies/{company_id}",
            json={"properties": properties},
        )

    def delete_company(self, company_id: str) -> None:
        """Delete (archive) a company."""
        self.delete(f"/crm/objects/{API_VERSION}/companies/{company_id}")

    def search_companies(
        self,
        query: str | None = None,
        filters: list[dict] | None = None,
        properties: list[str] | None = None,
        limit: int = 20,
        after: str | None = None,
        *,
        or_filters: list[list[dict]] | None = None,
        sort: dict[str, str] | None = None,
    ) -> dict:
        """Search companies."""
        return self._search_records(
            "companies",
            DEFAULT_COMPANY_PROPERTIES,
            query,
            filters,
            properties,
            limit,
            after,
            or_filters,
            sort,
        )

    # Properties
    def list_properties(self, object_type: str) -> list[dict]:
        """List the property definitions of an object type."""
        result = self.get(f"/crm/properties/{API_VERSION}/{object_type}")
        return result.get("results", [])

    def get_property(self, object_type: str, name: str) -> dict:
        """Get a single property definition, including its options."""
        return self.get(f"/crm/properties/{API_VERSION}/{object_type}/{name}")

    # Pipelines
    def get_deal_pipelines(self) -> list[dict]:
        """Get all deal pipelines."""
        result = self.get(f"/crm/pipelines/{API_VERSION}/deals")
        return result.get("results", [])

    def get_pipeline_stages(self, pipeline_id: str) -> list[dict]:
        """Get stages for a pipeline."""
        result = self.get(f"/crm/pipelines/{API_VERSION}/deals/{pipeline_id}/stages")
        return result.get("results", [])

    # Owners
    def list_owners(self, limit: int | None = None) -> list[dict]:
        """List owners (users)."""
        return self._list_records(
            f"/crm/owners/{API_VERSION}", page_size=100, limit=limit
        )

    # Notes
    def create_note(self, body: str) -> dict:
        """Create a note object."""
        return self.post(
            f"/crm/objects/{API_VERSION}/notes",
            json={
                "properties": {
                    "hs_note_body": body,
                    "hs_timestamp": str(int(time.time() * 1000)),
                }
            },
        )

    def associate_note(self, note_id: str, object_type: str, object_id: str) -> None:
        """Associate a note with a CRM object using v4 default associations."""
        self.put(
            f"/crm/objects/{API_VERSION}/notes/{note_id}/associations/default/{object_type}/{object_id}",
        )

    def add_note(self, object_type: str, object_id: str, body: str) -> dict:
        """Create a note and associate it with a CRM object."""
        note = self.create_note(body)
        self.associate_note(note["id"], object_type, object_id)
        return note

    def list_notes(self, object_type: str, object_id: str) -> list[dict]:
        """List notes associated with a CRM object."""
        associations = self.list_associations(object_type, object_id, "notes")
        return self.batch_read(
            "notes",
            [str(record["toObjectId"]) for record in associations],
            ["hs_note_body", "hs_timestamp"],
        )

    def delete_note(self, note_id: str) -> None:
        """Delete a note."""
        self.delete(f"/crm/objects/{API_VERSION}/notes/{note_id}")

    # Emails
    def add_email(
        self, object_type: str, object_id: str, properties: dict[str, str]
    ) -> dict:
        """Log an email and associate it with a CRM object."""
        return self.post(
            f"/crm/objects/{API_VERSION}/emails",
            json={
                "properties": properties,
                "associations": [
                    {
                        "to": {"id": object_id},
                        "types": [
                            {
                                "associationCategory": "HUBSPOT_DEFINED",
                                "associationTypeId": EMAIL_ASSOCIATION_TYPE_IDS[
                                    object_type
                                ],
                            }
                        ],
                    }
                ],
            },
        )

    def list_emails(self, object_type: str, object_id: str) -> list[dict]:
        """List emails associated with a CRM object, newest first."""
        associations = self.list_associations(object_type, object_id, "emails")
        emails = self.batch_read(
            "emails",
            [str(record["toObjectId"]) for record in associations],
            EMAIL_PROPERTIES,
        )
        emails.sort(
            key=lambda e: e.get("properties", {}).get("hs_timestamp") or "",
            reverse=True,
        )
        return emails

    def get_email(self, email_id: str) -> dict:
        """Get an email by ID."""
        return self.get(
            f"/crm/objects/{API_VERSION}/emails/{email_id}",
            params={"properties": ",".join(EMAIL_PROPERTIES)},
        )

    def delete_email(self, email_id: str) -> None:
        """Delete an email."""
        self.delete(f"/crm/objects/{API_VERSION}/emails/{email_id}")

    # Associations
    def associate(
        self,
        from_object_type: str,
        from_object_id: str,
        to_object_type: str,
        to_object_id: str,
        association_types: list[dict] | None = None,
    ) -> None:
        """Create an association between two CRM objects (v4).

        Without association_types, a default (unlabeled) association is created.
        With it (a list of {"associationCategory", "associationTypeId"} dicts),
        a labeled association is created instead.
        """
        if association_types:
            self.put(
                f"/crm/objects/{API_VERSION}/{from_object_type}/{from_object_id}"
                f"/associations/{to_object_type}/{to_object_id}",
                json=association_types,
            )
        else:
            self.put(
                f"/crm/objects/{API_VERSION}/{from_object_type}/{from_object_id}"
                f"/associations/default/{to_object_type}/{to_object_id}",
            )

    def get_association_labels(
        self, from_object_type: str, to_object_type: str
    ) -> list[dict]:
        """List association labels/types defined between two object types (v4)."""
        result = self.get(
            f"/crm/associations/{API_VERSION}/{from_object_type}/{to_object_type}/labels",
        )
        return result.get("results", [])

    def disassociate(
        self,
        from_object_type: str,
        from_object_id: str,
        to_object_type: str,
        to_object_id: str,
    ) -> None:
        """Remove all associations between two CRM objects (v4)."""
        self.delete(
            f"/crm/objects/{API_VERSION}/{from_object_type}/{from_object_id}"
            f"/associations/{to_object_type}/{to_object_id}",
        )

    def list_associations(
        self, object_type: str, object_id: str, to_object_type: str
    ) -> list[dict]:
        """List objects of to_object_type associated with a CRM object (v4)."""
        return self._list_records(
            f"/crm/objects/{API_VERSION}/{object_type}/{object_id}/associations/{to_object_type}",
            page_size=500,
        )

    def merge(self, object_type: str, primary_id: str, merge_id: str) -> dict:
        """Merge two records of the same type into one.

        ``primary_id`` is kept; ``merge_id`` is merged into it and then
        archived. Returns the resulting record, whose ID may differ from
        ``primary_id``. Supported object types include contacts, companies,
        and deals.
        """
        return self.post(
            f"/crm/objects/{API_VERSION}/{object_type}/merge",
            json={"primaryObjectId": primary_id, "objectIdToMerge": merge_id},
        )

    def batch_read(
        self,
        object_type: str,
        object_ids: list[str],
        properties: list[str] | None = None,
    ) -> list[dict]:
        """Batch read objects by ID.

        The HubSpot batch read endpoint accepts at most 100 IDs per request,
        so larger lists are fetched in chunks.
        """
        results: list[dict] = []
        for start in range(0, len(object_ids), 100):
            chunk = object_ids[start : start + 100]
            body: dict[str, Any] = {
                "inputs": [{"id": str(i)} for i in chunk],
                "properties": properties or [],
                "propertiesWithHistory": [],
            }
            result = self.post(
                f"/crm/objects/{API_VERSION}/{object_type}/batch/read",
                json=body,
            )
            results.extend(result.get("results", []))
        return results


def _rate_limit_delay(response: httpx.Response, attempt: int) -> float | None:
    """Return a short retry delay, or None for a long or daily throttle."""
    try:
        body = response.json()
    except ValueError:
        body = None
    if isinstance(body, dict) and body.get("policyName") == "DAILY":
        return None

    retry_after = response.headers.get("Retry-After")
    if retry_after is None:
        return float(2**attempt)
    try:
        delay = float(retry_after)
    except ValueError:
        try:
            delay = max(
                0.0, parsedate_to_datetime(retry_after).timestamp() - time.time()
            )
        except (ValueError, OverflowError):
            return float(2**attempt)
    return delay if 0 <= delay <= 30 else None
