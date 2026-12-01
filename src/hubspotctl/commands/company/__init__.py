"""Company commands."""

from typing import Any

import click

from hubspotctl.cli import Context, pass_context
from hubspotctl.commands._associations import (
    change_associations,
    show_associations,
    show_labels,
)
from hubspotctl.commands._emails import register_email_commands
from hubspotctl.commands._merge import merge_records
from hubspotctl.commands._properties import (
    print_missing_properties_hint,
    register_property_commands,
)
from hubspotctl.commands._notes import format_notes, NOTE_COLUMNS
from hubspotctl.commands._record_queries import record_query_options, show_records
from hubspotctl.output import format_output, print_error, print_success


def _format_company(c: dict, extra_properties: list[str] | None = None) -> dict:
    """Extract display fields from a company API response."""
    props = c.get("properties", {})
    result = {
        "id": c["id"],
        "name": props.get("name") or "",
        "domain": props.get("domain") or "",
        "industry": props.get("industry") or "",
        "phone": props.get("phone") or "",
        "city": props.get("city") or "",
        "state": props.get("state") or "",
        "country": props.get("country") or "",
        "owner": props.get("hubspot_owner_id") or "",
    }
    for name in extra_properties or []:
        if name not in result:
            result[name] = props.get(name) or ""
    return result


COMPANY_COLUMNS = [
    ("id", "ID"),
    ("name", "Name"),
    ("domain", "Domain"),
    ("industry", "Industry"),
    ("phone", "Phone"),
    ("city", "City"),
    ("country", "Country"),
]

COMPANY_DETAIL_COLUMNS = [
    ("id", "ID"),
    ("name", "Name"),
    ("domain", "Domain"),
    ("industry", "Industry"),
    ("phone", "Phone"),
    ("city", "City"),
    ("state", "State"),
    ("country", "Country"),
    ("owner", "Owner ID"),
]


@click.group()
def company() -> None:
    """Company management commands."""
    pass


@company.command("list")
@record_query_options
@pass_context
def list_companies(ctx: Context, **options: Any) -> None:
    """List companies."""
    client = ctx.ensure_client()
    show_records(
        fmt=ctx.format,
        list_page=client.list_companies,
        search_page=client.search_companies,
        format_record=_format_company,
        columns=COMPANY_COLUMNS,
        title="Companies",
        template="{name} ({domain}) ({id})",
        **options,
    )


@company.command("show")
@click.argument("company_id")
@click.option("--property", "-P", multiple=True, help="Additional properties to fetch")
@pass_context
def show_company(ctx: Context, company_id: str, property: tuple[str, ...]) -> None:
    """Show details of a company."""
    client = ctx.ensure_client()

    try:
        props = list(property) if property else None
        c = client.get_company(company_id, properties=props)
    except Exception as e:
        print_error(f"Failed to get company: {e}")
        return

    extra = list(property)
    data = _format_company(c, extra_properties=extra)

    columns = list(COMPANY_DETAIL_COLUMNS)
    for name in extra:
        if not any(col[0] == name for col in columns):
            columns.append((name, name))

    format_output(data, ctx.format, columns=columns)


@company.command("search")
@click.argument("query", required=False)
@record_query_options
@pass_context
def search_companies(ctx: Context, query: str | None, **options: Any) -> None:
    """Search companies by name, domain, etc.

    Omit QUERY to search using filters or sorting alone.
    """
    client = ctx.ensure_client()
    show_records(
        fmt=ctx.format,
        list_page=client.list_companies,
        search_page=client.search_companies,
        format_record=_format_company,
        columns=COMPANY_COLUMNS,
        title="Companies",
        template="{name} ({domain}) ({id})",
        query=query,
        search=True,
        **options,
    )


@company.command("create")
@click.option("--name", "-n", required=True, help="Company name")
@click.option("--domain", "-d", help="Company domain")
@click.option("--industry", help="Industry")
@click.option("--phone", help="Phone number")
@click.option("--owner", help="Owner ID")
@click.option(
    "--prop",
    multiple=True,
    help="Additional property as key=value",
)
@pass_context
def create_company(
    ctx: Context,
    name: str,
    domain: str | None,
    industry: str | None,
    phone: str | None,
    owner: str | None,
    prop: tuple[str, ...],
) -> None:
    """Create a new company."""
    client = ctx.ensure_client()

    properties: dict[str, str] = {"name": name}
    if domain:
        properties["domain"] = domain
    if industry:
        properties["industry"] = industry
    if phone:
        properties["phone"] = phone
    if owner:
        properties["hubspot_owner_id"] = owner
    for p in prop:
        key, _, value = p.partition("=")
        if not value:
            print_error(f"Invalid property format: {p} (expected key=value)")
            return
        properties[key] = value

    try:
        c = client.create_company(properties)
        print_success(f"Created company: {c['id']}")
    except Exception as e:
        print_error(f"Failed to create company: {e}")
        print_missing_properties_hint(e, "company")


