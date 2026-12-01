# hubspotctl

CLI for HubSpot CRM (contacts, companies, deals). Built with Click, httpx, keyring, Rich.

## Development

```bash
uv sync                                    # Install dependencies
uv run hubspotctl                          # Run CLI
uv run pytest                              # Run all tests
uv run ruff check src tests                # Lint
uv run ruff format --check src tests       # Check formatting
uv run ty check                            # Type checking
```

Before committing, always run `uv run ruff format src tests` and `uv run ruff check src tests` and `uv run ty check` to ensure code passes all checks. A pre-commit hook is configured (install with `uv run pre-commit install`).

## Architecture

Layered: CLI (Click) -> Context -> Client (httpx) / Config (keyring) / Output (Rich).

Commands live in `src/hubspotctl/commands/{auth,company,contact,deal}/`.

The client uses the HubSpot API at `https://api.hubapi.com` with date-based
version `2026-09`. Use a Service Key as the bearer token for new setups.
See the [authentication guide](README.md#authentication).
