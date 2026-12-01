"""Authentication commands."""

import click

from hubspotctl.cli import Context, pass_context
from hubspotctl.client import HubSpotClient
from hubspotctl.output import print_info, print_success


@click.group()
def auth() -> None:
    """Authentication commands."""
    pass


@auth.command("login")
@click.option("--token", help="HubSpot Service Key or other bearer token")
@pass_context
def login(ctx: Context, token: str | None) -> None:
    """Set up authentication with HubSpot.

    Create a Service Key in HubSpot under Development > Keys > Service keys.
    """
    if not token:
        print_info(
            "Create a Service Key in HubSpot under Development > Keys > Service keys."
        )
        token = click.prompt("Enter your HubSpot token", hide_input=True)

    try:
        info = HubSpotClient(token).get_me()
    except Exception as e:
        raise click.ClickException(f"Authentication failed: {e}") from e

    ctx.config.set_token(token)
    print_success("Token saved")
    portal_id = info.get("portalId", "unknown")
    print_success(f"Authenticated (portal ID: {portal_id})")


@auth.command("status")
@pass_context
def status(ctx: Context) -> None:
    """Check authentication status."""
    if not ctx.config.is_configured():
        raise click.ClickException(
            "Not authenticated. Run 'hubspotctl auth login' first."
        )

    try:
        client = ctx.ensure_client()
        info = client.get_me()
    except Exception as e:
        raise click.ClickException(f"Authentication error: {e}") from e

    portal_id = info.get("portalId", "unknown")
    print_success(f"Authenticated (portal ID: {portal_id})")


@auth.command("logout")
@pass_context
def logout(ctx: Context) -> None:
    """Remove stored credentials."""
    import keyring
    import keyring.errors
    from hubspotctl.config import SERVICE_NAME

    try:
        keyring.delete_password(SERVICE_NAME, f"{ctx.profile}:token")
    except keyring.errors.PasswordDeleteError:
        pass

    print_success("Credentials removed")
