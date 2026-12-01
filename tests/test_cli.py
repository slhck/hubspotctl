"""Tests for the CLI commands."""

from __future__ import annotations

import json
from typing import Any
from unittest.mock import patch

from click.testing import CliRunner

from hubspotctl.cli import main
from hubspotctl.client import HubSpotAPIError


class TestCLI:
    def test_help(self, runner: CliRunner) -> None:
        result = runner.invoke(main, ["--help"])
        assert result.exit_code == 0
        for group in ("auth", "company", "contact", "deal"):
            assert group in result.output


class TestContactCommands:
    def test_list(self, cli: Any, mock_contacts: list[dict]) -> None:
        runner, client, _ = cli
        client.list_contacts.return_value = {"results": mock_contacts}
        result = runner.invoke(main, ["contact", "list"])
        assert result.exit_code == 0
        assert "John" in result.output

    def test_show(self, cli: Any, mock_contacts: list[dict]) -> None:
        runner, client, _ = cli
        client.get_contact.return_value = mock_contacts[0]
        result = runner.invoke(main, ["--format", "json", "contact", "show", "101"])
        assert result.exit_code == 0
        assert "John" in result.output

    def test_show_by_email(self, cli: Any, mock_contacts: list[dict]) -> None:
        runner, client, _ = cli
        client.get_contact_by_email.return_value = mock_contacts[0]
        result = runner.invoke(main, ["contact", "show", "john@example.com"])
        assert result.exit_code == 0
        client.get_contact_by_email.assert_called_once()

    def test_search(self, cli: Any, mock_contacts: list[dict]) -> None:
        runner, client, _ = cli
        client.search_contacts.return_value = {
            "results": [mock_contacts[0]],
            "total": 1,
        }
        result = runner.invoke(main, ["contact", "search", "john"])
        assert result.exit_code == 0
        assert "John" in result.output

    def test_create(self, cli: Any) -> None:
        runner, client, _ = cli
        client.create_contact.return_value = {"id": "103", "properties": {}}
        result = runner.invoke(
            main, ["contact", "create", "--email", "new@example.com"]
        )
        assert result.exit_code == 0
        assert "Created contact" in result.output

    def test_update(self, cli: Any) -> None:
        runner, client, _ = cli
        client.update_contact.return_value = {"id": "101", "properties": {}}
        result = runner.invoke(
            main, ["contact", "update", "101", "--firstname", "Updated"]
        )
        assert result.exit_code == 0
        assert "Updated contact" in result.output

    def test_update_no_changes(self, cli: Any) -> None:
        runner, _, _ = cli
        result = runner.invoke(main, ["contact", "update", "101"])
        assert "No updates specified" in result.output

    def test_merge(self, cli: Any) -> None:
        runner, client, _ = cli
        client.merge.return_value = {"id": "999", "properties": {}}
        result = runner.invoke(main, ["contact", "merge", "101", "102", "--yes"])
        assert result.exit_code == 0
        assert "Merged contact 102 into contact 101" in result.output
        assert "resulting contact: 999" in result.output
        client.merge.assert_called_once_with("contacts", "101", "102")

    def test_merge_aborts_without_confirmation(self, cli: Any) -> None:
        runner, client, _ = cli
        result = runner.invoke(main, ["contact", "merge", "101", "102"], input="n\n")
        assert result.exit_code != 0
        client.merge.assert_not_called()


class TestContactNoteCommands:
    def test_add_note(self, cli: Any) -> None:
        runner, client, _ = cli
        client.add_note.return_value = {"id": "501", "properties": {}}
        result = runner.invoke(
            main, ["contact", "add-note", "101", "--body", "Test note"]
        )
        assert result.exit_code == 0
        assert "Added note 501" in result.output
        client.add_note.assert_called_once_with("contacts", "101", "Test note")

    def test_notes(self, cli: Any) -> None:
        runner, client, _ = cli
        client.list_notes.return_value = [
            {
                "id": "501",
                "properties": {
                    "hs_note_body": "Note 1",
                    "hs_timestamp": "1700000000000",
                },
            },
        ]
        result = runner.invoke(main, ["contact", "notes", "101"])
        assert result.exit_code == 0
        assert "Note 1" in result.output

    def test_delete_note(self, cli: Any) -> None:
        runner, client, _ = cli
        client.delete_note.return_value = None
        result = runner.invoke(main, ["contact", "delete-note", "501", "--yes"])
        assert result.exit_code == 0
        assert "Deleted note" in result.output


