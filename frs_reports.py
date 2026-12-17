from __future__ import annotations

import re
import time
from aiohttp import web
import frs_database as db

MAX_EVIDENCE_FILES = 3
MAX_EVIDENCE_BYTES = 4 * 1024 * 1024
ALLOWED_REASONS = {
    "cheating": "Uso de trapaças ou exploits",
    "harassment": "Assédio ou ofensas",
    "hate": "Discurso de ódio",
    "scam": "Golpe ou tentativa de fraude",
    "other": "Outro comportamento",
}
REPORT_STATUSES = {"pending", "reviewing", "forwarded", "closed", "rejected"}


def ensure_schema() -> None:
    with db.transaction() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS ragdoll_reports (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER NOT NULL,
                reporter_account_id INTEGER NOT NULL,
                reporter_username TEXT NOT NULL,
                target_nickname TEXT NOT NULL,
                reason TEXT NOT NULL,
                description TEXT NOT NULL,
                occurred_at TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'pending',
                decision_note TEXT NOT NULL DEFAULT '',
                decided_by INTEGER,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS ragdoll_report_evidence (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                report_id INTEGER NOT NULL,
                filename TEXT NOT NULL,
                mime_type TEXT NOT NULL,
                image_data BLOB NOT NULL,
                size_bytes INTEGER NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(report_id) REFERENCES ragdoll_reports(id) ON DELETE CASCADE
            )
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_ragdoll_reports_queue ON ragdoll_reports(guild_id,status,created_at)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_ragdoll_reports_reporter ON ragdoll_reports(guild_id,reporter_account_id,created_at)")


def _guild_id() -> int:
    from frs_web import _guild_id as get_guild_id
    return get_guild_id()


def _check_origin(request: web.Request) -> None:
    from frs_web import _check_same_origin
    _check_same_origin(request)


async def _site_user(request: web.Request) -> dict:
    from frs_site_auth import site_identity
    user = await site_identity(request)
    if not user:
        raise web.HTTPUnauthorized(text="Entre na sua conta FRS para enviar ou consultar denúncias.")
    return user


async def report_page(request: web.Request) -> web.StreamResponse:
    from pathlib import Path
    page = Path(__file__).parent / "web" / "report.html"
    if not page.is_file():
        raise web.HTTPNotFound(text="Central de denúncias indisponível.")
    return web.FileResponse(page, headers={"Cache-Control": "no-store"})


def _image_type(data: bytes) -> str | None:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


async def submit_report(request: web.Request) -> web.Response:
    _check_origin(request)
    user = await _site_user(request)
    if request.content_length and request.content_length > 13 * 1024 * 1024:
        raise web.HTTPRequestEntityTooLarge(max_size=13 * 1024 * 1024, actual_size=request.content_length)

    try:
        form = await request.post()
        nickname = " ".join(str(form.get("target_nickname", "")).split()).strip()
        reason = str(form.get("reason", "")).strip().casefold()
        description = " ".join(str(form.get("description", "")).split()).strip()
        occurred_at = " ".join(str(form.get("occurred_at", "")).split()).strip()[:80]
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Não foi possível ler o formulário.")

    if not re.fullmatch(r"[A-Za-z0-9_ .-]{2,32}", nickname):
        raise web.HTTPBadRequest(text="Informe um nick válido do jogador (2 a 32 caracteres).")
    if reason not in ALLOWED_REASONS:
        raise web.HTTPBadRequest(text="Selecione um motivo válido.")
    if len(description) < 20 or len(description) > 2000:
        raise web.HTTPBadRequest(text="A descrição deve ter entre 20 e 2.000 caracteres.")

    uploads = form.getall("evidence", []) if hasattr(form, "getall") else []
    uploads = [item for item in uploads if getattr(item, "filename", "")]
    if not uploads:
        raise web.HTTPBadRequest(text="Anexe pelo menos uma captura de tela como prova.")
    if len(uploads) > MAX_EVIDENCE_FILES:
        raise web.HTTPBadRequest(text="Você pode anexar no máximo 3 imagens.")

    evidence = []
    for item in uploads:
        raw = item.file.read(MAX_EVIDENCE_BYTES + 1)
        if len(raw) > MAX_EVIDENCE_BYTES:
            raise web.HTTPRequestEntityTooLarge(max_size=MAX_EVIDENCE_BYTES, actual_size=len(raw))
        mime = _image_type(raw)
        if not mime:
            raise web.HTTPBadRequest(text="As provas devem ser imagens PNG, JPG ou WEBP válidas.")
        filename = re.sub(r"[^A-Za-z0-9_.-]", "_", item.filename or "prova")[:100] or "prova"
        evidence.append((filename, mime, raw))

    guild_id = _guild_id()
    account_id = int(user.get("account_id") or user.get("id") or 0)
    if account_id <= 0:
        raise web.HTTPUnauthorized(text="Não foi possível validar sua conta FRS.")
    reporter = str(user.get("username") or user.get("display_name") or "Conta FRS")[:40]

    with db.transaction() as conn:
        recent = conn.execute(
            """SELECT COUNT(*) FROM ragdoll_reports
               WHERE guild_id=? AND reporter_account_id=?
                 AND created_at >= datetime('now','-1 hour')""",
            (guild_id, account_id),
        ).fetchone()[0]
        if int(recent) >= 5:
            raise web.HTTPTooManyRequests(text="Limite de 5 denúncias por hora atingido. Aguarde e tente novamente.")
        cursor = conn.execute(
            """INSERT INTO ragdoll_reports
               (guild_id,reporter_account_id,reporter_username,target_nickname,reason,description,occurred_at)
               VALUES(?,?,?,?,?,?,?)""",
            (guild_id, account_id, reporter, nickname, reason, description, occurred_at),
        )
        report_id = int(cursor.lastrowid)
        for filename, mime, raw in evidence:
            conn.execute(
                """INSERT INTO ragdoll_report_evidence
                   (report_id,filename,mime_type,image_data,size_bytes) VALUES(?,?,?,?,?)""",
                (report_id, filename, mime, raw, len(raw)),
            )
    return web.json_response({
        "id": report_id,
        "protocol": f"RGS-{report_id:06d}",
        "message": "Denúncia recebida. A Diretoria analisará as informações e as provas.",
    }, status=201)


async def my_reports(request: web.Request) -> web.Response:
    user = await _site_user(request)
    account_id = int(user.get("account_id") or user.get("id") or 0)
    rows = []
    with db.connect() as conn:
        rows = [dict(row) for row in conn.execute(
            """SELECT r.id,r.target_nickname,r.reason,r.status,r.decision_note,r.created_at,
                      COUNT(e.id) AS evidence_count
               FROM ragdoll_reports r LEFT JOIN ragdoll_report_evidence e ON e.report_id=r.id
               WHERE r.guild_id=? AND r.reporter_account_id=?
               GROUP BY r.id ORDER BY r.id DESC LIMIT 50""",
            (_guild_id(), account_id),
        ).fetchall()]
    return web.json_response(rows)


async def admin_reports(request: web.Request) -> web.Response:
    from frs_web import _discord_member
    await _discord_member(request)
    rows = []
    with db.connect() as conn:
        rows = [dict(row) for row in conn.execute(
            """SELECT r.id,r.reporter_username,r.target_nickname,r.reason,r.description,
                      r.occurred_at,r.status,r.decision_note,r.created_at,
                      COUNT(e.id) AS evidence_count
               FROM ragdoll_reports r LEFT JOIN ragdoll_report_evidence e ON e.report_id=r.id
               WHERE r.guild_id=? GROUP BY r.id
               ORDER BY CASE r.status WHEN 'pending' THEN 0 WHEN 'reviewing' THEN 1 ELSE 2 END,
                        r.id DESC LIMIT 200""",
            (_guild_id(),),
        ).fetchall()]
        for row in rows:
            row["evidence"] = [dict(item) for item in conn.execute(
                "SELECT id,filename,mime_type,size_bytes FROM ragdoll_report_evidence WHERE report_id=? ORDER BY id",
                (row["id"],),
            ).fetchall()]
    return web.json_response({"items": rows, "reasons": ALLOWED_REASONS})


async def evidence_file(request: web.Request) -> web.Response:
    from frs_web import _discord_member
    await _discord_member(request)
    try:
        report_id = int(request.match_info["report_id"])
        evidence_id = int(request.match_info["evidence_id"])
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Identificador inválido.")
    with db.connect() as conn:
        row = conn.execute(
            """SELECT e.filename,e.mime_type,e.image_data
               FROM ragdoll_report_evidence e JOIN ragdoll_reports r ON r.id=e.report_id
               WHERE e.id=? AND r.id=? AND r.guild_id=?""",
            (evidence_id, report_id, _guild_id()),
        ).fetchone()
    if not row:
        raise web.HTTPNotFound(text="Prova não encontrada.")
    return web.Response(
        body=bytes(row["image_data"]),
        content_type=row["mime_type"],
        headers={"Content-Disposition": "inline; filename*=UTF-8''" + row["filename"],
                 "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


async def update_report(request: web.Request) -> web.Response:
    from frs_web import _discord_member
    user, _roles = await _discord_member(request)
    _check_origin(request)
    try:
        report_id = int(request.match_info["report_id"])
        data = await request.json()
        status = str(data.get("status", "")).strip().casefold()
        note = " ".join(str(data.get("decision_note", "")).split()).strip()[:500]
    except (ValueError, TypeError, AttributeError):
        raise web.HTTPBadRequest(text="Informe uma decisão válida.")
    if status not in REPORT_STATUSES:
        raise web.HTTPBadRequest(text="Status de análise inválido.")
    guild_id = _guild_id()
    with db.transaction() as conn:
        row = conn.execute(
            "SELECT id,status FROM ragdoll_reports WHERE id=? AND guild_id=?",
            (report_id, guild_id),
        ).fetchone()
        if not row:
            raise web.HTTPNotFound(text="Denúncia não encontrada.")
        conn.execute(
            """UPDATE ragdoll_reports SET status=?,decision_note=?,
               decided_by=?,updated_at=CURRENT_TIMESTAMP WHERE id=? AND guild_id=?""",
            (status, note, int(user.get("id") or user.get("account_id") or 0), report_id, guild_id),
        )
        db.audit(conn, guild_id, int(user.get("id") or user.get("account_id") or 0),
                 "web.ragdoll_report.updated", "ragdoll_report", report_id,
                 f"Status: {status}; observação: {note}")
    return web.json_response({"id": report_id, "status": status, "message": "Análise atualizada."})
