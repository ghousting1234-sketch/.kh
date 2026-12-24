from __future__ import annotations

import asyncio
import importlib
import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

import httpx

from app.neural.providers import OpenAICompatibleProvider


class OpenAICompatibleProviderTests(unittest.TestCase):
    def test_converts_ephemeral_screen_image_to_openai_image_url(self):
        messages = OpenAICompatibleProvider._messages([
            {"role": "user", "content": "O que aparece?", "images": ["YWJj"]}
        ])
        self.assertEqual(messages[0]["role"], "user")
        self.assertEqual(messages[0]["content"][0], {"type": "text", "text": "O que aparece?"})
        self.assertEqual(
            messages[0]["content"][1]["image_url"]["url"],
            "data:image/jpeg;base64,YWJj",
        )

    def test_generate_reads_chat_completion_and_sends_auth_header(self):
        seen = {}

        async def handler(request: httpx.Request) -> httpx.Response:
            seen["auth"] = request.headers.get("Authorization")
            seen["payload"] = json.loads(request.content)
            return httpx.Response(200, json={"model": "vision-chat", "choices": [{"message": {"content": "Resposta validada"}}]})

        async def scenario():
            provider = OpenAICompatibleProvider(
                "https://api.example.com/v1", "vision-chat", "secret-key",
                transport=httpx.MockTransport(handler),
            )
            return await provider.generate(
                [{"role": "user", "content": "Oi"}],
                temperature=0.4, context_window=2048, max_tokens=99,
            )

        reply = asyncio.run(scenario())
        self.assertEqual(reply.content, "Resposta validada")
        self.assertEqual(reply.model, "vision-chat")
        self.assertEqual(seen["auth"], "Bearer secret-key")
        self.assertEqual(seen["payload"]["max_tokens"], 99)

    def test_diagnostics_requires_the_exact_model_in_catalog(self):
        async def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json={"data": [{"id": "other-model"}]})

        async def scenario():
            provider = OpenAICompatibleProvider(
                "https://api.example.com/v1", "missing-model", "secret-key",
                transport=httpx.MockTransport(handler),
            )
            return await provider.diagnostics()

        details = asyncio.run(scenario())
        self.assertTrue(details["provider_reachable"])
        self.assertFalse(details["model_ready"])
        self.assertEqual(details["provider_status"], "configured_model_not_found")

    def test_list_models_returns_only_catalog_ids_and_uses_bearer_auth(self):
        seen = {}
        async def handler(request: httpx.Request) -> httpx.Response:
            seen["auth"] = request.headers.get("Authorization")
            return httpx.Response(200, json={"data": [{"id": "vendor/opus-5.6"}, {"id": "vendor/fable-5.2"}]})
        async def scenario():
            provider = OpenAICompatibleProvider(
                "https://api.example.com/v1", "catalog-probe", "sk-test-secret",
                transport=httpx.MockTransport(handler),
            )
            return await provider.list_models()
        models = asyncio.run(scenario())
        self.assertEqual(models, ["vendor/fable-5.2", "vendor/opus-5.6"])
        self.assertEqual(seen["auth"], "Bearer sk-test-secret")
        self.assertNotIn("sk-test-secret", json.dumps(models))

    def test_stream_parses_server_sent_events(self):
        async def handler(request: httpx.Request) -> httpx.Response:
            body = (
                'data: {"choices":[{"delta":{"content":"olá"}}]}\n\n'
                'data: {"choices":[{"delta":{"content":" mundo"}}]}\n\n'
                'data: [DONE]\n\n'
            )
            return httpx.Response(200, text=body, headers={"content-type": "text/event-stream"})

        async def scenario():
            provider = OpenAICompatibleProvider(
                "https://api.example.com/v1", "test-model", "secret-key",
                transport=httpx.MockTransport(handler),
            )
            return [part async for part in provider.generate_stream(
                [{"role": "user", "content": "Oi"}],
                temperature=0.2, context_window=1024, max_tokens=50,
            )]

        parts = asyncio.run(scenario())
        self.assertEqual(parts, ["olá", " mundo"])


class ControlCenterApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="jarvis-control-tests-")
        cls.env = patch.dict(os.environ, {"JARVIS_DATA_DIR": cls.temp.name}, clear=False)
        cls.env.start()
        import app.main as main
        cls.main = importlib.reload(main)
        from fastapi.testclient import TestClient
        cls.client = TestClient(cls.main.app)
        cls.client.__enter__()
        cls.addClassCleanup(cls.client.__exit__, None, None, None)
        cls.addClassCleanup(cls.env.stop)
        cls.client.get("/health")

    def setUp(self):
        with self.main.db() as con:
            con.execute("DELETE FROM control_config")
        self.main.NEURAL_CORE.provider = self.main.MODEL_PROVIDER
        self.main.NEURAL_CORE.vision_provider = self.main.VISION_MODEL_PROVIDER
        self.main.REASONING_ENGINE.provider = self.main.MODEL_PROVIDER
        self.main._apply_settings(self.main.asdict(self.main.NEURAL_SETTINGS), persist=False)

    def test_control_api_fails_closed_without_admin_secret(self):
        with patch.dict(os.environ, {"JARVIS_CONTROL_TOKEN": ""}):
            response = self.client.get("/v1/control/overview")
        self.assertEqual(response.status_code, 503)

    def test_admin_token_authenticates_and_overview_never_contains_api_secret(self):
        secret = "x" * 48
        with patch.dict(os.environ, {"JARVIS_CONTROL_TOKEN": secret}):
            response = self.client.get("/v1/control/overview", headers={"Authorization": f"Bearer {secret}"})
        self.assertEqual(response.status_code, 200)
        serialized = json.dumps(response.json()).lower()
        self.assertNotIn("secret-key", serialized)
        self.assertNotIn('"api_key":', serialized)

    def test_settings_validation_rejects_unsafe_queue_size_and_applies_safe_values(self):
        secret = "s" * 48
        headers = {"Authorization": f"Bearer {secret}"}
        with patch.dict(os.environ, {"JARVIS_CONTROL_TOKEN": secret}):
            invalid = self.client.put("/v1/control/settings", headers=headers, json={"max_pending_requests": 5})
            valid = self.client.put("/v1/control/settings", headers=headers, json={"max_pending_requests": 1, "deep_max_tokens": 1024})
        self.assertEqual(invalid.status_code, 422)
        self.assertEqual(valid.status_code, 200)
        self.assertEqual(valid.json()["settings"]["max_pending_requests"], 1)
        self.assertEqual(valid.json()["settings"]["deep_max_tokens"], 1024)
        stored = self.main.read_control_config("settings")
        self.assertEqual(stored["deep_max_tokens"], 1024)

    def test_admin_can_rotate_one_time_pairing_code_and_old_code_is_invalidated(self):
        secret = "pairing-admin-" + "p" * 40
        headers = {"Authorization": f"Bearer {secret}"}
        with patch.dict(os.environ, {"JARVIS_CONTROL_TOKEN": secret}):
            denied = self.client.post("/v1/control/pairing-code", json={})
            generated = self.client.post("/v1/control/pairing-code", headers=headers, json={})
            code = generated.json()["pairing_code"]
            self.assertEqual(self.main.PAIRING_CODE, code)
            self.assertEqual(self.main.PAIRING_CODE_PATH.read_text(encoding="utf-8"), code)
            self.assertEqual(self.main.PAIRING_CODE_PATH.stat().st_mode & 0o777, 0o600)
            rotated = self.client.post("/v1/control/pairing-code", headers=headers, json={})
            self.assertEqual(rotated.status_code, 200)
            self.assertNotEqual(self.main.PAIRING_CODE, code)
        self.assertEqual(denied.status_code, 401)
        self.assertEqual(generated.status_code, 200)
        self.assertTrue(generated.json()["one_time"])
        self.assertEqual(generated.json()["pairing_code"], code)

    def test_admin_can_revoke_all_devices_free_slots_and_preserve_history(self):
        secret = "revoke-admin-" + "r" * 40
        headers = {"Authorization": f"Bearer {secret}"}
        now = int(time.time())
        with self.main.db() as con:
            con.execute("INSERT INTO devices(device_id,token_hash,created_at,last_seen) VALUES(?,?,?,?)", ("device-old-0001", "legacyhash", now, now))
            con.execute("INSERT INTO device_keys(key_id,device_id,token_hash,token_prefix,label,created_at,last_used,revoked_at) VALUES(?,?,?,?,?,?,?,NULL)", ("key-old-0001", "device-old-0001", "digest-old", "prefix", "old phone", now, now))
            con.execute("INSERT INTO messages(device_id,role,encrypted_body,created_at) VALUES(?,?,?,?)", ("device-old-0001", "user", self.main.encrypt_text("keep this history"), now))
            con.execute("INSERT INTO memories(device_id,tag,encrypted_body,created_at) VALUES(?,?,?,?)", ("device-old-0001", "general", self.main.encrypt_text("keep this memory"), now))
        with patch.dict(os.environ, {"JARVIS_CONTROL_TOKEN": secret}):
            denied = self.client.post("/v1/control/devices/revoke-all")
            response = self.client.post("/v1/control/devices/revoke-all", headers=headers)
        self.assertEqual(denied.status_code, 401)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["devices_removed"], 1)
        self.assertEqual(response.json()["keys_revoked"], 1)
        self.assertTrue(response.json()["data_preserved"])
        with self.main.db() as con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM devices").fetchone()[0], 0)
            self.assertIsNotNone(con.execute("SELECT revoked_at FROM device_keys WHERE key_id='key-old-0001'").fetchone()[0])
            self.assertEqual(con.execute("SELECT COUNT(*) FROM messages WHERE device_id='device-old-0001'").fetchone()[0], 1)
            self.assertEqual(con.execute("SELECT COUNT(*) FROM memories WHERE device_id='device-old-0001'").fetchone()[0], 1)

    def test_pairing_code_generation_fails_closed_without_admin_token(self):
        with patch.dict(os.environ, {"JARVIS_CONTROL_TOKEN": ""}):
            response = self.client.post("/v1/control/pairing-code", json={})
        self.assertEqual(response.status_code, 503)

    def test_external_provider_secret_is_encrypted_and_never_returned(self):
        from app.neural.providers import OpenAICompatibleProvider
        secret = "admin-" + "a" * 44
        api_secret = "provider-secret-value-should-never-be-visible"
        headers = {"Authorization": f"Bearer {secret}"}
        diagnostics = {"provider_reachable": True, "model_installed": True, "model_ready": True, "provider_status": "ready"}
        payload = {
            "provider": "openai_compatible",
            "base_url": "https://api.example.com/v1",
            "model": "vision-chat",
            "api_key": api_secret,
            "vision_enabled": True,
            "vision_model": "",
        }
        with patch.dict(os.environ, {"JARVIS_CONTROL_TOKEN": secret}):
            with patch.object(OpenAICompatibleProvider, "diagnostics", new=AsyncMock(return_value=diagnostics)):
                response = self.client.put("/v1/control/provider", headers=headers, json=payload)
                overview = self.client.get("/v1/control/overview", headers=headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(overview.status_code, 200)
        self.assertTrue(response.json()["provider"]["api_key_configured"])
        serialized = json.dumps(response.json()) + json.dumps(overview.json())
        self.assertNotIn(api_secret, serialized)
        with self.main.db() as con:
            row = con.execute("SELECT encrypted_value FROM control_config WHERE config_key='provider'").fetchone()
        self.assertIsNotNone(row)
        self.assertNotIn(api_secret.encode(), bytes(row["encrypted_value"]))
        self.assertEqual(self.main.read_control_config("provider")["api_key"], api_secret)

    def test_provider_test_endpoint_does_not_run_a_generation(self):
        from app.neural.providers import OpenAICompatibleProvider
        secret = "b" * 48
        payload = {
            "provider": "openai_compatible",
            "base_url": "https://api.example.com/v1",
            "model": "chat-model",
            "api_key": "provider-secret-test",
            "vision_enabled": False,
        }
        with patch.dict(os.environ, {"JARVIS_CONTROL_TOKEN": secret}):
            with patch.object(OpenAICompatibleProvider, "diagnostics", new=AsyncMock(return_value={"provider_reachable": True, "model_installed": True, "model_ready": True, "provider_status": "ready"})):
                response = self.client.post("/v1/control/provider/test", headers={"Authorization": f"Bearer {secret}"}, json=payload)
        self.assertEqual(response.status_code, 200)
        self.assertIn("não executa geração", response.json()["note"])
        self.assertNotIn("provider-secret-test", response.text)


    def _paired_device_headers(self, device_id="turbo-device-001"):
        now = int(time.time())
        with self.main.db() as con:
            con.execute(
                "INSERT OR IGNORE INTO devices(device_id,token_hash,created_at,last_seen) VALUES(?,?,?,?)",
                (device_id, "pending", now, now),
            )
            _key_id, token = self.main.issue_device_key(con, device_id, "TurboRouter test device")
            con.execute("UPDATE devices SET token_hash=? WHERE device_id=?", (self.main.token_digest(token), device_id))
        return {"Authorization": f"Bearer {token}", "X-Device-ID": device_id}

    def test_turborouter_requires_paired_device_and_never_exposes_secret(self):
        headers = self._paired_device_headers()
        api_secret = "sk-test-turborouter-key-never-return-this"
        diagnostics = {"provider_reachable": True, "model_installed": True, "model_ready": True, "provider_status": "ready"}
        response = self.client.post(
                "/v1/device/turborouter/connect",
                headers=headers,
                json={"api_key": api_secret, "model_family": "fable"},
            )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["model"], "claude-fable-5")
        serialized = response.text + self.client.get("/v1/device/turborouter", headers=headers).text
        self.assertNotIn(api_secret, serialized)
        self.assertTrue(response.json()["api_key_configured"])
        stored = self.main.read_control_config("provider")
        self.assertEqual(stored["api_key"], api_secret)
        self.assertEqual(stored["base_url"], "https://turborouter.net/v1")
        self.assertEqual(stored["provider_label"], "TurboRouter")
        with self.main.db() as con:
            row = con.execute("SELECT encrypted_value FROM control_config WHERE config_key='provider'").fetchone()
        self.assertNotIn(api_secret.encode(), bytes(row["encrypted_value"]))

    def test_turborouter_connect_rejects_non_sk_key_without_saving_it(self):
        headers = self._paired_device_headers("turbo-device-002")
        response = self.client.post(
            "/v1/device/turborouter/connect",
            headers=headers,
            json={"api_key": "not-a-valid-key-value", "model_family": "opus"},
        )
        self.assertEqual(response.status_code, 422)
        self.assertIsNone(self.main.read_control_config("provider"))
        self.assertNotIn("not-a-valid-key-value", response.text)

    def test_turborouter_uses_fixed_chat_completions_base_without_catalog_probe(self):
        base_url, model = self.main._find_turborouter_model("sk-test-valid-format", "fable")
        self.assertEqual(base_url, "https://turborouter.net/v1")
        self.assertEqual(model, "claude-fable-5")
        self.assertEqual(self.main._find_turborouter_model("sk-test-valid-format", "opus")[1], "claude-opus-5")

    def test_turborouter_model_switch_reuses_existing_encrypted_key(self):
        headers = self._paired_device_headers("turbo-device-switch")
        secret = "sk-existing-turborouter-secret"
        self.main._apply_provider({
            "provider": "openai_compatible", "base_url": "https://turborouter.net/v1",
            "model": "claude-fable-5", "api_key": secret, "vision_enabled": False,
            "vision_model": "", "provider_label": "TurboRouter", "model_family": "fable",
        }, persist=True)
        response = self.client.post("/v1/device/turborouter/model", headers=headers, json={"model_family": "opus"})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["model"], "claude-opus-5")
        self.assertEqual(self.main.read_control_config("provider")["api_key"], secret)
        self.assertNotIn(secret, response.text)

    def test_turborouter_disconnect_restores_local_provider_and_clears_external_key(self):
        headers = self._paired_device_headers("turbo-device-004")
        secret = "sk-secret-to-clear-on-local-fallback"
        candidate = {
            "provider": "openai_compatible", "base_url": "https://api.example.com/v1",
            "model": "vendor/opus-5.6", "api_key": secret, "vision_enabled": False,
            "vision_model": "", "provider_label": "TurboRouter", "model_family": "opus",
        }
        self.main._apply_provider(candidate, persist=True)
        response = self.client.post("/v1/device/turborouter/disconnect", headers=headers, json={})
        self.assertEqual(response.status_code, 200, response.text)
        saved = self.main.read_control_config("provider")
        self.assertEqual(saved["provider"], "ollama")
        self.assertEqual(saved["api_key"], "")
        self.assertEqual(response.json()["status"], "local_fallback")
        self.assertNotIn(secret, response.text)

    def test_provider_url_rejects_insecure_or_internal_endpoints(self):
        for value in ("http://api.example.com/v1", "https://localhost/v1", "https://127.0.0.1/v1", "https://api.example.com/v1?x=1"):
            with self.subTest(value=value), self.assertRaises(Exception):
                self.main._validate_provider_url(value)
        self.assertEqual(self.main._validate_provider_url("https://api.example.com/v1"), "https://api.example.com/v1")

    def test_control_page_is_available_without_exposing_configuration(self):
        response = self.client.get("/console")
        self.assertEqual(response.status_code, 200)
        self.assertIn("JARVIS GENESIS", response.text)
        self.assertIn("Control Center", response.text)
        self.assertNotIn("JARVIS_CONTROL_TOKEN=", response.text)
        self.assertEqual(response.headers.get("cache-control"), "no-store")


if __name__ == "__main__":
    unittest.main()
