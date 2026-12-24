from __future__ import annotations

import asyncio
import importlib
import os
import tempfile
import io
import zipfile
import base64
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch
from app.neural.reasoning import TaskPlan, PlanStep
from app.neural.core import NeuralReply
from app.neural.providers import ModelBusyError

from fastapi.testclient import TestClient


class JarvisCoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="jarvis-core-tests-")
        patcher = patch.dict(os.environ, {"JARVIS_DATA_DIR": cls.temp.name}, clear=False)
        patcher.start()
        cls.addClassCleanup(patcher.stop)
        import app.main as core
        importlib.reload(core)
        cls.core = core
        cls.client = TestClient(core.app)
        cls.client.__enter__()
        cls.addClassCleanup(cls.client.__exit__, None, None, None)
        cls.client.get("/health")  # trigger lifespan initialization

    def setUp(self):
        # Each test starts with a clean test database; production data is never touched.
        with self.core.db() as con:
            for table in ("messages", "memories", "device_keys", "devices", "audit_events", "rate_limits", "control_config"):
                con.execute(f"DELETE FROM {table}")

    def test_stream_emits_progress_heartbeats_while_waiting_for_model_tokens(self):
        async def scenario():
            async def delayed_events():
                yield {"type": "meta", "mode": "fast"}
                await asyncio.sleep(0.035)
                yield {"type": "token", "content": "olá"}
                yield {"type": "done"}

            return [event async for event in self.core.stream_with_heartbeats(delayed_events(), interval_seconds=0.01)]

        events = asyncio.run(scenario())
        self.assertEqual(events[0]["type"], "meta")
        self.assertGreaterEqual(sum(event["type"] == "progress" for event in events), 1)
        self.assertEqual(events[-2]["type"], "token")
        self.assertEqual(events[-1]["type"], "done")
        progress = next(event for event in events if event["type"] == "progress")
        self.assertGreater(progress["elapsed_ms"], 0)
        self.assertNotIn("content", progress)

    def test_public_health_distinguishes_running_api_from_missing_model(self):
        details = {
            "model": "qwen2.5:0.5b",
            "provider_reachable": True,
            "model_installed": False,
            "model_ready": False,
            "provider_status": "model_not_installed",
        }
        with patch.object(type(self.core.NEURAL_CORE), "health_details", new=AsyncMock(return_value=details)):
            response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["status"], "model_not_installed")
        self.assertTrue(body["provider_reachable"])
        self.assertFalse(body["model_installed"])
        self.assertFalse(body["model_ready"])


    def test_model_setup_status_reads_only_known_fields_and_handles_corrupt_files(self):
        with tempfile.TemporaryDirectory(prefix="jarvis-startup-state-") as folder:
            state_path = Path(folder) / "state.json"
            state_path.write_text('{"state":"downloading_model","message":"Baixando modelo","updated_at":"2026-12-23T00:00:00Z","secret":"never-expose"}', encoding="utf-8")
            from app.startup_state import read_model_setup_status
            status = read_model_setup_status(state_path)
            self.assertEqual(status["state"], "downloading_model")
            self.assertEqual(status["message"], "Baixando modelo")
            self.assertNotIn("secret", status)
            state_path.write_text('{broken', encoding="utf-8")
            self.assertEqual(read_model_setup_status(state_path)["state"], "unknown")

    def test_public_health_exposes_safe_cold_start_state_without_claiming_model_ready(self):
        details = {"model": "qwen2.5:0.5b", "provider_reachable": True, "model_installed": False, "model_ready": False, "provider_status": "model_not_installed"}
        with tempfile.TemporaryDirectory(prefix="jarvis-health-startup-") as folder:
            state_path = Path(folder) / "state.json"
            state_path.write_text('{"state":"downloading_model","message":"Baixando modelo","updated_at":"2026-12-23T00:00:00Z"}', encoding="utf-8")
            with patch.dict(os.environ, {"JARVIS_MODEL_SETUP_STATE_FILE": str(state_path)}):
                with patch.object(type(self.core.NEURAL_CORE), "health_details", new=AsyncMock(return_value=details)):
                    response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "downloading_model")
        self.assertEqual(response.json()["model_setup"]["state"], "downloading_model")
        self.assertFalse(response.json()["model_ready"])


    def test_model_setup_status_reads_only_known_fields_and_handles_corrupt_files(self):
        with tempfile.TemporaryDirectory(prefix="jarvis-startup-state-") as folder:
            state_path = Path(folder) / "state.json"
            state_path.write_text('{"state":"downloading_model","message":"Baixando modelo","updated_at":"2026-12-23T00:00:00Z","secret":"never-expose"}', encoding="utf-8")
            from app.startup_state import read_model_setup_status
            status = read_model_setup_status(state_path)
            self.assertEqual(status["state"], "downloading_model")
            self.assertEqual(status["message"], "Baixando modelo")
            self.assertNotIn("secret", status)
            state_path.write_text('{broken', encoding="utf-8")
            self.assertEqual(read_model_setup_status(state_path)["state"], "unknown")

    def test_public_health_exposes_safe_cold_start_state_without_claiming_model_ready(self):
        details = {"model": "qwen2.5:0.5b", "provider_reachable": True, "model_installed": False, "model_ready": False, "provider_status": "model_not_installed"}
        with tempfile.TemporaryDirectory(prefix="jarvis-health-startup-") as folder:
            state_path = Path(folder) / "state.json"
            state_path.write_text('{"state":"downloading_model","message":"Baixando modelo","updated_at":"2026-12-23T00:00:00Z"}', encoding="utf-8")
            with patch.dict(os.environ, {"JARVIS_MODEL_SETUP_STATE_FILE": str(state_path)}):
                with patch.object(type(self.core.NEURAL_CORE), "health_details", new=AsyncMock(return_value=details)):
                    response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "downloading_model")
        self.assertEqual(response.json()["model_setup"]["state"], "downloading_model")
        self.assertFalse(response.json()["model_ready"])

    def test_vision_setup_status_filters_unknown_fields_and_bad_states(self):
        with tempfile.TemporaryDirectory(prefix="jarvis-vision-startup-") as folder:
            state_path = Path(folder) / "vision-state.json"
            state_path.write_text('{"state":"downloading_model","message":"Baixando modelo visual","updated_at":"2026-12-23T00:00:00Z","secret":"never-expose"}', encoding="utf-8")
            status = self.core.read_vision_setup_status(state_path)
            self.assertEqual(status["state"], "downloading_model")
            self.assertNotIn("secret", status)
            state_path.write_text('{"state":"bad_state","message":"x"}', encoding="utf-8")
            self.assertEqual(self.core.read_vision_setup_status(state_path)["state"], "not_configured")

    def test_jpeg_dimensions_rejects_images_without_a_frame_header(self):
        self.assertIsNone(self.core.jpeg_dimensions(b"\xff\xd8\xffnot-a-jpeg\xff\xd9"))
        self.assertEqual(self.core.jpeg_dimensions(b"\xff\xd8\xff\xc0\x00\x11\x08\x00\x01\x00\x01\x03\x01\x11\x00\x02\x11\x00\x03\x11\x00\xff\xd9"), (1, 1))

    def test_screen_frame_requires_configured_vision_model_and_is_ephemeral(self):
        code = self.core.PAIRING_CODE
        paired = self.client.post("/v1/pair", json={"pairing_code": code, "device_id": "screen-device-001"})
        self.assertEqual(paired.status_code, 200, paired.text)
        headers = {"Authorization": f"Bearer {paired.json()['device_token']}", "X-Device-ID": "screen-device-001"}
        jpeg = b"\xff\xd8\xff\xc0\x00\x11\x08\x00\x01\x00\x01\x03\x01\x11\x00\x02\x11\x00\x03\x11\x00\xff\xd9"
        encoded = base64.b64encode(jpeg).decode("ascii")

        not_configured = self.client.post("/v1/vision/frame", headers=headers, json={
            "device_id": "screen-device-001", "image_base64": encoded
        })
        self.assertEqual(not_configured.status_code, 503)

        class _VisionProvider:
            model_name = "qwen2.5vl:3b"
            async def diagnostics(self):
                return {"model_ready": True}

        with patch.object(self.core, "VISION_MODEL_PROVIDER", _VisionProvider()):
            received = self.client.post("/v1/vision/frame", headers=headers, json={
                "device_id": "screen-device-001", "image_base64": encoded
            })
        self.assertEqual(received.status_code, 200, received.text)
        self.assertEqual(received.json()["status"], "received")
        self.assertIn("screen-device-001", self.core.SCREEN_FRAMES)
        self.assertEqual(self.core.SCREEN_FRAMES["screen-device-001"][0], encoded)

        stopped = self.client.post("/v1/vision/stop", headers=headers, json={"device_id": "screen-device-001"})
        self.assertEqual(stopped.status_code, 200, stopped.text)
        self.assertNotIn("screen-device-001", self.core.SCREEN_FRAMES)

    def test_chat_attaches_latest_screen_only_when_user_opted_in(self):
        paired = self.client.post("/v1/pair", json={
            "pairing_code": self.core.PAIRING_CODE,
            "device_id": "screen-chat-device-001",
        })
        token = paired.json()["device_token"]
        headers = {"Authorization": f"Bearer {token}", "X-Device-ID": "screen-chat-device-001"}
        jpeg = b"\xff\xd8\xff\xc0\x00\x11\x08\x00\x01\x00\x01\x03\x01\x11\x00\x02\x11\x00\x03\x11\x00\xff\xd9"
        encoded = base64.b64encode(jpeg).decode("ascii")

        class _VisionProvider:
            model_name = "qwen2.5vl:3b"
            async def diagnostics(self):
                return {"model_ready": True}

        with patch.object(self.core, "VISION_MODEL_PROVIDER", _VisionProvider()):
            uploaded = self.client.post("/v1/vision/frame", headers=headers, json={
                "device_id": "screen-chat-device-001", "image_base64": encoded
            })
        self.assertEqual(uploaded.status_code, 200, uploaded.text)

        reply = NeuralReply(
            content="Vejo a janela do Roblox.", model="qwen2.5vl:3b", mode="fast",
            elapsed_ms=250, queue_wait_ms=2, max_tokens=128,
        )
        with patch.object(self.core, "query_model", new=AsyncMock(return_value=reply)) as query:
            response = self.client.post("/v1/chat", headers=headers, json={
                "device_id": "screen-chat-device-001", "message": "O que aparece na tela?", "include_screen": True
            })
        self.assertEqual(response.status_code, 200, response.text)
        query.assert_awaited_once_with("screen-chat-device-001", "O que aparece na tela?", screen_image=encoded)

        with patch.object(self.core, "query_model", new=AsyncMock(return_value=reply)) as query_without_screen:
            response = self.client.post("/v1/chat", headers=headers, json={
                "device_id": "screen-chat-device-001", "message": "Responda sem analisar imagem."
            })
        self.assertEqual(response.status_code, 200, response.text)
        query_without_screen.assert_awaited_once_with(
            "screen-chat-device-001", "Responda sem analisar imagem.", screen_image=None
        )

    def test_pairing_code_is_single_use_and_issues_private_device_token(self):
        code = self.core.PAIRING_CODE
        response = self.client.post("/v1/pair", json={"pairing_code": code, "device_id": "test-device-001"})
        self.assertEqual(response.status_code, 200, response.text)
        token = response.json()["device_token"]
        self.assertTrue(token)
        self.assertTrue(response.json().get("key_id"))
        self.assertNotEqual(self.core.PAIRING_CODE, code)
        replay = self.client.post("/v1/pair", json={"pairing_code": code, "device_id": "test-device-002"})
        self.assertEqual(replay.status_code, 403)

    def test_private_memory_is_encrypted_and_searchable_by_device(self):
        code = self.core.PAIRING_CODE
        pair = self.client.post("/v1/pair", json={"pairing_code": code, "device_id": "memory-device-001"})
        token = pair.json()["device_token"]
        headers = {"Authorization": f"Bearer {token}", "X-Device-ID": "memory-device-001"}
        saved = self.client.post("/v1/memory/remember", headers=headers,
                                 json={"content": "O projeto principal chama JARVIS GENESIS", "tag": "project"})
        self.assertEqual(saved.status_code, 200, saved.text)
        found = self.client.get("/v1/memory/search?q=JARVIS GENESIS", headers=headers)
        self.assertEqual(found.status_code, 200, found.text)
        self.assertGreaterEqual(found.json()["count"], 1)
        with self.core.db() as con:
            raw = con.execute("SELECT encrypted_body FROM memories WHERE device_id=?", ("memory-device-001",)).fetchone()[0]
        self.assertNotIn(b"JARVIS GENESIS", raw)

    def test_invalid_device_token_is_rejected(self):
        response = self.client.get("/v1/status", headers={
            "Authorization": "Bearer invalid-token",
            "X-Device-ID": "unknown-device",
        })
        self.assertEqual(response.status_code, 401)

    def test_connector_registry_is_honest_about_authorization(self):
        code = self.core.PAIRING_CODE
        pair = self.client.post("/v1/pair", json={"pairing_code": code, "device_id": "connector-device-001"})
        token = pair.json()["device_token"]
        headers = {"Authorization": f"Bearer {token}", "X-Device-ID": "connector-device-001"}
        result = self.client.get("/v1/connectors", headers=headers)
        self.assertEqual(result.status_code, 200)
        statuses = {item["id"]: item["status"] for item in result.json()["connectors"]}
        self.assertEqual(statuses["github"], "authorization_required")
        self.assertEqual(statuses["railway"], "authorization_required")

    def test_auth_key_lifecycle_create_list_revoke_and_rotate(self):
        code = self.core.PAIRING_CODE
        paired = self.client.post("/v1/auth/pair", json={"pairing_code": code, "device_id": "key-device-001"})
        self.assertEqual(paired.status_code, 200, paired.text)
        first_token = paired.json()["device_token"]
        first_key_id = paired.json()["key_id"]
        headers = {"Authorization": f"Bearer {first_token}", "X-Device-ID": "key-device-001"}

        created = self.client.post("/v1/auth/keys", headers=headers, json={"label": "Backup key"})
        self.assertEqual(created.status_code, 200, created.text)
        second_token = created.json()["api_key"]
        second_key_id = created.json()["key_id"]
        self.assertNotEqual(first_token, second_token)

        listing = self.client.get("/v1/auth/keys", headers=headers)
        self.assertEqual(listing.status_code, 200, listing.text)
        self.assertEqual(listing.json()["count"], 2)

        revoked = self.client.delete(f"/v1/auth/keys/{first_key_id}", headers=headers)
        self.assertEqual(revoked.status_code, 200, revoked.text)
        old_token = self.client.get("/v1/status", headers=headers)
        self.assertEqual(old_token.status_code, 401)

        second_headers = {"Authorization": f"Bearer {second_token}", "X-Device-ID": "key-device-001"}
        rotated = self.client.post("/v1/auth/keys/rotate", headers=second_headers)
        self.assertEqual(rotated.status_code, 200, rotated.text)
        rotated_token = rotated.json()["api_key"]
        self.assertNotEqual(second_token, rotated_token)
        self.assertEqual(self.client.get("/v1/status", headers=second_headers).status_code, 401)
        rotated_headers = {"Authorization": f"Bearer {rotated_token}", "X-Device-ID": "key-device-001"}
        self.assertEqual(self.client.get("/v1/status", headers=rotated_headers).status_code, 200)
        self.assertTrue(second_key_id)

    def test_memory_and_history_can_be_deleted_separately(self):
        code = self.core.PAIRING_CODE
        pair = self.client.post("/v1/pair", json={"pairing_code": code, "device_id": "delete-device-001"})
        token = pair.json()["device_token"]
        headers = {"Authorization": f"Bearer {token}", "X-Device-ID": "delete-device-001"}

        saved = self.client.post("/v1/memory/remember", headers=headers,
                                 json={"content": "Memória independente para teste", "tag": "test"})
        self.assertEqual(saved.status_code, 200, saved.text)
        memory_id = saved.json()["memory_id"]
        deleted = self.client.delete(f"/v1/memory/{memory_id}", headers=headers)
        self.assertEqual(deleted.status_code, 200, deleted.text)
        missing = self.client.delete(f"/v1/memory/{memory_id}", headers=headers)
        self.assertEqual(missing.status_code, 404)

        with self.core.db() as con:
            con.execute("INSERT INTO messages(device_id, role, encrypted_body, created_at) VALUES(?,?,?,?)",
                        ("delete-device-001", "user", self.core.encrypt_text("history test"), 1))
        cleared_memory = self.client.delete("/v1/memory", headers=headers)
        self.assertEqual(cleared_memory.status_code, 200)
        with self.core.db() as con:
            message_count = con.execute("SELECT COUNT(*) FROM messages WHERE device_id=?", ("delete-device-001",)).fetchone()[0]
        self.assertEqual(message_count, 1)
        cleared_history = self.client.delete("/v1/history", headers=headers)
        self.assertEqual(cleared_history.status_code, 200)
        with self.core.db() as con:
            message_count = con.execute("SELECT COUNT(*) FROM messages WHERE device_id=?", ("delete-device-001",)).fetchone()[0]
        self.assertEqual(message_count, 0)

    def test_chat_returns_adaptive_profile_and_latency_metadata(self):
        pair = self.client.post("/v1/pair", json={
            "pairing_code": self.core.PAIRING_CODE,
            "device_id": "adaptive-device-001",
        })
        token = pair.json()["device_token"]
        headers = {"Authorization": f"Bearer {token}", "X-Device-ID": "adaptive-device-001"}
        reply = NeuralReply(
            content="Resposta rápida.", model="qwen2.5:0.5b", mode="fast",
            elapsed_ms=120, queue_wait_ms=3, max_tokens=128,
        )
        with patch.object(type(self.core.NEURAL_CORE), "respond_detailed", new=AsyncMock(return_value=reply)):
            response = self.client.post("/v1/chat", headers=headers, json={
                "device_id": "adaptive-device-001", "message": "Oi"
            })
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["processing_mode"], "fast")
        self.assertEqual(response.json()["elapsed_ms"], 120)
        self.assertEqual(response.json()["max_tokens"], 128)

    def test_chat_stream_requires_auth_and_emits_incremental_sse_events(self):
        pair = self.client.post("/v1/pair", json={
            "pairing_code": self.core.PAIRING_CODE,
            "device_id": "stream-device-001",
        })
        token = pair.json()["device_token"]
        headers = {"Authorization": f"Bearer {token}", "X-Device-ID": "stream-device-001"}
        payload = {"device_id": "stream-device-001", "message": "Responda em partes"}
        self.assertEqual(self.client.post("/v1/chat/stream", json=payload).status_code, 401)

        async def fake_stream(self, device_id, user_text):
            yield {"type": "meta", "mode": "fast", "max_tokens": 128, "queue_wait_ms": 1}
            yield {"type": "token", "content": "Olá"}
            yield {"type": "token", "content": "!"}
            yield {"type": "done", "model": "fake-model", "mode": "fast", "elapsed_ms": 20, "queue_wait_ms": 1, "max_tokens": 128}

        with patch.object(type(self.core.NEURAL_CORE), "stream_detailed", new=fake_stream):
            response = self.client.post("/v1/chat/stream", headers=headers, json=payload)
        self.assertEqual(response.status_code, 200, response.text)
        self.assertTrue(response.headers["content-type"].startswith("text/event-stream"))
        self.assertIn('"type":"meta"', response.text)
        self.assertIn('"content":"Olá"', response.text)
        self.assertIn('"content":"!"', response.text)
        self.assertIn('"type":"done"', response.text)

    def test_chat_reports_busy_queue_instead_of_hanging(self):
        pair = self.client.post("/v1/pair", json={
            "pairing_code": self.core.PAIRING_CODE,
            "device_id": "adaptive-busy-001",
        })
        token = pair.json()["device_token"]
        headers = {"Authorization": f"Bearer {token}", "X-Device-ID": "adaptive-busy-001"}
        with patch.object(type(self.core.NEURAL_CORE), "respond_detailed", new=AsyncMock(side_effect=ModelBusyError("busy"))):
            response = self.client.post("/v1/chat", headers=headers, json={
                "device_id": "adaptive-busy-001", "message": "Oi"
            })
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.headers.get("Retry-After"), "8")

    def test_neural_status_is_authenticated_and_reports_active_provider(self):
        code = self.core.PAIRING_CODE
        paired = self.client.post("/v1/auth/pair", json={"pairing_code": code, "device_id": "neural-device-001"})
        self.assertEqual(paired.status_code, 200, paired.text)
        headers = {
            "Authorization": f"Bearer {paired.json()['device_token']}",
            "X-Device-ID": "neural-device-001",
        }
        self.assertEqual(self.client.get("/v1/neural/status").status_code, 401)
        with patch.object(type(self.core.NEURAL_CORE), "health_details", new=AsyncMock(return_value={
            "model": self.core.NEURAL_CORE.model_name,
            "provider_reachable": True,
            "model_installed": True,
            "model_ready": True,
            "provider_status": "ready",
        })):
            response = self.client.get("/v1/neural/status", headers=headers)
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["provider"], "ollama")
        self.assertEqual(body["core"], "JARVIS GENESIS Neural Core")
        self.assertTrue(body["ready"])
        self.assertIn("bounded_context", body["capabilities"])
        self.assertIn("telemetry", body)
        self.assertEqual(body["telemetry"]["active_generations"], 0)
        self.assertEqual(body["telemetry"]["last_outcome"], "no_requests")
        self.assertIn("inference_telemetry", body["capabilities"])


    def test_reasoning_plan_requires_authentication_and_returns_validated_plan(self):
        self.assertEqual(self.client.post("/v1/reasoning/plan", json={"goal": "Planejar uma tarefa"}).status_code, 401)
        paired = self.client.post("/v1/auth/pair", json={"pairing_code": self.core.PAIRING_CODE, "device_id": "reason-device-001"})
        headers = {"Authorization": f"Bearer {paired.json()['device_token']}", "X-Device-ID": "reason-device-001"}
        plan = TaskPlan(
            objective="Organizar entrega",
            steps=[PlanStep(title="Preparar", action="Preparar arquivos", verification="Arquivos listados")],
            risks=["Dependência externa"],
            completion_criteria=["Arquivos revisados"],
        )
        with patch.object(type(self.core.REASONING_ENGINE), "plan", new=AsyncMock(return_value=plan)):
            response = self.client.post("/v1/reasoning/plan", headers=headers, json={"goal": "Planejar uma entrega", "constraints": ["Não publicar"]})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["version"], "0.5.0")
        self.assertEqual(response.json()["steps"][0]["title"], "Preparar")

    def test_archive_endpoint_builds_zip_without_writing_to_filesystem(self):
        paired = self.client.post("/v1/auth/pair", json={"pairing_code": self.core.PAIRING_CODE, "device_id": "archive-device-001"})
        headers = {"Authorization": f"Bearer {paired.json()['device_token']}", "X-Device-ID": "archive-device-001"}
        response = self.client.post("/v1/archives", headers=headers, json={"files": [
            {"path": "src/main.py", "content": "print('JARVIS')"},
            {"path": "README.txt", "content": "Arquivo de teste"},
        ]})
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.headers["content-type"], "application/zip")
        with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
            self.assertEqual(archive.namelist(), ["src/main.py", "README.txt"])
            self.assertEqual(archive.read("src/main.py"), b"print('JARVIS')")
        self.assertTrue(response.headers.get("x-archive-sha256"))

    def test_archive_endpoint_rejects_path_traversal_and_duplicate_paths(self):
        paired = self.client.post("/v1/auth/pair", json={"pairing_code": self.core.PAIRING_CODE, "device_id": "archive-safe-device"})
        headers = {"Authorization": f"Bearer {paired.json()['device_token']}", "X-Device-ID": "archive-safe-device"}
        traversal = self.client.post("/v1/archives", headers=headers, json={"files": [{"path": "../secrets.txt", "content": "no"}]})
        self.assertEqual(traversal.status_code, 422)
        duplicate = self.client.post("/v1/archives", headers=headers, json={"files": [
            {"path": "same.txt", "content": "first"}, {"path": "same.txt", "content": "second"},
        ]})
        self.assertEqual(duplicate.status_code, 422)

    def test_archive_endpoint_enforces_total_uncompressed_size(self):
        paired = self.client.post("/v1/auth/pair", json={"pairing_code": self.core.PAIRING_CODE, "device_id": "archive-size-device"})
        headers = {"Authorization": f"Bearer {paired.json()['device_token']}", "X-Device-ID": "archive-size-device"}
        response = self.client.post("/v1/archives", headers=headers, json={"files": [
            {"path": f"file-{index}.txt", "content": "x" * 262144} for index in range(6)
        ]})
        self.assertEqual(response.status_code, 413)

    def test_pairing_rate_limit_is_persisted(self):
        ip = "persistent-rate-limit-test"
        for _ in range(6):
            self.core.enforce_pair_rate_limit(ip)
        with self.assertRaises(Exception) as caught:
            self.core.enforce_pair_rate_limit(ip)
        self.assertEqual(getattr(caught.exception, "status_code", None), 429)
        with self.core.db() as con:
            row = con.execute("SELECT attempts FROM rate_limits WHERE scope_key=?",
                              (self.core._rate_scope_hash("pair-ip:" + ip),)).fetchone()
        self.assertEqual(row["attempts"], 6)


if __name__ == "__main__":
    unittest.main()
