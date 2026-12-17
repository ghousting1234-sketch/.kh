from __future__ import annotations

import os
import re
import uuid
from typing import Any

import frs_database as db

ALLOWED_STATUSES = {"running", "success", "failure", "info"}
_TRACE_RE = re.compile(r"^[a-f0-9]{16,64}$")
_SAFE_NAME_RE = re.compile(r"^[a-z0-9_.-]{1,48}$")


def new_trace_id() -> str:
    return uuid.uuid4().hex


def ensure_schema() -> None:
    with db.connect() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS myx_observability_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER NOT NULL,
                owner_id INTEGER NOT NULL,
                trace_id TEXT NOT NULL,
                service TEXT NOT NULL,
                event_type TEXT NOT NULL,
                status TEXT NOT NULL CHECK(status IN ('running','success','failure','info')),
                duration_ms INTEGER,
                detail_code TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS idx_myx_observability_guild_time
                ON myx_observability_events(guild_id,created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_myx_observability_trace
                ON myx_observability_events(guild_id,trace_id,id);
            """
        )


def record_event(
    guild_id: int,
    owner_id: int,
    trace_id: str,
    service: str,
    event_type: str,
    status: str,
    duration_ms: int | None = None,
    detail_code: str = "",
) -> None:
    trace = str(trace_id or "").strip().casefold()
    service_key = str(service or "").strip().casefold()
    event_key = str(event_type or "").strip().casefold()
    state = str(status or "").strip().casefold()
    detail = " ".join(str(detail_code or "").split())
    if not _TRACE_RE.fullmatch(trace):
        raise ValueError("Trace ID inválido.")
    if not _SAFE_NAME_RE.fullmatch(service_key) or not _SAFE_NAME_RE.fullmatch(event_key):
        raise ValueError("Nome de evento inválido.")
    if state not in ALLOWED_STATUSES:
        raise ValueError("Estado de evento inválido.")
    if len(detail) > 160:
        raise ValueError("Código de detalhe muito longo.")
    duration = None if duration_ms is None else max(0, min(int(duration_ms), 86_400_000))
    with db.transaction() as conn:
        conn.execute(
            """
            INSERT INTO myx_observability_events(
                guild_id,owner_id,trace_id,service,event_type,status,duration_ms,detail_code
            ) VALUES(?,?,?,?,?,?,?,?)
            """,
            (
                int(guild_id), int(owner_id), trace, service_key, event_key,
                state, duration, detail,
            ),
        )


def _table_exists(conn, name: str) -> bool:
    return conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
        (name,),
    ).fetchone() is not None


def overview(guild_id: int, window_hours: int = 24) -> dict[str, Any]:
    hours = max(1, min(168, int(window_hours)))
    with db.connect() as conn:
        event_table = _table_exists(conn, "myx_observability_events")
        task_table = _table_exists(conn, "myx_tasks")
        agent_table = _table_exists(conn, "myx_agent_runs")
        integration_table = _table_exists(conn, "myx_integration_checks")

        service_rows = []
        totals = {"events": 0, "failures": 0, "running": 0}
        recent_events = []
        if event_table:
            service_rows = [
                dict(row) for row in conn.execute(
                    """
                    SELECT service,
                           COUNT(*) AS events,
                           SUM(CASE WHEN status='failure' THEN 1 ELSE 0 END) AS failures,
                           SUM(CASE WHEN status='running' THEN 1 ELSE 0 END) AS running,
                           ROUND(AVG(duration_ms),1) AS avg_duration_ms,
                           MAX(created_at) AS last_seen
                    FROM myx_observability_events
                    WHERE guild_id=? AND created_at>=datetime('now',?)
                    GROUP BY service ORDER BY service
                    """,
                    (int(guild_id), f"-{hours} hours"),
                ).fetchall()
            ]
            totals = dict(conn.execute(
                """
                SELECT COUNT(*) AS events,
                       COALESCE(SUM(CASE WHEN status='failure' THEN 1 ELSE 0 END),0) AS failures,
                       COALESCE(SUM(CASE WHEN status='running' THEN 1 ELSE 0 END),0) AS running
                FROM myx_observability_events
                WHERE guild_id=? AND created_at>=datetime('now',?)
                """,
                (int(guild_id), f"-{hours} hours"),
            ).fetchone())
            recent_events = [
                dict(row) for row in conn.execute(
                    """
                    SELECT trace_id,service,event_type,status,duration_ms,detail_code,created_at
                    FROM myx_observability_events
                    WHERE guild_id=? ORDER BY id DESC LIMIT 30
                    """,
                    (int(guild_id),),
                ).fetchall()
            ]

        task_counts = {}
        if task_table:
            task_counts = {
                str(row["status"]): int(row["count"])
                for row in conn.execute(
                    "SELECT status,COUNT(*) AS count FROM myx_tasks WHERE guild_id=? GROUP BY status",
                    (int(guild_id),),
                ).fetchall()
            }

        agent_metrics = []
        if agent_table:
            agent_metrics = [
                dict(row) for row in conn.execute(
                    """
                    SELECT agent_id,COUNT(*) AS runs,
                           SUM(CASE WHEN status='succeeded' THEN 1 ELSE 0 END) AS succeeded,
                           SUM(CASE WHEN status='failed' THEN 1 ELSE 0 END) AS failed,
                           ROUND(AVG(duration_ms),1) AS avg_duration_ms
                    FROM myx_agent_runs
                    WHERE guild_id=? AND created_at>=datetime('now',?)
                    GROUP BY agent_id ORDER BY agent_id
                    """,
                    (int(guild_id), f"-{hours} hours"),
                ).fetchall()
            ]

        integration_latest = []
        if integration_table:
            integration_latest = [
                dict(row) for row in conn.execute(
                    """
                    SELECT checks.provider,checks.status,checks.target,checks.duration_ms,checks.created_at
                    FROM myx_integration_checks AS checks
                    JOIN (
                        SELECT provider,MAX(id) AS last_id
                        FROM myx_integration_checks
                        WHERE guild_id=? GROUP BY provider
                    ) latest ON latest.last_id=checks.id
                    WHERE checks.guild_id=?
                    ORDER BY checks.provider
                    """,
                    (int(guild_id), int(guild_id)),
                ).fetchall()
            ]

    core_configured = bool(
        os.getenv("MYX_CORE_URL", "").strip()
        and os.getenv("MYX_CORE_API_KEY", "").strip()
    )
    return {
        "window_hours": hours,
        "totals": totals,
        "services": service_rows,
        "tasks": task_counts,
        "agents": agent_metrics,
        "integrations": integration_latest,
        "recent_events": recent_events,
        "configuration": {
            "myx_core": "configured_unverified" if core_configured else "not_configured",
            "credential_values_exposed": False,
        },
    }
