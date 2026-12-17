from __future__ import annotations

import json
import re
from typing import Any

import frs_database as db

TASK_TYPES = {
    "code_review",
    "bug_fix_plan",
    "discord_change",
    "documentation",
    "panel_design",
    "general",
}
TASK_STATES = {"draft", "pending_approval", "approved", "rejected", "cancelled"}
MAX_TITLE = 100
MAX_GOAL = 1200
MAX_ITEMS = 10
MAX_ITEM_CHARS = 240
_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


class ControlPlaneError(ValueError):
    pass


def _clean_text(value: Any, field: str, maximum: int, *, required: bool = True) -> str:
    if not isinstance(value, str):
        raise ControlPlaneError(f"{field} precisa ser texto.")
    text = " ".join(value.split())
    if _CONTROL_CHARS.search(text):
        raise ControlPlaneError(f"{field} contém caracteres não permitidos.")
    if required and not text:
        raise ControlPlaneError(f"{field} é obrigatório.")
    if len(text) > maximum:
        raise ControlPlaneError(f"{field} ultrapassa {maximum} caracteres.")
    return text


def _clean_items(value: Any, field: str, maximum_items: int = MAX_ITEMS) -> list[str]:
    if not isinstance(value, list) or len(value) > maximum_items:
        raise ControlPlaneError(f"{field} deve ser uma lista de até {maximum_items} itens.")
    items: list[str] = []
    for index, raw in enumerate(value, start=1):
        text = _clean_text(raw, f"{field}[{index}]", MAX_ITEM_CHARS)
        items.append(text)
    return items


def _event(
    conn,
    guild_id: int,
    task_id: int,
    actor_id: int,
    event_type: str,
    details: str = "",
) -> None:
    conn.execute(
        """
        INSERT INTO myx_task_events(guild_id,task_id,actor_id,event_type,details)
        VALUES(?,?,?,?,?)
        """,
        (int(guild_id), int(task_id), int(actor_id), event_type, details[:500]),
    )


