from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import myx_memory


class MyxMemoryStoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_db_path = myx_memory.db.DB_PATH
        myx_memory.db.DB_PATH = Path(self.temp_dir.name) / "myx-test.sqlite3"
        myx_memory.ensure_schema()

    def tearDown(self) -> None:
        myx_memory.db.DB_PATH = self.original_db_path
        self.temp_dir.cleanup()

    def test_memory_is_disabled_until_user_opts_in(self) -> None:
        self.assertFalse(myx_memory.is_enabled(100, 200))
        myx_memory.set_enabled(100, 200, True)
        self.assertTrue(myx_memory.is_enabled(100, 200))
        myx_memory.set_enabled(100, 200, False)
        self.assertFalse(myx_memory.is_enabled(100, 200))

    def test_completed_exchange_survives_reload(self) -> None:
        myx_memory.set_enabled(100, 200, True)
        count = myx_memory.append_exchange(100, 200, "Oi MYX", "Olá! Como posso ajudar?")
        self.assertEqual(count, 2)
        self.assertEqual(
            myx_memory.load_history(100, 200),
            [
                {"role": "user", "content": "Oi MYX"},
                {"role": "assistant", "content": "Olá! Como posso ajudar?"},
            ],
        )

    def test_history_is_isolated_by_server_and_user(self) -> None:
        myx_memory.append_exchange(100, 200, "Servidor A", "Resposta A")
        myx_memory.append_exchange(101, 200, "Servidor B", "Resposta B")
        myx_memory.append_exchange(100, 201, "Outra conta", "Outra resposta")
        self.assertEqual(len(myx_memory.load_history(100, 200)), 2)
        self.assertEqual(len(myx_memory.load_history(101, 200)), 2)
        self.assertEqual(len(myx_memory.load_history(100, 201)), 2)

    def test_history_limit_keeps_only_newest_messages(self) -> None:
        for index in range(4):
            myx_memory.append_exchange(100, 200, f"Pergunta {index}", f"Resposta {index}", limit=4)
        history = myx_memory.load_history(100, 200, limit=40)
        self.assertEqual(len(history), 4)
        self.assertEqual(history[0]["content"], "Pergunta 2")
        self.assertEqual(history[-1]["content"], "Resposta 3")

    def test_clear_history_removes_only_the_requested_user(self) -> None:
        myx_memory.append_exchange(100, 200, "A", "B")
        myx_memory.append_exchange(100, 201, "C", "D")
        self.assertEqual(myx_memory.clear_history(100, 200), 2)
        self.assertEqual(myx_memory.load_history(100, 200), [])
        self.assertEqual(len(myx_memory.load_history(100, 201)), 2)

    def test_common_credentials_are_redacted_before_storage(self) -> None:
        myx_memory.append_exchange(
            100, 200,
            "api_key=ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZ1234567890",
            "Recebi o valor.",
        )
        saved = myx_memory.load_history(100, 200)
        self.assertIn("[SEGREDO REDIGIDO]", saved[0]["content"])
        self.assertNotIn("ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZ1234567890", saved[0]["content"])


if __name__ == "__main__":
    unittest.main()
