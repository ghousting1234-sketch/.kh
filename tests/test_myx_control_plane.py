from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import myx_control_plane as control


class MyxControlPlaneTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.old_path = control.db.DB_PATH
        control.db.DB_PATH = Path(self.temp.name) / "control-test.sqlite3"
        control.ensure_schema()

    def tearDown(self) -> None:
        control.db.DB_PATH = self.old_path
        self.temp.cleanup()

    def create(self, guild=10, owner=100):
        return control.create_task(
            guild, owner,
            title="Revisar painel MYX",
            goal="Analisar layout e entregar um plano revisável.",
            task_type="panel_design",
            scope=["Não alterar main", "Não executar deploy"],
            plan=["Inspecionar arquivos", "Preparar diff", "Executar testes"],
            risks=["Possível incompatibilidade visual"],
        )

    def test_task_starts_as_draft_and_is_never_executable(self):
        task = self.create()
        self.assertEqual(task["status"], "draft")
        self.assertFalse(task["execution_enabled"])
        self.assertTrue(task["approval_required"])
        self.assertEqual(len(task["events"]), 1)
        self.assertEqual(task["events"][0]["event_type"], "created")

    def test_only_creator_can_submit_draft(self):
        task = self.create()
        with self.assertRaises(control.ControlPlaneError):
            control.submit_for_approval(10, task["id"], 101)
        submitted = control.submit_for_approval(10, task["id"], 100)
        self.assertEqual(submitted["status"], "pending_approval")

    def test_creator_cannot_approve_own_task(self):
        task = self.create()
        control.submit_for_approval(10, task["id"], 100)
        with self.assertRaisesRegex(control.ControlPlaneError, "outra pessoa"):
            control.decide_task(10, task["id"], 100, "approve")
        self.assertEqual(control.get_task(10, task["id"])["status"], "pending_approval")

    def test_second_director_can_approve_and_audit_is_kept(self):
        task = self.create()
        control.submit_for_approval(10, task["id"], 100)
        approved = control.decide_task(10, task["id"], 200, "approve")
        self.assertEqual(approved["status"], "approved")
        self.assertEqual(approved["approved_by"], 200)
        self.assertIsNotNone(approved["approved_at"])
        self.assertEqual([x["event_type"] for x in approved["events"]], ["created", "submitted", "approved"])
        self.assertFalse(approved["execution_enabled"])

    def test_rejection_requires_reason_and_does_not_set_approver(self):
        task = self.create()
        control.submit_for_approval(10, task["id"], 100)
        with self.assertRaises(control.ControlPlaneError):
            control.decide_task(10, task["id"], 200, "reject", "no")
        rejected = control.decide_task(10, task["id"], 200, "reject", "Plano precisa de ajustes.")
        self.assertEqual(rejected["status"], "rejected")
        self.assertIsNone(rejected["approved_by"])
        self.assertIsNone(rejected["approved_at"])

    def test_task_and_events_are_scoped_to_guild(self):
        task = self.create(guild=10, owner=100)
        self.assertIsNone(control.get_task(11, task["id"]))
        self.assertEqual(control.list_tasks(11), [])
        self.assertEqual(len(control.list_tasks(10)), 1)

    def test_creator_can_cancel_only_before_approval(self):
        task = self.create()
        cancelled = control.cancel_task(10, task["id"], 100)
        self.assertEqual(cancelled["status"], "cancelled")
        with self.assertRaises(control.ControlPlaneError):
            control.cancel_task(10, task["id"], 100)

    def test_plan_and_scope_are_required_and_bounded(self):
        with self.assertRaises(control.ControlPlaneError):
            control.create_task(
                10, 100, title="Tarefa", goal="Objetivo", task_type="general",
                scope=[], plan=["Etapa"], risks=[]
            )
        with self.assertRaises(control.ControlPlaneError):
            control.create_task(
                10, 100, title="Tarefa", goal="Objetivo", task_type="general",
                scope=["Escopo"], plan=[], risks=[]
            )
        with self.assertRaises(control.ControlPlaneError):
            control.create_task(
                10, 100, title="Tarefa", goal="Objetivo", task_type="unknown",
                scope=["Escopo"], plan=["Etapa"], risks=[]
            )
        with self.assertRaises(control.ControlPlaneError):
            control.create_task(
                10, 100, title="Tarefa", goal="Objetivo", task_type="general",
                scope=["x" * (control.MAX_ITEM_CHARS + 1)], plan=["Etapa"], risks=[]
            )

    def test_rejected_task_cannot_be_approved_later(self):
        task = self.create()
        control.submit_for_approval(10, task["id"], 100)
        control.decide_task(10, task["id"], 200, "reject", "Revisar escopo primeiro.")
        with self.assertRaises(control.ControlPlaneError):
            control.decide_task(10, task["id"], 201, "approve")


if __name__ == "__main__":
    unittest.main()