class TestContactAssociationCommands:
    def test_associate(self, cli: Any) -> None:
        runner, client, _ = cli
        client.associate.return_value = None
        result = runner.invoke(
            main, ["contact", "associate", "101", "--company", "301", "--deal", "201"]
        )
        assert result.exit_code == 0
        client.associate.assert_any_call("contacts", "101", "companies", "301")
        client.associate.assert_any_call("contacts", "101", "deals", "201")

    def test_disassociate(self, cli: Any) -> None:
        runner, client, _ = cli
        client.disassociate.return_value = None
        result = runner.invoke(
            main, ["contact", "disassociate", "101", "--deal", "201"]
        )
        assert result.exit_code == 0
        assert "Disassociated contact 101 from deal 201" in result.output

    def test_associate_requires_target(self, cli: Any) -> None:
        runner, client, _ = cli
        result = runner.invoke(main, ["contact", "associate", "101"])
        assert "Specify at least one" in result.output
        client.associate.assert_not_called()

    def test_associations(self, cli: Any) -> None:
        runner, client, _ = cli
        client.list_associations.side_effect = [
            [{"toObjectId": "301"}],
            [{"toObjectId": "201"}],
        ]
        client.batch_read.side_effect = [
            [{"id": "301", "properties": {"name": "Acme Inc"}}],
            [{"id": "201", "properties": {"dealname": "Enterprise License"}}],
        ]
        result = runner.invoke(main, ["contact", "associations", "101"])
        assert result.exit_code == 0
        assert "Acme Inc" in result.output
        assert "Enterprise License" in result.output


class TestCompanyCommands:
    def test_list(self, cli: Any, mock_companies: list[dict]) -> None:
        runner, client, _ = cli
        client.list_companies.return_value = {"results": mock_companies}
        result = runner.invoke(main, ["company", "list"])
        assert result.exit_code == 0
        assert "Acme" in result.output

    def test_show(self, cli: Any, mock_companies: list[dict]) -> None:
        runner, client, _ = cli
        client.get_company.return_value = mock_companies[0]
        result = runner.invoke(main, ["--format", "json", "company", "show", "301"])
        assert result.exit_code == 0
        assert "Acme" in result.output

    def test_search(self, cli: Any, mock_companies: list[dict]) -> None:
        runner, client, _ = cli
        client.search_companies.return_value = {
            "results": [mock_companies[0]],
            "total": 1,
        }
        result = runner.invoke(main, ["company", "search", "acme"])
        assert result.exit_code == 0
        assert "Acme" in result.output

    def test_create(self, cli: Any) -> None:
        runner, client, _ = cli
        client.create_company.return_value = {"id": "303", "properties": {}}
        result = runner.invoke(main, ["company", "create", "--name", "New Corp"])
        assert result.exit_code == 0
        assert "Created company" in result.output

    def test_update(self, cli: Any) -> None:
        runner, client, _ = cli
        client.update_company.return_value = {"id": "301", "properties": {}}
        result = runner.invoke(main, ["company", "update", "301", "--name", "Updated"])
        assert result.exit_code == 0
        assert "Updated company" in result.output

    def test_update_no_changes(self, cli: Any) -> None:
        runner, _, _ = cli
        result = runner.invoke(main, ["company", "update", "301"])
        assert "No updates specified" in result.output

    def test_merge(self, cli: Any) -> None:
        runner, client, _ = cli
        client.merge.return_value = {"id": "301", "properties": {}}
        result = runner.invoke(main, ["company", "merge", "301", "302", "--yes"])
        assert result.exit_code == 0
        assert "Merged company 302 into company 301" in result.output
        client.merge.assert_called_once_with("companies", "301", "302")


