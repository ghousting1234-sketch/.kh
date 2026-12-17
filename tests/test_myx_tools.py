from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import myx_tools


class MyxReadOnlyToolsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_db_path = myx_tools.db.DB_PATH
        myx_tools.db.DB_PATH = Path(self.temp_dir.name) / "tools-test.sqlite3"
        with myx_tools.db.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE clubs (
                    id INTEGER PRIMARY KEY, guild_id INTEGER, name TEXT,
                    short_name TEXT, division TEXT, status TEXT
                );
                CREATE TABLE players (
                    id INTEGER PRIMARY KEY, guild_id INTEGER, club_id INTEGER,
                    player_name TEXT, position TEXT, status TEXT
                );
                CREATE TABLE competitions (
                    id INTEGER PRIMARY KEY, guild_id INTEGER, name TEXT,
                    season TEXT, division TEXT, status TEXT, category TEXT,
                    created_at TEXT
                );
                CREATE TABLE matches (
                    id INTEGER PRIMARY KEY, guild_id INTEGER, competition_id INTEGER,
                    home_club_id INTEGER, away_club_id INTEGER, home_score INTEGER,
                    away_score INTEGER, status TEXT, scheduled_at TEXT, played_at TEXT
                );
                CREATE TABLE player_match_stats (
                    id INTEGER PRIMARY KEY, guild_id INTEGER, match_id INTEGER,
                    player_id INTEGER, goals INTEGER, assists INTEGER, rating REAL
                );
                INSERT INTO clubs VALUES
                    (1,100,'Blue Sharks','BLS','Primeira Divisão','approved'),
                    (2,100,'Red Foxes','RFX','Primeira Divisão','approved'),
                    (3,200,'Other Guild FC','OGF','Primeira Divisão','approved');
                INSERT INTO players VALUES
                    (10,100,1,'Alice','Atacante','active'),
                    (11,100,2,'Bruno','Goleiro','active'),
                    (12,200,3,'Alice','Defensor','active');
                INSERT INTO competitions VALUES
                    (20,100,'Liga Azul','2026','Primeira Divisão','active','league','2026-02-01'),
                    (21,200,'Liga Externa','2026','Primeira Divisão','active','league','2026-02-02');
                INSERT INTO matches VALUES
                    (30,100,20,1,2,2,1,'official','2026-02-03','2026-02-03'),
                    (31,200,21,3,3,1,0,'official','2026-02-04','2026-02-04');
                INSERT INTO player_match_stats VALUES
                    (40,100,30,10,2,1,9.5);
                """
            )

    def tearDown(self) -> None:
        myx_tools.db.DB_PATH = self.original_db_path
        self.temp_dir.cleanup()

    def _data(self, tool_name: str, arguments: dict | None = None, guild_id: int = 100):
        result = json.loads(myx_tools.execute_myx_tool(tool_name, arguments or {}, guild_id))
        self.assertTrue(result["ok"], result)
        return result["data"]

    def test_club_list_is_scoped_to_current_guild(self) -> None:
        clubs = self._data("list_clubs")
        self.assertEqual([club["name"] for club in clubs], ["Blue Sharks", "Red Foxes"])

    def test_player_search_returns_only_current_guild_and_stats(self) -> None:
        players = self._data("search_players", {"query": "Alice"})
        self.assertEqual(len(players), 1)
        self.assertEqual(players[0]["player_name"], "Alice")
        self.assertEqual(players[0]["goals"], 2)
        self.assertEqual(players[0]["assists"], 1)
        self.assertEqual(players[0]["club_name"], "Blue Sharks")

    def test_competitions_are_scoped_to_current_guild(self) -> None:
        competitions = self._data("list_competitions")
        self.assertEqual([item["name"] for item in competitions], ["Liga Azul"])

    def test_matches_are_scoped_to_current_guild(self) -> None:
        matches = self._data("list_recent_matches")
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]["home_club"], "Blue Sharks")
        self.assertEqual(matches[0]["away_club"], "Red Foxes")

    def test_unknown_tool_is_rejected(self) -> None:
        result = json.loads(myx_tools.execute_myx_tool("delete_everything", {}, 100))
        self.assertFalse(result["ok"])
        self.assertIn("não autorizada", result["error"])

    def test_tool_registry_contains_only_read_queries(self) -> None:
        names = {item["function"]["name"] for item in myx_tools.MYX_TOOL_DEFINITIONS}
        self.assertEqual(
            names,
            {
                "get_server_overview",
                "list_clubs",
                "search_players",
                "list_competitions",
                "list_recent_matches",
            },
        )

    def test_read_tools_do_not_modify_records(self) -> None:
        before = self._data("get_server_overview")
        self._data("list_clubs", {"query": "Blue"})
        self._data("search_players", {"query": "Alice"})
        self._data("list_competitions")
        self._data("list_recent_matches")
        after = self._data("get_server_overview")
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
