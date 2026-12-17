from __future__ import annotations

import asyncio
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import myx_agents


class MyxAgentTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.old_path = myx_agents.db.DB_PATH
        myx_agents.db.DB_PATH = Path(self.temp.name) / "agents-test.sqlite3"
        myx_agents.ensure_schema()
        myx_agents._REQUESTS.clear()

    def tearDown(self) -> None:
        myx_agents.db.DB_PATH = self.old_path
        self.temp.cleanup()
        myx_agents._REQUESTS.clear()

    def insert_run(self, guild, owner, agent, instruction, output="Resultado privado"):
        with myx_agents.db.transaction() as conn:
            cur = conn.execute(
                """
                INSERT INTO myx_agent_runs(guild_id,owner_id,agent_id,instruction,output,status)
                VALUES(?,?,?,?,?,'succeeded')
                """,
                (guild, owner, agent, instruction, output),
            )
            return int(cur.lastrowid)

    def test_agent_catalog_has_specialists_without_tools(self):
        agents = myx_agents.list_agents()
        self.assertGreaterEqual(len(agents), 6)
        ids = {agent["id"] for agent in agents}
        self.assertIn("architect", ids)
        self.assertIn("debugger", ids)
        self.assertIn("designer", ids)
        self.assertTrue(all(agent["tools"] == [] for agent in agents))
        self.assertTrue(all(agent["memory_isolated"] for agent in agents))
        self.assertTrue(all(agent["mode"] == "consultive" for agent in agents))

    def test_agent_history_is_isolated_by_user_and_guild(self):
        run_id = self.insert_run(10, 100, "architect", "Projeto A")
        self.insert_run(10, 101, "debugger", "Projeto privado")
        self.insert_run(11, 100, "designer", "Outro servidor")
        runs = myx_agents.list_runs(10, 100)
        self.assertEqual([run["id"] for run in runs], [run_id])
        self.assertEqual(runs[0]["instruction"], "Projeto A")

    def test_owner_can_delete_only_their_own_run(self):
        run_id = self.insert_run(10, 100, "architect", "Plano A")
        self.assertFalse(myx_agents.delete_run(10, 101, run_id))
        self.assertTrue(myx_agents.delete_run(10, 100, run_id))
        self.assertEqual(myx_agents.list_runs(10, 100), [])

    def test_instruction_is_required_and_bounded(self):
        with self.assertRaises(myx_agents.AgentError):
            asyncio.run(myx_agents.run_agent(10, 100, "architect", " "))
        with self.assertRaises(myx_agents.AgentError):
            asyncio.run(myx_agents.run_agent(10, 100, "architect", "x" * (myx_agents.MAX_INSTRUCTION + 1)))
        with self.assertRaises(myx_agents.AgentError):
            asyncio.run(myx_agents.run_agent(10, 100, "unknown", "Validar código"))

    def test_missing_core_fails_closed_before_creating_a_run(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(myx_agents.AgentUnavailable):
                asyncio.run(myx_agents.run_agent(10, 100, "architect", "Analise este plano"))
        self.assertEqual(myx_agents.list_runs(10, 100), [])

    def test_rate_limit_is_scoped_per_user_and_server(self):
        for _ in range(myx_agents.RATE_LIMIT):
            myx_agents._check_rate(10, 100)
        with self.assertRaises(myx_agents.AgentError):
            myx_agents._check_rate(10, 100)
        myx_agents._check_rate(10, 101)
        myx_agents._check_rate(11, 100)


if __name__ == "__main__":
    unittest.main()