class TestCompanyNoteCommands:
    def test_add_note(self, cli: Any) -> None:
        runner, client, _ = cli
        client.add_note.return_value = {"id": "502", "properties": {}}
        result = runner.invoke(
            main, ["company", "add-note", "301", "--body", "Company note"]
        )
        assert result.exit_code == 0
        assert "Added note 502" in result.output
        client.add_note.assert_called_once_with("companies", "301", "Company note")

    def test_notes(self, cli: Any) -> None:
        runner, client, _ = cli
        client.list_notes.return_value = [
            {
                "id": "502",
                "properties": {
                    "hs_note_body": "Company note",
                    "hs_timestamp": "1700000000000",
                },
            },
        ]
        result = runner.invoke(main, ["company", "notes", "301"])
        assert result.exit_code == 0
        assert "Company note" in result.output

    def test_delete_note(self, cli: Any) -> None:
        runner, client, _ = cli
        client.delete_note.return_value = None
        result = runner.invoke(main, ["company", "delete-note", "502", "--yes"])
        assert result.exit_code == 0
        assert "Deleted note" in result.output


class TestCompanyAssociationCommands:
    def test_associate(self, cli: Any) -> None:
        runner, client, _ = cli
        client.associate.return_value = None
        result = runner.invoke(
            main, ["company", "associate", "301", "--contact", "101", "--deal", "201"]
        )
        assert result.exit_code == 0
        client.associate.assert_any_call("companies", "301", "contacts", "101")
        client.associate.assert_any_call("companies", "301", "deals", "201")

    def test_disassociate(self, cli: Any) -> None:
        runner, client, _ = cli
        client.disassociate.return_value = None
        result = runner.invoke(
            main, ["company", "disassociate", "301", "--contact", "101"]
        )
        assert result.exit_code == 0
        assert "Disassociated company 301 from contact 101" in result.output

    def test_associations(self, cli: Any) -> None:
        runner, client, _ = cli
        client.list_associations.side_effect = [
            [{"toObjectId": "101"}],
            [{"toObjectId": "201"}],
        ]
        client.batch_read.side_effect = [
            [
                {
                    "id": "101",
                    "properties": {
                        "firstname": "John",
                        "lastname": "Doe",
                        "email": "john@example.com",
                    },
                }
            ],
            [{"id": "201", "properties": {"dealname": "Enterprise License"}}],
        ]
        result = runner.invoke(main, ["company", "associations", "301"])
        assert result.exit_code == 0
        assert "John Doe <john@example.com>" in result.output
        assert "Enterprise License" in result.output


class TestDealCommands:
    def test_list(self, cli: Any, mock_deals: list[dict]) -> None:
        runner, client, _ = cli
        client.list_deals.return_value = {"results": mock_deals}
        result = runner.invoke(main, ["--format", "json", "deal", "list"])
        assert result.exit_code == 0
        assert "Enterprise License" in result.output

    def test_show(self, cli: Any, mock_deals: list[dict]) -> None:
        runner, client, _ = cli
        client.get_deal.return_value = mock_deals[0]
        result = runner.invoke(main, ["--format", "json", "deal", "show", "201"])
        assert result.exit_code == 0
        assert "Enterprise License" in result.output

    def test_search(self, cli: Any, mock_deals: list[dict]) -> None:
        runner, client, _ = cli
        client.search_deals.return_value = {"results": [mock_deals[0]], "total": 1}
        result = runner.invoke(
            main, ["--format", "json", "deal", "search", "enterprise"]
        )
        assert result.exit_code == 0
        assert "Enterprise License" in result.output

    def test_create(self, cli: Any) -> None:
        runner, client, _ = cli
        client.create_deal.return_value = {"id": "203", "properties": {}}
        result = runner.invoke(
            main, ["deal", "create", "--name", "New Deal", "--stage", "qualifiedtobuy"]
        )
        assert result.exit_code == 0
        assert "Created deal" in result.output

    def test_update(self, cli: Any) -> None:
        runner, client, _ = cli
        client.update_deal.return_value = {"id": "201", "properties": {}}
        result = runner.invoke(main, ["deal", "update", "201", "--amount", "75000"])
        assert result.exit_code == 0
        assert "Updated deal" in result.output

    def test_stages(self, cli: Any, mock_pipelines: list[dict]) -> None:
        runner, client, _ = cli
        client.get_deal_pipelines.return_value = mock_pipelines
        result = runner.invoke(main, ["deal", "stages"])
        assert result.exit_code == 0
        assert "Sales Pipeline" in result.output

    def test_owners(self, cli: Any, mock_owners: list[dict]) -> None:
        runner, client, _ = cli
        client.list_owners.return_value = mock_owners
        result = runner.invoke(main, ["deal", "owners"])
        assert result.exit_code == 0
        assert "owner@example.com" in result.output

    def test_merge(self, cli: Any) -> None:
        runner, client, _ = cli
        client.merge.return_value = {"id": "201", "properties": {}}
        result = runner.invoke(main, ["deal", "merge", "201", "202", "--yes"])
        assert result.exit_code == 0
        assert "Merged deal 202 into deal 201" in result.output
        client.merge.assert_called_once_with("deals", "201", "202")


