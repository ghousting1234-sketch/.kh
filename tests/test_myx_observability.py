from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import frs_database as db
import myx_control_plane
import myx_integrations
import myx_agents
import myx_observability


class MyxObservabilityTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.old_path = db.DB_PATH
        db.DB_PATH = Path(self.temp.name) / "observability-test.sqlite3"
        myx_control_plane.ensure_schema()
        myx_agents.ensure_schema()
        myx_integrations.ensure_schema()
        myx_observability.ensure_schema()

    def tearDown(self) -> None:
        db.DB_PATH = self.old_path
        self.temp.cleanup()

    def test_trace_ids_are_random_hex_identifiers(self):
        first = myx_observability.new_trace_id()
        second = myx_observability.new_trace_id()
        self.assertEqual(len(first), 32)
        self.assertNotEqual(first, second)
        self.assertTrue(all(char in "0123456789abcdef" for char in first))

    def test_events_are_scoped_to_guild_and_include_only_safe_metadata(self):
        trace = myx_observability.new_trace_id()
        myx_observability.record_event(
            10, 100, trace, "myx_web", "api_request", "success", 27, "post_tasks_create"
        )
        myx_observability.record_event(
            10, 100, trace, "agent_architect", "run", "failure", 250, "agent_failed"
        )
        myx_observability.record_event(
            10, 101, myx_observability.new_trace_id(), "myx_web", "api_request", "success", 10, "get_dashboard"
        )
        result = myx_observability.overview(10)
        self.assertEqual(result["totals"]["events"], 3)
        self.assertEqual(result["totals"]["failures"], 1)
        self.assertEqual(len(result["services"]), 2)
        self.assertIn(trace, [item["trace_id"] for item in result["recent_events"]])
        self.assertNotIn("owner_id", result["recent_events"][0])
        self.assertNotIn("prompt", repr(result))
        self.assertNotIn("output", repr(result))

    def test_overview_aggregates_control_plane_tasks_without_exposing_goal(self):
        myx_control_plane.create_task(
            10, 100,
            title="Tarefa observável",
            goal="Objetivo privado que não deve aparecer no dashboard",
            task_type="general",
            scope=["Não executar alterações"],
            plan=["Inspecionar"],
            risks=[],
        )
        result = myx_observability.overview(10)
        self.assertEqual(result["tasks"]["draft"], 1)
        self.assertNotIn("Objetivo privado", repr(result))
        self.assertNotIn("owner_id", repr(result))

    def test_overview_aggregates_agent_and_integration_status(self):
        with db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO myx_agent_runs(
                    guild_id,owner_id,trace_id,agent_id,instruction,output,status,duration_ms
                ) VALUES(10,100,?,'architect','instrução privada','saída privada','succeeded',80)
                """,
                (myx_observability.new_trace_id(),),
            )
        myx_integrations._record(
            10, 100, "github", "ghousting1234-sketch/.kh", "reachable",
            "Metadados consultados.", 33
        )
        result = myx_observability.overview(10)
        self.assertEqual(result["agents"][0]["agent_id"], "architect")
        self.assertEqual(result["agents"][0]["runs"], 1)
        self.assertEqual(result["integrations"][0]["provider"], "github")
        self.assertNotIn("instrução privada", repr(result))
        self.assertNotIn("saída privada", repr(result))

    def test_event_names_and_statuses_are_validated(self):
        trace = myx_observability.new_trace_id()
        with self.assertRaises(ValueError):
            myx_observability.record_event(10, 100, "bad", "myx_web", "api_request", "success")
        with self.assertRaises(ValueError):
            myx_observability.record_event(10, 100, trace, "invalid service", "api_request", "success")
        with self.assertRaises(ValueError):
            myx_observability.record_event(10, 100, trace, "myx_web", "api_request", "unknown")
        with self.assertRaises(ValueError):
            myx_observability.record_event(10, 100, trace, "myx_web", "api_request", "success", 2, "x" * 161)

    def test_window_is_bounded(self):
        result = myx_observability.overview(10, window_hours=999)
        self.assertEqual(result["window_hours"], 168)
        result = myx_observability.overview(10, window_hours=0)
        self.assertEqual(result["window_hours"], 1)


if __name__ == "__main__":
    unittest.main()
