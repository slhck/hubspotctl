# hubspotctl

[![PyPI version](https://img.shields.io/pypi/v/hubspotctl.svg)](https://pypi.org/project/hubspotctl)
[![Python package](https://github.com/slhck/hubspotctl/actions/workflows/python-package.yml/badge.svg)](https://github.com/slhck/hubspotctl/actions/workflows/python-package.yml)

A command-line interface for HubSpot CRM, written in Python.

## Requirements

- Python 3.11+

## Installation

Simply run it via [uv](https://docs.astral.sh/uv/getting-started/installation/):

```bash
uvx hubspotctl
```

Or install via [pipx](https://pipx.pypa.io/latest/installation/).
Or manually via pip:

```bash
pip install hubspotctl
```

## Usage

### Authentication

Use a HubSpot Service Key for each account you connect to. A Super Admin or a
user with Developer tools access can create the key. [HubSpot Service Key guide](https://developers.hubspot.com/docs/apps/developer-platform/build-apps/authentication/account-service-keys)

1. In HubSpot, go to **Development > Keys > Service keys**. You can also find
   the page under **Settings > Integrations > Service Keys**.
2. Click **Create service key** and name it for its use, such as `hubspotctl`.
   Click **Add new scope**, select the permissions you need, and click
   **Update**. Click **Create** and confirm.
3. Open the key, click **Show**, then **Copy**. Paste the key when
   `hubspotctl auth login` prompts for it.

Choose scopes for the commands you use.

- To list, show, or search contacts, companies, and deals, select the
  corresponding read scopes from `crm.objects.contacts.read`,
  `crm.objects.companies.read`, and `crm.objects.deals.read`.
- Add the matching `.write` scopes if you change those records or their
  associations.
- For `deal owners`, add `crm.objects.owners.read`. For property definitions,
  add the relevant schema read scope if needed (`crm.schemas.contacts.read`,
  `crm.schemas.companies.read`, or `crm.schemas.deals.read`).
- For activity commands, check the permissions for the records you link to
  and the activity itself. HubSpot lists `crm.objects.notes.read` and
  `crm.objects.emails.read` with matching write scopes. If HubSpot asks for
  `sales-email-read` to access email bodies, add it for that use.
  [Notes API](https://developers.hubspot.com/docs/api-reference/latest/crm/activities/notes/get-note)
  and [Emails API](https://developers.hubspot.com/docs/api-reference/latest/crm/activities/emails/get-email).
- Grant sensitive-data scopes only when you need to read fields protected by
  those scopes.

Save the key to your system keychain and test a command covered by its scopes.

```bash
hubspotctl auth login
hubspotctl auth status
hubspotctl contact list --limit 1
```

Check that `auth status` reports the portal ID you intended to use. The contact
example requires `crm.objects.contacts.read`. Test the equivalent read command
for your key if it covers a different object.

For CI or scheduled jobs, inject the key through your secret store as
`HUBSPOT_ACCESS_TOKEN`. An exported `HUBSPOT_ACCESS_TOKEN` overrides the
keychain for every profile. Unset it when testing a keychain credential.
`hubspotctl auth logout` removes the selected profile's stored credential.

To migrate an existing legacy private app, create a Service Key, replace the
credential in each profile or job that uses the old token, and verify those
commands before retiring the legacy app. HubSpot finished disabling new legacy
private app creation on October 26, 2026, and announced end of support for
existing legacy apps in September 2027.
[Creation cutoff](https://developers.hubspot.com/changelog/legacy-private-app-creation-sunset)
and [end of support](https://developers.hubspot.com/changelog/legacy-apis-and-legacy-apps-whats-going-unsupported-and-when).

### Basic Command Examples

```bash
# List contacts
hubspotctl contact list

# Search contacts
hubspotctl contact search "john"

# Show a contact by ID or email
hubspotctl contact show 12345
hubspotctl contact show john@example.com

# Create a contact
hubspotctl contact create --email john@example.com --firstname John --lastname Doe

# List companies
hubspotctl company list

# Search companies
hubspotctl company search "acme"

# Create a company
hubspotctl company create --name "Acme Inc" --domain acme.com --industry Technology

# List deals
hubspotctl deal list

# Search deals
hubspotctl deal search "enterprise"

# Show deal stages and owners
hubspotctl deal stages
hubspotctl deal owners

# Associate a deal with a company and contacts
hubspotctl deal associate 201 --company 301 --contact 101 --contact 102

# List a deal's associated companies and contacts
hubspotctl deal associations 201

# Merge a duplicate contact into another (the second is archived)
hubspotctl contact merge 101 102

# Add a note to a contact
hubspotctl contact add-note 12345 --body "Discussed pricing on call"

# List notes for a company
hubspotctl company notes 67890

# Filter by property value
hubspotctl contact list -F last_touchpoint="MWC 2026"

# Multiple filters (AND logic)
hubspotctl contact list -F last_touchpoint="MWC 2026" -F company=AVEQ

# Filter with comparison operators
hubspotctl deal list -F 'amount>=1000'

# Combine search with filters
hubspotctl contact search "John" -F lifecyclestage=lead

# Output as JSON
hubspotctl --format json contact list

# Output as CSV
hubspotctl --format csv deal list
```

## Command Reference

### Global Options

| Option | Description |
|--------|-------------|
| `--format`, `-f` | Output format: `table` (default), `json`, `csv`, `plain` |
| `--profile`, `-p` | Configuration profile to use (default: `default`) |
| `--version` | Show version and exit |
| `--help` | Show help and exit |

### `hubspotctl auth`

Authentication commands.

| Command | Description |
|---------|-------------|
| `auth login [--token]` | Set up authentication with HubSpot |
| `auth status` | Check authentication status |
| `auth logout` | Remove stored credentials |

### `hubspotctl contact`

Contact management commands.

| Command | Description |
|---------|-------------|
| `contact list [OPTIONS]` | List contacts |
| `contact show <contact_id> [--property]` | Show details of a contact (ID or email) |
| `contact search [QUERY] [OPTIONS]` | Search contacts by name or email |
| `contact create --email <email> [--firstname] [--lastname] [--phone] [--company] [--jobtitle] [--prop key=value]` | Create a new contact |
| `contact update <contact_id> [--email] [--firstname] [--lastname] [--phone] [--company] [--jobtitle] [--prop key=value]` | Update a contact |
| `contact delete <contact_id>` | Delete (archive) a contact |
| `contact merge <primary_id> <merge_id>` | Merge two contacts into one |
| `contact associate <contact_id> [--company <id>] [--deal <id>] [--label <name>]` | Associate a contact with companies and/or deals |
| `contact disassociate <contact_id> [--company <id>] [--deal <id>]` | Remove a contact's associations to companies and/or deals |
| `contact associations <contact_id>` | List companies and deals associated with a contact |
| `contact labels` | List association labels available from contacts |
| `contact add-note <contact_id> --body <text>` | Add a note to a contact |
| `contact notes <contact_id>` | List notes for a contact |
| `contact delete-note <note_id>` | Delete a note |
| `contact add-email <contact_id> --subject <text> (--body <text> | --body-file <path>) [--html] [--direction] [--status] [--from] [--to] [--cc] [--bcc] [--timestamp] [--owner]` | Log an email on a contact |
| `contact emails <contact_id>` | List emails logged on a contact, newest first |
| `contact show-email <email_id>` | Show an email, including its body |
| `contact delete-email <email_id>` | Delete a logged email |

### `hubspotctl company`

Company management commands.

| Command | Description |
|---------|-------------|
| `company list [OPTIONS]` | List companies |
| `company show <company_id> [--property]` | Show details of a company |
| `company search [QUERY] [OPTIONS]` | Search companies by name or domain |
| `company create --name <name> [--domain] [--industry] [--phone] [--owner] [--prop key=value]` | Create a new company |
| `company update <company_id> [--name] [--domain] [--industry] [--phone] [--owner] [--prop key=value]` | Update a company |
| `company delete <company_id>` | Delete (archive) a company |
| `company merge <primary_id> <merge_id>` | Merge two companies into one |
| `company associate <company_id> [--contact <id>] [--deal <id>] [--label <name>]` | Associate a company with contacts and/or deals |
| `company disassociate <company_id> [--contact <id>] [--deal <id>]` | Remove a company's associations to contacts and/or deals |
| `company associations <company_id>` | List contacts and deals associated with a company |
| `company labels` | List association labels available from companies |
| `company add-note <company_id> --body <text>` | Add a note to a company |
| `company notes <company_id>` | List notes for a company |
| `company delete-note <note_id>` | Delete a note |
| `company add-email <company_id> --subject <text> (--body <text> | --body-file <path>) [--html] [--direction] [--status] [--from] [--to] [--cc] [--bcc] [--timestamp] [--owner]` | Log an email on a company |
| `company emails <company_id>` | List emails logged on a company, newest first |
| `company show-email <email_id>` | Show an email, including its body |
| `company delete-email <email_id>` | Delete a logged email |

### `hubspotctl deal`

Deal management commands.

| Command | Description |
|---------|-------------|
| `deal list [OPTIONS]` | List deals |
| `deal show <deal_id> [--property]` | Show details of a deal |
| `deal search [QUERY] [OPTIONS]` | Search deals by name |
| `deal create --name <name> --stage <stage> [--pipeline] [--amount] [--closedate] [--owner] [--prop key=value]` | Create a new deal |
| `deal update <deal_id> [--name] [--stage] [--pipeline] [--amount] [--closedate] [--owner] [--prop key=value]` | Update a deal |
| `deal delete <deal_id>` | Delete (archive) a deal |
| `deal merge <primary_id> <merge_id>` | Merge two deals into one |
| `deal stages [--pipeline]` | List deal pipelines and stages |
| `deal owners` | List available deal owners |
| `deal associate <deal_id> [--company <id>] [--contact <id>] [--label <name>]` | Associate a deal with companies and/or contacts |
| `deal disassociate <deal_id> [--company <id>] [--contact <id>]` | Remove a deal's associations to companies and/or contacts |
| `deal associations <deal_id>` | List companies and contacts associated with a deal |
| `deal labels` | List association labels available from deals |
| `deal add-note <deal_id> --body <text>` | Add a note to a deal |
| `deal notes <deal_id>` | List notes for a deal |
| `deal delete-note <note_id>` | Delete a note |
| `deal add-email <deal_id> --subject <text> (--body <text> | --body-file <path>) [--html] [--direction] [--status] [--from] [--to] [--cc] [--bcc] [--timestamp] [--owner]` | Log an email on a deal |
| `deal emails <deal_id>` | List emails logged on a deal, newest first |
| `deal show-email <email_id>` | Show an email, including its body |
| `deal delete-email <email_id>` | Delete a logged email |

### Pagination and search

`contact`, `company`, and `deal` list and search commands return up to 20
records by default. Use `--limit` to set the total number of records or
`--all` to fetch every page. When more records are available, the CLI prints a
cursor to stderr. Pass it back with `--after` and the same query, filters, and
sort order to resume. JSON and CSV keep their regular output formats.

```bash
hubspotctl -f json contact list --all
hubspotctl company list --limit 250
hubspotctl deal search --sort closedate:desc -F 'amount>=1000'
hubspotctl deal search -F associations.company=301
```

Omit the search text to query by filters or sort order alone. Repeated
`--filter` options form one AND group. Each `--or-filter` adds an
alternative group. Separate the filters in that group with spaces and quote
values that contain spaces.

```bash
hubspotctl deal search -F pipeline=default -F dealstage=closedwon \
  --or-filter 'pipeline=partner dealname~"Annual renewal"'
```

Use `--sort PROPERTY` for ascending order or `--sort PROPERTY:desc` for
descending order. Filtered or sorted lists use the Search API, which can return
up to 10,000 results per query. When a search exceeds that cap, narrow it with
filters. [HubSpot Search API](https://developers.hubspot.com/docs/api-reference/latest/crm/search-the-crm)

Owners, notes, emails, and association listings follow all available pages
automatically.

### Associations

Records can be linked to each other: a deal to its company and contacts, a contact to companies and deals, and so on. The `associate`, `disassociate`, and `associations` commands manage these links. Each `--company`, `--contact`, or `--deal` option takes a record ID and can be repeated to link several records at once.

```bash
# Link a deal to a company and two contacts
hubspotctl deal associate 201 --company 301 --contact 101 --contact 102

# List everything linked to a deal
hubspotctl deal associations 201

# Unlink a contact from the deal
hubspotctl deal disassociate 201 --contact 102
```

By default these create the unlabeled HubSpot association. To apply a labeled association (e.g. "Primary", "Decision maker"), pass `--label` / `-L` with the label name or its numeric type ID. Use the `labels` command to see what is available for each object pair.

```bash
# See which labels exist from deals to companies and contacts
hubspotctl deal labels

# Link a contact to a company using a label
hubspotctl contact associate 101 --company 301 --label "Decision maker"
```

These commands expect numeric record IDs, not email addresses. `disassociate` removes all associations between the two records (it does not target a single label).

### Emails

Sales emails can be logged on contacts, companies, and deals, and read back from them. HubSpot's API only records emails on a record's timeline; it cannot send them. Send the email from your mail client and log it here.

```bash
# List emails on a contact, newest first
hubspotctl contact emails 101

# Read one email in full
hubspotctl -f plain contact show-email 30399871360

# Log an outgoing email
hubspotctl contact add-email 101 --subject "Follow-up" \
  --from me@example.com --to john@example.com --body "Hi John, ..."

# Log a reply received yesterday, with the body read from a file
hubspotctl deal add-email 201 --direction incoming --timestamp 2026-09-28T14:30 \
  --subject "Re: Offer" --from john@example.com --to me@example.com \
  --body-file reply.txt
```

`--timestamp` takes an ISO 8601 date or datetime. Values without a time zone use local time. Use `--html` if the body is HTML. See [Authentication](#authentication) for email access scopes.

### Merging records

Two records of the same type can be merged into one with the `merge` command. The first ID is the record to keep; the second is merged into it and then archived. The kept record inherits properties and associations from both, with the primary record winning any conflicts.

```bash
# Merge a duplicate contact (102) into the one you want to keep (101)
hubspotctl contact merge 101 102

# Works the same way for companies and deals
hubspotctl company merge 301 302
hubspotctl deal merge 201 202
```

This is destructive (the second record is archived), so it asks for confirmation first. Pass `--yes` to skip the prompt. These commands expect numeric record IDs, not email addresses. Note that for contacts the resulting record may be assigned a new ID, which is shown in the output.

### Properties

Each object type has a set of default properties that are fetched and displayed. You can request additional properties with the `--property` / `-P` flag on `list`, `show`, and `search` commands. You can also set arbitrary custom properties when creating or updating objects with `--prop key=value`.

To see which properties exist and which values an enumeration accepts, use `properties` and `property`:

```bash
hubspotctl contact properties                  # all visible properties
hubspotctl contact properties --custom         # only your custom properties
hubspotctl contact properties --search legal   # match name or label
hubspotctl contact property hs_legal_basis     # details and allowed values
```

Values must match exactly. Some options differ from their labels only in punctuation, such as the en dash in `Legitimate interest – prospect/lead`.

HubSpot does not mark properties as required in their definitions. Your account may still require some when creating a record (for example `hs_legal_basis` on contacts when GDPR features are on). In that case the create command prints HubSpot's validation error, names the missing property, and points to `property` for its allowed values. All commands show the error message HubSpot returns, not only the HTTP status.

Filter operators are `=`, `!=`, `<`, `>`, `<=`, `>=`, and `~` (contains token).
Property filters add their fields to the output columns. See
[Pagination and search](#pagination-and-search) for OR groups and association filters.

**Contact properties** (default):

- `email` — email address
- `firstname` — first name
- `lastname` — last name
- `phone` — phone number
- `company` — associated company name
- `jobtitle` — job title (shown in detail view only)
- `lifecyclestage` — lifecycle stage (shown in detail view only)

**Company properties** (default):

- `name` — company name
- `domain` — website domain
- `industry` — industry classification
- `phone` — phone number
- `city` — city
- `state` — state/region (shown in detail view only)
- `country` — country
- `hubspot_owner_id` — assigned owner (shown as `owner` in detail view)

**Deal properties** (default):

- `dealname` — deal name
- `amount` — deal amount
- `dealstage` — current stage (internal ID)
- `pipeline` — pipeline (internal ID)
- `closedate` — expected close date
- `hubspot_owner_id` — assigned owner (shown as `owner` in detail view)

### Multiple Profiles

You can use multiple HubSpot accounts by specifying a profile:

```bash
# Set up a work profile
HUBSPOTCTL_PROFILE=work hubspotctl auth login

# Use the work profile
hubspotctl --profile work contact list
```

## License

MIT License

Copyright (c) 2025 Werner Robitza

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