class TestDealNoteCommands:
    def test_add_note(self, cli: Any) -> None:
        runner, client, _ = cli
        client.add_note.return_value = {"id": "503", "properties": {}}
        result = runner.invoke(main, ["deal", "add-note", "201", "--body", "Deal note"])
        assert result.exit_code == 0
        assert "Added note 503" in result.output
        client.add_note.assert_called_once_with("deals", "201", "Deal note")

    def test_notes(self, cli: Any) -> None:
        runner, client, _ = cli
        client.list_notes.return_value = [
            {
                "id": "503",
                "properties": {
                    "hs_note_body": "Deal note",
                    "hs_timestamp": "1700000000000",
                },
            },
        ]
        result = runner.invoke(main, ["deal", "notes", "201"])
        assert result.exit_code == 0
        assert "Deal note" in result.output

    def test_delete_note(self, cli: Any) -> None:
        runner, client, _ = cli
        client.delete_note.return_value = None
        result = runner.invoke(main, ["deal", "delete-note", "503", "--yes"])
        assert result.exit_code == 0
        assert "Deleted note" in result.output


class TestDealAssociationCommands:
    def test_associate(self, cli: Any) -> None:
        runner, client, _ = cli
        client.associate.return_value = None
        result = runner.invoke(
            main,
            ["deal", "associate", "201", "--company", "301", "--contact", "101"],
        )
        assert result.exit_code == 0
        assert "company 301" in result.output
        assert "contact 101" in result.output
        client.associate.assert_any_call("deals", "201", "companies", "301")
        client.associate.assert_any_call("deals", "201", "contacts", "101")

    def test_associate_multiple_contacts(self, cli: Any) -> None:
        runner, client, _ = cli
        client.associate.return_value = None
        result = runner.invoke(
            main,
            ["deal", "associate", "201", "-C", "101", "-C", "102"],
        )
        assert result.exit_code == 0
        assert client.associate.call_count == 2

    def test_associate_requires_target(self, cli: Any) -> None:
        runner, client, _ = cli
        result = runner.invoke(main, ["deal", "associate", "201"])
        assert "Specify at least one" in result.output
        client.associate.assert_not_called()

    def test_disassociate(self, cli: Any) -> None:
        runner, client, _ = cli
        client.disassociate.return_value = None
        result = runner.invoke(
            main, ["deal", "disassociate", "201", "--company", "301"]
        )
        assert result.exit_code == 0
        assert "Disassociated deal 201 from company 301" in result.output
        client.disassociate.assert_called_once_with("deals", "201", "companies", "301")

    def test_disassociate_requires_target(self, cli: Any) -> None:
        runner, client, _ = cli
        result = runner.invoke(main, ["deal", "disassociate", "201"])
        assert "Specify at least one" in result.output
        client.disassociate.assert_not_called()

    def test_associations(self, cli: Any) -> None:
        runner, client, _ = cli
        client.list_associations.side_effect = [
            [
                {
                    "toObjectId": "301",
                    "associationTypes": [
                        {
                            "category": "HUBSPOT_DEFINED",
                            "typeId": 5,
                            "label": "Primary",
                        },
                        {"category": "HUBSPOT_DEFINED", "typeId": 341, "label": None},
                    ],
                }
            ],
            [
                {
                    "toObjectId": "101",
                    "associationTypes": [
                        {"category": "HUBSPOT_DEFINED", "typeId": 3, "label": None},
                    ],
                }
            ],
        ]
        client.batch_read.side_effect = [
            [{"id": "301", "properties": {"name": "Acme Inc"}}],
            [
                {
                    "id": "101",
                    "properties": {
                        "firstname": "John",
                        "lastname": "Doe",
                        "email": "john@example.com",
                    },
                }
            ],
        ]
        result = runner.invoke(
            main, ["--format", "json", "deal", "associations", "201"]
        )
        assert result.exit_code == 0
        assert "Acme Inc" in result.output
        assert "John Doe <john@example.com>" in result.output
        # The labeled company shows its label; the unlabeled contact does not.
        assert "Primary" in result.output
        assert "None" not in result.output

    def test_associate_with_label_by_name(self, cli: Any) -> None:
        runner, client, _ = cli
        client.get_association_labels.return_value = [
            {"category": "USER_DEFINED", "typeId": 36, "label": "Decision maker"},
        ]
        client.associate.return_value = None
        result = runner.invoke(
            main,
            [
                "deal",
                "associate",
                "201",
                "--company",
                "301",
                "--label",
                "Decision maker",
            ],
        )
        assert result.exit_code == 0
        assert "[Decision maker]" in result.output
        client.associate.assert_called_once_with(
            "deals",
            "201",
            "companies",
            "301",
            association_types=[
                {"associationCategory": "USER_DEFINED", "associationTypeId": 36}
            ],
        )

    def test_associate_with_label_by_type_id(self, cli: Any) -> None:
        runner, client, _ = cli
        client.get_association_labels.return_value = [
            {"category": "HUBSPOT_DEFINED", "typeId": 5, "label": "Primary"},
        ]
        client.associate.return_value = None
        result = runner.invoke(
            main, ["deal", "associate", "201", "--company", "301", "--label", "5"]
        )
        assert result.exit_code == 0
        client.associate.assert_called_once_with(
            "deals",
            "201",
            "companies",
            "301",
            association_types=[
                {"associationCategory": "HUBSPOT_DEFINED", "associationTypeId": 5}
            ],
        )

    def test_associate_unknown_label(self, cli: Any) -> None:
        runner, client, _ = cli
        client.get_association_labels.return_value = [
            {"category": "HUBSPOT_DEFINED", "typeId": 5, "label": "Primary"},
        ]
        result = runner.invoke(
            main, ["deal", "associate", "201", "--company", "301", "--label", "Nope"]
        )
        assert "Unknown label 'Nope'" in result.output
        client.associate.assert_not_called()

    def test_labels(self, cli: Any) -> None:
        runner, client, _ = cli
        client.get_association_labels.side_effect = [
            [{"category": "HUBSPOT_DEFINED", "typeId": 5, "label": "Primary"}],
            [{"category": "USER_DEFINED", "typeId": 40, "label": "Champion"}],
        ]
        result = runner.invoke(main, ["deal", "labels"])
        assert result.exit_code == 0
        assert "Primary" in result.output
        assert "Champion" in result.output


