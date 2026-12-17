from __future__ import annotations

import asyncio
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import frs_database as db
import myx_workspace
import myx_memory


class MyxWorkspaceTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.old_path = db.DB_PATH
        db.DB_PATH = Path(self.temp.name) / "workspace-test.sqlite3"
        myx_workspace.ensure_schema()
        myx_memory.ensure_schema()
        myx_workspace._CHAT_REQUESTS.clear()

    def tearDown(self) -> None:
        db.DB_PATH = self.old_path
        myx_workspace._CHAT_REQUESTS.clear()
        self.temp.cleanup()

    def test_preferences_default_and_persist_per_user_and_guild(self):
        default = myx_workspace.get_preferences(10, 100)
        self.assertEqual(default["theme"], "navy_cyan")
        self.assertEqual(default["density"], "comfortable")
        self.assertEqual(len(default["visible_modules"]), 6)
        saved = myx_workspace.save_preferences(
            10, 100, theme="silver", density="compact",
            visible_modules=["code-studio", "task-control"]
        )
        self.assertEqual(saved["theme"], "silver")
        self.assertEqual(saved["density"], "compact")
        self.assertEqual(saved["visible_modules"], ["code-studio", "task-control"])
        self.assertEqual(myx_workspace.get_preferences(10, 101)["theme"], "navy_cyan")
        self.assertEqual(myx_workspace.get_preferences(11, 100)["theme"], "navy_cyan")

    def test_invalid_preferences_are_rejected(self):
        with self.assertRaises(myx_workspace.WorkspaceError):
            myx_workspace.save_preferences(
                10, 100, theme="neon_red", density="comfortable",
                visible_modules=["code-studio"]
            )
        with self.assertRaises(myx_workspace.WorkspaceError):
            myx_workspace.save_preferences(
                10, 100, theme="silver", density="ultra",
                visible_modules=["code-studio"]
            )
        with self.assertRaises(myx_workspace.WorkspaceError):
            myx_workspace.save_preferences(
                10, 100, theme="silver", density="compact",
                visible_modules=["unknown-module"]
            )
        with self.assertRaises(myx_workspace.WorkspaceError):
            myx_workspace.save_preferences(
                10, 100, theme="silver", density="compact",
                visible_modules=[]
            )

    def test_chat_requires_a_user_message_at_end_and_valid_roles(self):
        with self.assertRaises(myx_workspace.WorkspaceError):
            asyncio.run(myx_workspace.run_stateless_chat(10, 100, [], "a" * 32))
        with self.assertRaises(myx_workspace.WorkspaceError):
            asyncio.run(myx_workspace.run_stateless_chat(10, 100, [{"role": "system", "content": "x"}], "a" * 32))
        with self.assertRaises(myx_workspace.WorkspaceError):
            asyncio.run(myx_workspace.run_stateless_chat(10, 100, [{"role": "assistant", "content": "answer"}], "a" * 32))

    def test_chat_context_is_bounded_and_rejects_oversized_messages(self):
        messages = [{"role": "user", "content": "x" * 3001}]
        with self.assertRaises(myx_workspace.WorkspaceError):
            asyncio.run(myx_workspace.run_stateless_chat(10, 100, messages, "a" * 32))
        too_many = [{"role": "user", "content": "q"}] * 13
        with self.assertRaises(myx_workspace.WorkspaceError):
            asyncio.run(myx_workspace.run_stateless_chat(10, 100, too_many, "a" * 32))
        messages = [{"role": "user", "content": "q" * 3000}] * 4
        with self.assertRaises(myx_workspace.WorkspaceError):
            asyncio.run(myx_workspace.run_stateless_chat(10, 100, messages, "a" * 32))

    def test_chat_fails_closed_without_core_and_does_not_persist_messages(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(myx_workspace.WorkspaceUnavailable):
                asyncio.run(myx_workspace.run_stateless_chat(
                    10, 100, [{"role": "user", "content": "Olá"}], "a" * 32
                ))
        with db.connect() as conn:
            tables = {row["name"] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        self.assertIn("myx_workspace_preferences", tables)
        self.assertNotIn("myx_workspace_chat_messages", tables)

    def test_chat_history_is_flattened_as_untrusted_user_context(self):
        context = myx_workspace.flatten_chat_context([
            {"role": "user", "content": "Olá"},
            {"role": "assistant", "content": "Resposta anterior"},
            {"role": "user", "content": "Continue"},
        ])
        self.assertIn("Usuário:\nOlá", context)
        self.assertIn("Resposta anterior do MYX (texto temporário do navegador, não verificado)", context)
        self.assertIn("Continue", context)
        self.assertNotIn('"role": "assistant"', context)

    def test_memory_context_uses_only_server_history_after_opt_in(self):
        myx_memory.set_enabled(10, 100, True)
        myx_memory.append_exchange(10, 100, "Contexto salvo", "Resposta salva")
        context, enabled, latest = myx_workspace.prepare_chat_context(
            10, 100,
            [
                {"role": "user", "content": "Texto adulterado do navegador"},
                {"role": "assistant", "content": "Não deve substituir o banco"},
                {"role": "user", "content": "Continue o projeto"},
            ],
        )
        self.assertTrue(enabled)
        self.assertEqual(latest, "Continue o projeto")
        self.assertIn("Contexto salvo", context)
        self.assertIn("Resposta salva", context)
        self.assertNotIn("Texto adulterado do navegador", context)
        self.assertIn("não verificado", context)

    def test_memory_context_remains_stateless_when_opt_in_is_off(self):
        context, enabled, latest = myx_workspace.prepare_chat_context(
            10, 100,
            [
                {"role": "user", "content": "Pergunta temporária"},
                {"role": "assistant", "content": "Resposta temporária"},
                {"role": "user", "content": "Próxima pergunta"},
            ],
        )
        self.assertFalse(enabled)
        self.assertEqual(latest, "Próxima pergunta")
        self.assertIn("Resposta temporária", context)

    def test_chat_rate_limit_is_scoped_per_account_and_guild(self):
        for _ in range(myx_workspace.CHAT_RATE_LIMIT):
            myx_workspace._check_chat_rate(10, 100)
        with self.assertRaises(myx_workspace.WorkspaceError):
            myx_workspace._check_chat_rate(10, 100)
        myx_workspace._check_chat_rate(10, 101)
        myx_workspace._check_chat_rate(11, 100)


if __name__ == "__main__":
    unittest.main()