@company.command("update")
@click.argument("company_id")
@click.option("--name", "-n", help="Company name")
@click.option("--domain", "-d", help="Company domain")
@click.option("--industry", help="Industry")
@click.option("--phone", help="Phone number")
@click.option("--owner", help="Owner ID")
@click.option(
    "--prop",
    multiple=True,
    help="Additional property as key=value",
)
@pass_context
def update_company(
    ctx: Context,
    company_id: str,
    name: str | None,
    domain: str | None,
    industry: str | None,
    phone: str | None,
    owner: str | None,
    prop: tuple[str, ...],
) -> None:
    """Update a company's properties."""
    client = ctx.ensure_client()

    properties: dict[str, str] = {}
    if name:
        properties["name"] = name
    if domain:
        properties["domain"] = domain
    if industry:
        properties["industry"] = industry
    if phone:
        properties["phone"] = phone
    if owner:
        properties["hubspot_owner_id"] = owner
    for p in prop:
        key, _, value = p.partition("=")
        if not value:
            print_error(f"Invalid property format: {p} (expected key=value)")
            return
        properties[key] = value

    if not properties:
        print_error("No updates specified")
        return

    try:
        client.update_company(company_id, properties)
        print_success(f"Updated company: {company_id}")
    except Exception as e:
        print_error(f"Failed to update company: {e}")


@company.command("delete")
@click.argument("company_id")
@click.confirmation_option(prompt="Are you sure you want to delete this company?")
@pass_context
def delete_company(ctx: Context, company_id: str) -> None:
    """Delete (archive) a company."""
    client = ctx.ensure_client()

    try:
        client.delete_company(company_id)
        print_success(f"Deleted company: {company_id}")
    except Exception as e:
        print_error(f"Failed to delete company: {e}")


@company.command("merge")
@click.argument("primary_id")
@click.argument("merge_id")
@click.confirmation_option(
    prompt="Merge these companies? The second will be merged into the first and archived."
)
@pass_context
def merge_companies(ctx: Context, primary_id: str, merge_id: str) -> None:
    """Merge two companies into one.

    PRIMARY_ID is the company to keep; MERGE_ID is merged into it and then
    archived. Both must be numeric record IDs.
    """
    client = ctx.ensure_client()
    merge_records(client, "companies", primary_id, merge_id)


@company.command("associate")
@click.argument("company_id")
@click.option(
    "--contact",
    "-C",
    "contacts",
    multiple=True,
    help="Contact ID to associate (repeatable)",
)
@click.option(
    "--deal",
    "-d",
    "deals",
    multiple=True,
    help="Deal ID to associate (repeatable)",
)
@click.option(
    "--label",
    "-L",
    "labels",
    multiple=True,
    help="Association label name or type ID (repeatable). See 'company labels'.",
)
@pass_context
def associate_company(
    ctx: Context,
    company_id: str,
    contacts: tuple[str, ...],
    deals: tuple[str, ...],
    labels: tuple[str, ...],
) -> None:
    """Associate a company with contacts and/or deals."""
    client = ctx.ensure_client()
    change_associations(
        client,
        "companies",
        company_id,
        [("contacts", contacts), ("deals", deals)],
        remove=False,
        labels=labels,
    )


@company.command("disassociate")
@click.argument("company_id")
@click.option(
    "--contact",
    "-C",
    "contacts",
    multiple=True,
    help="Contact ID to disassociate (repeatable)",
)
@click.option(
    "--deal",
    "-d",
    "deals",
    multiple=True,
    help="Deal ID to disassociate (repeatable)",
)
@pass_context
def disassociate_company(
    ctx: Context,
    company_id: str,
    contacts: tuple[str, ...],
    deals: tuple[str, ...],
) -> None:
    """Remove associations between a company and contacts and/or deals."""
    client = ctx.ensure_client()
    change_associations(
        client,
        "companies",
        company_id,
        [("contacts", contacts), ("deals", deals)],
        remove=True,
    )


@company.command("associations")
@click.argument("company_id")
@pass_context
def company_associations(ctx: Context, company_id: str) -> None:
    """List contacts and deals associated with a company."""
    client = ctx.ensure_client()
    show_associations(
        client, "companies", company_id, ["contacts", "deals"], ctx.format
    )


@company.command("labels")
@pass_context
def company_labels(ctx: Context) -> None:
    """List association labels available from companies to contacts and deals."""
    client = ctx.ensure_client()
    show_labels(client, "companies", ["contacts", "deals"], ctx.format)


@company.command("add-note")
@click.argument("company_id")
@click.option("--body", "-b", required=True, help="Note text")
@pass_context
def add_note(ctx: Context, company_id: str, body: str) -> None:
    """Add a note to a company."""
    client = ctx.ensure_client()

    try:
        note = client.add_note("companies", company_id, body)
        print_success(f"Added note {note['id']} to company {company_id}")
    except Exception as e:
        print_error(f"Failed to add note: {e}")


@company.command("notes")
@click.argument("company_id")
@pass_context
def list_notes(ctx: Context, company_id: str) -> None:
    """List notes for a company."""
    client = ctx.ensure_client()

    try:
        notes = client.list_notes("companies", company_id)
    except Exception as e:
        raise click.ClickException(f"Failed to list notes: {e}") from e

    data = format_notes(notes)
    format_output(
        data,
        ctx.format,
        columns=NOTE_COLUMNS,
        title=f"Notes for company {company_id}",
        template="{id}: {body}",
    )


@company.command("delete-note")
@click.argument("note_id")
@click.confirmation_option(prompt="Are you sure you want to delete this note?")
@pass_context
def delete_note(ctx: Context, note_id: str) -> None:
    """Delete a note."""
    client = ctx.ensure_client()

    try:
        client.delete_note(note_id)
        print_success(f"Deleted note: {note_id}")
    except Exception as e:
        print_error(f"Failed to delete note: {e}")


register_email_commands(company, "companies")
register_property_commands(company, "companies")