class TestAuthCommands:
    def test_login_validates_entered_token(self, cli: Any) -> None:
        runner, client, config = cli
        client.get_me.return_value = {"portalId": 123}
        with patch(
            "hubspotctl.commands.auth.HubSpotClient", return_value=client
        ) as client_factory:
            result = runner.invoke(main, ["auth", "login"], input="new-key\n")

        assert result.exit_code == 0
        assert "new-key" not in result.output
        assert "portal ID: 123" in result.output
        client_factory.assert_called_once_with("new-key")
        config.set_token.assert_called_once_with("new-key")

    def test_login_does_not_save_rejected_token(self, cli: Any) -> None:
        runner, client, config = cli
        client.get_me.side_effect = RuntimeError("Rejected token")
        with patch("hubspotctl.commands.auth.HubSpotClient", return_value=client):
            result = runner.invoke(main, ["auth", "login", "--token", "bad-key"])

        assert result.exit_code == 1
        assert "Authentication failed" in result.output
        config.set_token.assert_not_called()

    def test_status_not_configured(self, cli: Any) -> None:
        runner, _, config = cli
        config.is_configured.return_value = False
        result = runner.invoke(main, ["auth", "status"])
        assert result.exit_code == 1
        assert "Not authenticated" in result.output

    def test_logout(self, cli: Any) -> None:
        runner, _, _ = cli
        with patch("keyring.delete_password"):
            result = runner.invoke(main, ["auth", "logout"])
        assert result.exit_code == 0
        assert "Credentials removed" in result.output