def ensure_schema() -> None:
    with db.connect() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS myx_tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER NOT NULL,
                owner_id INTEGER NOT NULL,
                title TEXT NOT NULL,
                goal TEXT NOT NULL,
                task_type TEXT NOT NULL,
                scope_json TEXT NOT NULL DEFAULT '[]',
                plan_json TEXT NOT NULL DEFAULT '[]',
                risks_json TEXT NOT NULL DEFAULT '[]',
                status TEXT NOT NULL DEFAULT 'draft'
                    CHECK(status IN ('draft','pending_approval','approved','rejected','cancelled')),
                approval_required INTEGER NOT NULL DEFAULT 1 CHECK(approval_required IN (0,1)),
                approved_by INTEGER,
                approved_at TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS idx_myx_tasks_guild_status
                ON myx_tasks(guild_id,status,updated_at DESC);
            CREATE INDEX IF NOT EXISTS idx_myx_tasks_owner
                ON myx_tasks(guild_id,owner_id,created_at DESC);
            CREATE TABLE IF NOT EXISTS myx_task_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER NOT NULL,
                task_id INTEGER NOT NULL,
                actor_id INTEGER NOT NULL,
                event_type TEXT NOT NULL,
                details TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(task_id) REFERENCES myx_tasks(id) ON DELETE CASCADE
            );
            CREATE INDEX IF NOT EXISTS idx_myx_task_events_history
                ON myx_task_events(guild_id,task_id,id DESC);
            """
        )


def create_task(
    guild_id: int,
    owner_id: int,
    *,
    title: str,
    goal: str,
    task_type: str,
    scope: Any,
    plan: Any,
    risks: Any,
) -> dict[str, Any]:
    title_text = _clean_text(title, "Título", MAX_TITLE)
    goal_text = _clean_text(goal, "Objetivo", MAX_GOAL)
    kind = str(task_type or "").strip().casefold()
    if kind not in TASK_TYPES:
        raise ControlPlaneError("Tipo de tarefa não suportado.")
    scope_items = _clean_items(scope, "Escopo")
    plan_items = _clean_items(plan, "Plano")
    risk_items = _clean_items(risks, "Riscos")
    if not plan_items:
        raise ControlPlaneError("Inclua pelo menos uma etapa no plano.")
    if not scope_items:
        raise ControlPlaneError("Informe pelo menos um limite de escopo.")
    with db.transaction() as conn:
        cursor = conn.execute(
            """
            INSERT INTO myx_tasks(
                guild_id,owner_id,title,goal,task_type,scope_json,plan_json,risks_json,status
            ) VALUES(?,?,?,?,?,?,?,?, 'draft')
            """,
            (
                int(guild_id), int(owner_id), title_text, goal_text, kind,
                json.dumps(scope_items, ensure_ascii=False),
                json.dumps(plan_items, ensure_ascii=False),
                json.dumps(risk_items, ensure_ascii=False),
            ),
        )
        task_id = int(cursor.lastrowid)
        _event(conn, guild_id, task_id, owner_id, "created", "Rascunho criado; nenhuma ação foi executada.")
    return get_task(guild_id, task_id)


def get_task(guild_id: int, task_id: int) -> dict[str, Any] | None:
    with db.connect() as conn:
        row = conn.execute(
            "SELECT * FROM myx_tasks WHERE guild_id=? AND id=?",
            (int(guild_id), int(task_id)),
        ).fetchone()
        if row is None:
            return None
        events = conn.execute(
            """
            SELECT actor_id,event_type,details,created_at
            FROM myx_task_events WHERE guild_id=? AND task_id=?
            ORDER BY id ASC LIMIT 100
            """,
            (int(guild_id), int(task_id)),
        ).fetchall()
    result = dict(row)
    for field in ("scope_json", "plan_json", "risks_json"):
        key = field.removesuffix("_json")
        try:
            result[key] = json.loads(result.pop(field))
        except (ValueError, TypeError):
            result[key] = []
    result["approval_required"] = bool(result["approval_required"])
    result["execution_enabled"] = False
    result["events"] = [dict(event) for event in events]
    return result


def list_tasks(guild_id: int, limit: int = 50) -> list[dict[str, Any]]:
    bounded = max(1, min(100, int(limit)))
    with db.connect() as conn:
        rows = conn.execute(
            """
            SELECT id FROM myx_tasks WHERE guild_id=?
            ORDER BY CASE status
                WHEN 'pending_approval' THEN 0
                WHEN 'draft' THEN 1
                WHEN 'approved' THEN 2
                WHEN 'rejected' THEN 3
                ELSE 4 END,
                updated_at DESC,id DESC
            LIMIT ?
            """,
            (int(guild_id), bounded),
        ).fetchall()
    return [task for row in rows if (task := get_task(guild_id, int(row["id"]))) is not None]


def submit_for_approval(guild_id: int, task_id: int, actor_id: int) -> dict[str, Any]:
    with db.transaction() as conn:
        row = conn.execute(
            "SELECT owner_id,status FROM myx_tasks WHERE guild_id=? AND id=?",
            (int(guild_id), int(task_id)),
        ).fetchone()
        if row is None:
            raise ControlPlaneError("Tarefa não encontrada.")
        if int(row["owner_id"]) != int(actor_id):
            raise ControlPlaneError("Somente quem criou a tarefa pode enviá-la.")
        if row["status"] != "draft":
            raise ControlPlaneError("Somente rascunhos podem ser enviados para aprovação.")
        conn.execute(
            "UPDATE myx_tasks SET status='pending_approval',updated_at=CURRENT_TIMESTAMP WHERE guild_id=? AND id=?",
            (int(guild_id), int(task_id)),
        )
        _event(conn, guild_id, task_id, actor_id, "submitted", "Tarefa enviada para aprovação independente.")
    return get_task(guild_id, task_id)


def decide_task(
    guild_id: int,
    task_id: int,
    actor_id: int,
    decision: str,
    reason: str = "",
) -> dict[str, Any]:
    choice = str(decision or "").strip().casefold()
    if choice not in {"approve", "reject"}:
        raise ControlPlaneError("Decisão inválida.")
    reason_text = _clean_text(reason, "Justificativa", 400, required=False)
    if choice == "reject" and len(reason_text) < 5:
        raise ControlPlaneError("Informe uma justificativa de pelo menos 5 caracteres para rejeitar.")
    with db.transaction() as conn:
        row = conn.execute(
            "SELECT owner_id,status FROM myx_tasks WHERE guild_id=? AND id=?",
            (int(guild_id), int(task_id)),
        ).fetchone()
        if row is None:
            raise ControlPlaneError("Tarefa não encontrada.")
        if row["status"] != "pending_approval":
            raise ControlPlaneError("A tarefa não está aguardando aprovação.")
        if int(row["owner_id"]) == int(actor_id):
            raise ControlPlaneError("A aprovação precisa ser feita por outra pessoa autorizada da Diretoria.")
        status = "approved" if choice == "approve" else "rejected"
        conn.execute(
            """
            UPDATE myx_tasks SET status=?,approved_by=?,
                approved_at=CASE WHEN ?='approved' THEN CURRENT_TIMESTAMP ELSE NULL END,
                updated_at=CURRENT_TIMESTAMP WHERE guild_id=? AND id=?
            """,
            (status, int(actor_id) if choice == "approve" else None, status, int(guild_id), int(task_id)),
        )
        _event(
            conn, guild_id, task_id, actor_id,
            "approved" if choice == "approve" else "rejected",
            reason_text or "Aprovado por revisor independente." if choice == "approve" else reason_text,
        )
    return get_task(guild_id, task_id)


def cancel_task(guild_id: int, task_id: int, actor_id: int) -> dict[str, Any]:
    with db.transaction() as conn:
        row = conn.execute(
            "SELECT owner_id,status FROM myx_tasks WHERE guild_id=? AND id=?",
            (int(guild_id), int(task_id)),
        ).fetchone()
        if row is None:
            raise ControlPlaneError("Tarefa não encontrada.")
        if int(row["owner_id"]) != int(actor_id):
            raise ControlPlaneError("Somente quem criou a tarefa pode cancelar.")
        if row["status"] not in {"draft", "pending_approval"}:
            raise ControlPlaneError("Somente rascunhos ou tarefas aguardando aprovação podem ser cancelados.")
        conn.execute(
            "UPDATE myx_tasks SET status='cancelled',updated_at=CURRENT_TIMESTAMP WHERE guild_id=? AND id=?",
            (int(guild_id), int(task_id)),
        )
        _event(conn, guild_id, task_id, actor_id, "cancelled", "Cancelado pelo criador antes da execução.")
    return get_task(guild_id, task_id)
