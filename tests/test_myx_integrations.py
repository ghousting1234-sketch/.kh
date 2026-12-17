from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import myx_integrations as integrations


class MyxIntegrationsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.old_path = integrations.db.DB_PATH
        integrations.db.DB_PATH = Path(self.temp.name) / "integrations-test.sqlite3"
        integrations.ensure_schema()

    def tearDown(self) -> None:
        integrations.db.DB_PATH = self.old_path
        self.temp.cleanup()

    def test_only_allowlisted_github_repositories_are_supported(self):
        self.assertTrue(integrations.is_allowed_github_repository("ghousting1234-sketch/.kh"))
        self.assertTrue(integrations.is_allowed_github_repository("ghousting1234-sketch/codenexus-discord-bot"))
        self.assertFalse(integrations.is_allowed_github_repository("someone/private-repository"))

    def test_connector_status_exposes_configuration_flags_not_secrets(self):
        with patch.dict(os.environ, {
            "MYX_GITHUB_TOKEN": "github-secret-must-not-leak",
            "MYX_RAILWAY_API_TOKEN": "railway-secret-must-not-leak",
            "MYX_RAILWAY_API_URL": "https://backboard.railway.app/graphql/v2",
        }, clear=True):
            status = integrations.connector_status()
        rendered = repr(status)
        self.assertNotIn("github-secret-must-not-leak", rendered)
        self.assertNotIn("railway-secret-must-not-leak", rendered)
        self.assertTrue(status[0]["credential_configured"])
        self.assertTrue(status[1]["credential_configured"])
        self.assertTrue(status[1]["endpoint_configured"])
        self.assertFalse(status[0]["write_operations"])
        self.assertFalse(status[1]["write_operations"])

    def test_railway_endpoint_must_use_https_and_allowlisted_host(self):
        with patch.dict(os.environ, {
            "MYX_RAILWAY_API_TOKEN": "secret",
            "MYX_RAILWAY_API_URL": "http://backboard.railway.app/graphql/v2",
        }, clear=True):
            self.assertEqual(integrations._railway_url(), "")
        with patch.dict(os.environ, {
            "MYX_RAILWAY_API_TOKEN": "secret",
            "MYX_RAILWAY_API_URL": "https://example.invalid/graphql",
        }, clear=True):
            self.assertEqual(integrations._railway_url(), "")
        with patch.dict(os.environ, {
            "MYX_RAILWAY_API_TOKEN": "secret",
            "MYX_RAILWAY_API_URL": "https://backboard.railway.app/graphql/v2",
        }, clear=True):
            self.assertEqual(integrations._railway_url(), "https://backboard.railway.app/graphql/v2")

    def test_railway_missing_credentials_fails_closed(self):
        with patch.dict(os.environ, {}, clear=True):
            result = __import__("asyncio").run(integrations.check_railway(10, 100))
        self.assertEqual(result["status"], "credential_missing")
        self.assertFalse(result["write_operations"])

    def test_check_history_is_isolated_by_user_and_guild(self):
        integrations._record(10, 100, "github", "repo-a", "reachable", "Read-only check", 42)
        integrations._record(10, 101, "railway", "account", "validated", "Identity checked", 31)
        integrations._record(11, 100, "github", "repo-b", "reachable", "Read-only check", 20)
        rows = integrations.list_checks(10, 100)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["target"], "repo-a")
        self.assertEqual(integrations.list_checks(11, 100)[0]["target"], "repo-b")

    def test_only_known_providers_are_checkable(self):
        self.assertEqual(integrations.check_provider_allowed("GitHub"), "github")
        self.assertEqual(integrations.check_provider_allowed("RAILWAY"), "railway")
        with self.assertRaises(integrations.IntegrationError):
            integrations.check_provider_allowed("unknown")


if __name__ == "__main__":
    unittest.main()