class TestOutputFormats:
    def test_csv(self, cli: Any, mock_contacts: list[dict]) -> None:
        runner, client, _ = cli
        client.list_contacts.return_value = {"results": mock_contacts}
        result = runner.invoke(main, ["--format", "csv", "contact", "list"])
        assert result.exit_code == 0
        assert "john@example.com" in result.output

    def test_plain(self, cli: Any, mock_contacts: list[dict]) -> None:
        runner, client, _ = cli
        client.list_contacts.return_value = {"results": mock_contacts}
        result = runner.invoke(main, ["--format", "plain", "contact", "list"])
        assert result.exit_code == 0
        assert "John" in result.output


class TestEmailCommands:
    def test_add_email(self, cli: Any) -> None:
        runner, client, _ = cli
        client.add_email.return_value = {"id": "601", "properties": {}}
        result = runner.invoke(
            main,
            [
                "contact",
                "add-email",
                "101",
                "--subject",
                "Follow-up",
                "--body",
                "Hi John",
                "--from",
                "me@example.com",
                "--to",
                "john@example.com",
                "--timestamp",
                "2026-09-01T10:00:00+00:00",
            ],
        )
        assert result.exit_code == 0
        assert "Logged email 601 on contact 101" in result.output
        object_type, object_id, props = client.add_email.call_args[0]
        assert (object_type, object_id) == ("contacts", "101")
        assert props["hs_email_subject"] == "Follow-up"
        assert props["hs_email_text"] == "Hi John"
        assert props["hs_email_direction"] == "EMAIL"
        assert props["hs_email_status"] == "SENT"
        assert props["hs_timestamp"] == "1788256800000"
        headers = json.loads(props["hs_email_headers"])
        assert headers["from"] == {"email": "me@example.com"}
        assert headers["to"] == [{"email": "john@example.com"}]

    def test_add_email_html_from_stdin(self, cli: Any) -> None:
        runner, client, _ = cli
        client.add_email.return_value = {"id": "602", "properties": {}}
        result = runner.invoke(
            main,
            [
                "deal",
                "add-email",
                "201",
                "-s",
                "Offer",
                "--body-file",
                "-",
                "--html",
                "--direction",
                "incoming",
            ],
            input="<p>Hello</p><p>World</p>",
        )
        assert result.exit_code == 0
        object_type, _, props = client.add_email.call_args[0]
        assert object_type == "deals"
        assert props["hs_email_html"] == "<p>Hello</p><p>World</p>"
        assert props["hs_email_text"] == "Hello\nWorld"
        assert props["hs_email_direction"] == "INCOMING_EMAIL"

    def test_add_email_requires_body(self, cli: Any) -> None:
        runner, client, _ = cli
        result = runner.invoke(main, ["company", "add-email", "301", "-s", "Hi"])
        assert "Specify exactly one of --body or --body-file" in result.output
        client.add_email.assert_not_called()

    def test_emails(self, cli: Any) -> None:
        runner, client, _ = cli
        client.list_emails.return_value = [
            {
                "id": "601",
                "properties": {
                    "hs_timestamp": "2026-09-01T10:00:00Z",
                    "hs_email_direction": "INCOMING_EMAIL",
                    "hs_email_subject": "Re: Offer",
                    "hs_email_from_email": "john@example.com",
                    "hs_email_to_email": "a@example.com;b@example.com",
                },
            }
        ]
        result = runner.invoke(main, ["--format", "json", "company", "emails", "301"])
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert data[0]["direction"] == "incoming"
        assert data[0]["to"] == "a@example.com, b@example.com"
        client.list_emails.assert_called_once_with("companies", "301")

    def test_show_email(self, cli: Any) -> None:
        runner, client, _ = cli
        client.get_email.return_value = {
            "id": "601",
            "properties": {"hs_email_subject": "Offer", "hs_email_html": "<b>Hi</b>"},
        }
        result = runner.invoke(main, ["--format", "plain", "deal", "show-email", "601"])
        assert result.exit_code == 0
        assert "Subject: Offer" in result.output
        assert "Hi" in result.output

    def test_delete_email(self, cli: Any) -> None:
        runner, client, _ = cli
        result = runner.invoke(main, ["contact", "delete-email", "601", "--yes"])
        assert result.exit_code == 0
        client.delete_email.assert_called_once_with("601")


