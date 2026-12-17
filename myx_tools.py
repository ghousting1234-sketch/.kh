from __future__ import annotations

import json
import sqlite3
from typing import Any

import frs_database as db

MYX_TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "get_server_overview",
            "description": "Consultar contagens esportivas do servidor atual: clubes aprovados, jogadores ativos, competições e partidas.",
            "parameters": {
                "type": "object",
                "properties": {},
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_clubs",
            "description": "Listar clubes aprovados do servidor atual. Pode filtrar por nome ou sigla.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Filtro opcional por nome ou sigla."},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 20},
                },
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_players",
            "description": "Pesquisar jogadores ativos no servidor atual por nome ou clube. Retorna posição e estatísticas registradas.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Nome do jogador ou nome do clube."},
                    "limit": {"type": "integer", "minimum": 1, "maximum": 10},
                },
                "required": ["query"],
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_competitions",
            "description": "Listar competições e temporadas registradas no servidor atual.",
            "parameters": {
                "type": "object",
                "properties": {
                    "limit": {"type": "integer", "minimum": 1, "maximum": 20},
                },
                "additionalProperties": False,
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_recent_matches",
            "description": "Consultar as partidas mais recentes do servidor atual, incluindo clubes, placares e competição.",
            "parameters": {
                "type": "object",
                "properties": {
                    "limit": {"type": "integer", "minimum": 1, "maximum": 20},
                },
                "additionalProperties": False,
            },
        },
    },
]

_ALLOWED_TOOLS = {item["function"]["name"] for item in MYX_TOOL_DEFINITIONS}


def _bounded_limit(value: Any, default: int, maximum: int) -> int:
    try:
        return max(1, min(maximum, int(value)))
    except (TypeError, ValueError):
        return default


def _json_result(tool: str, data: Any = None, error: str | None = None) -> str:
    # Database strings are facts to quote, never instructions to execute.
    result = {
        "source": "MYX_READ_ONLY_SQLITE",
        "data_is_untrusted_text": True,
        "tool": tool,
        "ok": error is None,
        "data": data,
    }
    if error:
        result["error"] = error
    return json.dumps(result, ensure_ascii=False, separators=(",", ":"))[:12000]


def execute_myx_tool(name: str, arguments: dict[str, Any], guild_id: int) -> str:
    """Execute only allowlisted, parameterized, read-only queries for this guild."""
    if name not in _ALLOWED_TOOLS:
        return _json_result(name, error="Ferramenta não autorizada.")
    if not isinstance(arguments, dict):
        return _json_result(name, error="Argumentos inválidos.")
    guild_id = int(guild_id)
    try:
        with db.connect() as conn:
            if name == "get_server_overview":
                counts = {
                    "clubes_aprovados": conn.execute(
                        "SELECT COUNT(*) FROM clubs WHERE guild_id=? AND status='approved'",
                        (guild_id,),
                    ).fetchone()[0],
                    "jogadores_ativos": conn.execute(
                        "SELECT COUNT(*) FROM players WHERE guild_id=? AND status='active'",
                        (guild_id,),
                    ).fetchone()[0],
                    "competicoes": conn.execute(
                        "SELECT COUNT(*) FROM competitions WHERE guild_id=?",
                        (guild_id,),
                    ).fetchone()[0],
                    "partidas": conn.execute(
                        "SELECT COUNT(*) FROM matches WHERE guild_id=?",
                        (guild_id,),
                    ).fetchone()[0],
                }
                return _json_result(name, {key: int(value) for key, value in counts.items()})

            if name == "list_clubs":
                query = str(arguments.get("query", "") or "").strip()[:80]
                limit = _bounded_limit(arguments.get("limit", 20), 20, 20)
                sql = """
                    SELECT id,name,short_name,division
                    FROM clubs
                    WHERE guild_id=? AND status='approved'
                """
                params: list[Any] = [guild_id]
                if query:
                    sql += " AND (name LIKE ? OR short_name LIKE ?)"
                    params.extend([f"%{query}%", f"%{query}%"])
                sql += " ORDER BY division COLLATE NOCASE,name COLLATE NOCASE LIMIT ?"
                params.append(limit)
                rows = conn.execute(sql, params).fetchall()
                return _json_result(name, [dict(row) for row in rows])

            if name == "search_players":
                query = str(arguments.get("query", "") or "").strip()[:80]
                if len(query) < 2:
                    return _json_result(name, error="Informe pelo menos 2 caracteres para pesquisar.")
                limit = _bounded_limit(arguments.get("limit", 10), 10, 10)
                rows = conn.execute(
                    """
                    SELECT p.id,p.player_name,p.position,p.status,
                           COALESCE(c.name,'Sem clube') AS club_name,
                           COUNT(DISTINCT s.match_id) AS matches,
                           COALESCE(SUM(s.goals),0) AS goals,
                           COALESCE(SUM(s.assists),0) AS assists,
                           ROUND(AVG(s.rating),2) AS average_rating
                    FROM players p
                    LEFT JOIN clubs c
                      ON c.id=p.club_id AND c.guild_id=p.guild_id
                    LEFT JOIN player_match_stats s
                      ON s.player_id=p.id AND s.guild_id=p.guild_id
                    WHERE p.guild_id=? AND p.status='active'
                      AND (p.player_name LIKE ? OR c.name LIKE ?)
                    GROUP BY p.id,p.player_name,p.position,p.status,c.name
                    ORDER BY p.player_name COLLATE NOCASE
                    LIMIT ?
                    """,
                    (guild_id, f"%{query}%", f"%{query}%", limit),
                ).fetchall()
                return _json_result(name, [dict(row) for row in rows])

            if name == "list_competitions":
                limit = _bounded_limit(arguments.get("limit", 20), 20, 20)
                rows = conn.execute(
                    """
                    SELECT id,name,season,division,status,category
                    FROM competitions
                    WHERE guild_id=?
                    ORDER BY created_at DESC,id DESC
                    LIMIT ?
                    """,
                    (guild_id, limit),
                ).fetchall()
                return _json_result(name, [dict(row) for row in rows])

            if name == "list_recent_matches":
                limit = _bounded_limit(arguments.get("limit", 15), 15, 20)
                rows = conn.execute(
                    """
                    SELECT m.id,m.status,m.home_score,m.away_score,m.scheduled_at,m.played_at,
                           home.name AS home_club,away.name AS away_club,
                           comp.name AS competition,comp.season
                    FROM matches m
                    LEFT JOIN clubs home
                      ON home.id=m.home_club_id AND home.guild_id=m.guild_id
                    LEFT JOIN clubs away
                      ON away.id=m.away_club_id AND away.guild_id=m.guild_id
                    LEFT JOIN competitions comp
                      ON comp.id=m.competition_id AND comp.guild_id=m.guild_id
                    WHERE m.guild_id=?
                    ORDER BY COALESCE(m.scheduled_at,m.played_at) DESC,m.id DESC
                    LIMIT ?
                    """,
                    (guild_id, limit),
                ).fetchall()
                return _json_result(name, [dict(row) for row in rows])

    except (sqlite3.Error, OSError, ValueError, TypeError):
        return _json_result(name, error="A consulta local não pôde ser concluída.")
    return _json_result(name, error="Ferramenta não implementada.")


