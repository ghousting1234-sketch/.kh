from __future__ import annotations

import re
from typing import Any

import frs_database as db

DEFAULT_HISTORY_LIMIT = 16
MAX_STORED_CHARS = 3000

_SECRET_PATTERNS = (
    re.compile(r"(?i)\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{16,}|xox[baprs]-[A-Za-z0-9-]{10,})\b"),
    re.compile(r"(?i)(\b(?:api[_-]?key|access[_-]?token|refresh[_-]?token|client[_-]?secret|password|senha|token)\b\s*[:=]\s*)([^\s,;]{8,})"),
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/-]{16,}"),
    re.compile(r"\b[\w-]{24}\.[\w-]{6}\.[\w-]{25,}\b"),
)


def redact_secrets(value: str) -> str:
    """Redact common credential formats before opt-in memory is written."""
    text = str(value or "")[:MAX_STORED_CHARS]
    text = _SECRET_PATTERNS[0].sub("[SEGREDO REDIGIDO]", text)
    text = _SECRET_PATTERNS[1].sub(r"\1[SEGREDO REDIGIDO]", text)
    text = _SECRET_PATTERNS[2].sub("Bearer [SEGREDO REDIGIDO]", text)
    text = _SECRET_PATTERNS[3].sub("[SEGREDO REDIGIDO]", text)
    return text


def ensure_schema() -> None:
    """Create opt-in MYX memory tables without changing existing FRS tables."""
    with db.connect() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS myx_ai_preferences (
                guild_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                memory_enabled INTEGER NOT NULL DEFAULT 0 CHECK(memory_enabled IN (0,1)),
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY(guild_id, user_id)
            );
            CREATE TABLE IF NOT EXISTS myx_ai_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('user','assistant')),
                content TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS idx_myx_ai_messages_owner
                ON myx_ai_messages(guild_id, user_id, id DESC);
            """
        )


def is_enabled(guild_id: int, user_id: int) -> bool:
    with db.connect() as conn:
        row = conn.execute(
            "SELECT memory_enabled FROM myx_ai_preferences WHERE guild_id=? AND user_id=?",
            (int(guild_id), int(user_id)),
        ).fetchone()
    return bool(row and row["memory_enabled"])


def set_enabled(guild_id: int, user_id: int, enabled: bool) -> None:
    with db.transaction() as conn:
        conn.execute(
            """
            INSERT INTO myx_ai_preferences(guild_id,user_id,memory_enabled,updated_at)
            VALUES(?,?,?,CURRENT_TIMESTAMP)
            ON CONFLICT(guild_id,user_id) DO UPDATE SET
                memory_enabled=excluded.memory_enabled,
                updated_at=CURRENT_TIMESTAMP
            """,
            (int(guild_id), int(user_id), 1 if enabled else 0),
        )


def load_history(
    guild_id: int,
    user_id: int,
    limit: int = DEFAULT_HISTORY_LIMIT,
) -> list[dict[str, str]]:
    bounded_limit = max(2, min(40, int(limit)))
    with db.connect() as conn:
        rows = conn.execute(
            """
            SELECT role,content FROM myx_ai_messages
            WHERE guild_id=? AND user_id=?
            ORDER BY id DESC LIMIT ?
            """,
            (int(guild_id), int(user_id), bounded_limit),
        ).fetchall()
    return [{"role": str(row["role"]), "content": str(row["content"])} for row in reversed(rows)]


def append_exchange(
    guild_id: int,
    user_id: int,
    user_content: str,
    assistant_content: str,
    limit: int = DEFAULT_HISTORY_LIMIT,
) -> int:
    """Persist one completed exchange and keep only the newest bounded messages."""
    bounded_limit = max(2, min(40, int(limit)))
    user_text = redact_secrets(user_content)
    assistant_text = redact_secrets(assistant_content)
    with db.transaction() as conn:
        conn.executemany(
            """
            INSERT INTO myx_ai_messages(guild_id,user_id,role,content)
            VALUES(?,?,?,?)
            """,
            [
                (int(guild_id), int(user_id), "user", user_text),
                (int(guild_id), int(user_id), "assistant", assistant_text),
            ],
        )
        conn.execute(
            """
            DELETE FROM myx_ai_messages
            WHERE guild_id=? AND user_id=? AND id NOT IN (
                SELECT id FROM myx_ai_messages
                WHERE guild_id=? AND user_id=?
                ORDER BY id DESC LIMIT ?
            )
            """,
            (
                int(guild_id), int(user_id),
                int(guild_id), int(user_id), bounded_limit,
            ),
        )
        count = conn.execute(
            "SELECT COUNT(*) FROM myx_ai_messages WHERE guild_id=? AND user_id=?",
            (int(guild_id), int(user_id)),
        ).fetchone()[0]
    return int(count)


def clear_history(guild_id: int, user_id: int) -> int:
    with db.transaction() as conn:
        cursor = conn.execute(
            "DELETE FROM myx_ai_messages WHERE guild_id=? AND user_id=?",
            (int(guild_id), int(user_id)),
        )
    return int(cursor.rowcount)