class TestPropertyCommands:
    PROPERTIES = [
        {
            "name": "hs_legal_basis",
            "label": "Legal basis for processing contact's data",
            "type": "enumeration",
            "fieldType": "checkbox",
            "groupName": "emailinformation",
            "hubspotDefined": True,
            "options": [
                {"value": "Legitimate interest – prospect/lead", "label": "Lead"},
                {"value": "Retired", "label": "Retired", "hidden": True},
            ],
        },
        {
            "name": "newsletter",
            "label": "Newsletter",
            "type": "enumeration",
            "groupName": "contactinformation",
            "hubspotDefined": False,
        },
        {"name": "hs_secret", "label": "Secret", "hidden": True},
    ]

    def test_properties_filters(self, cli: Any) -> None:
        runner, client, _ = cli
        client.list_properties.return_value = self.PROPERTIES
        result = runner.invoke(
            main, ["--format", "json", "contact", "properties", "--custom"]
        )
        assert result.exit_code == 0
        assert [p["name"] for p in json.loads(result.output)] == ["newsletter"]
        client.list_properties.assert_called_once_with("contacts")

    def test_properties_search_hides_hidden(self, cli: Any) -> None:
        runner, client, _ = cli
        client.list_properties.return_value = self.PROPERTIES
        result = runner.invoke(
            main, ["--format", "json", "deal", "properties", "--search", "s"]
        )
        names = [p["name"] for p in json.loads(result.output)]
        assert names == ["hs_legal_basis", "newsletter"]

    def test_property_shows_visible_options(self, cli: Any) -> None:
        runner, client, _ = cli
        client.get_property.return_value = self.PROPERTIES[0]
        result = runner.invoke(
            main, ["--format", "json", "contact", "property", "hs_legal_basis"]
        )
        assert result.exit_code == 0
        data = json.loads(result.output)
        assert data["options"] == [
            {"value": "Legitimate interest – prospect/lead", "label": "Lead"}
        ]
        client.get_property.assert_called_once_with("contacts", "hs_legal_basis")

    def test_create_hints_missing_property(self, cli: Any) -> None:
        runner, client, _ = cli
        error = HubSpotAPIError.__new__(HubSpotAPIError)
        Exception.__init__(error, "HTTP 400 VALIDATION_ERROR: missing")
        error.missing_properties = ["hs_legal_basis"]
        client.create_contact.side_effect = error
        result = runner.invoke(main, ["contact", "create", "--email", "a@b.com"])
        output = " ".join(result.output.split())  # Rich wraps at 80 columns
        assert "Failed to create contact: HTTP 400 VALIDATION_ERROR" in output
        assert "hubspotctl contact property hs_legal_basis" in output
