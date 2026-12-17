from __future__ import annotations

import re
import time
from urllib.parse import urlsplit
from pathlib import Path

from aiohttp import web

import frs_database as db

_RATE_LIMIT: dict[str, list[float]] = {}


def _guild_id() -> int:
    import frs_web as fw
    return fw._guild_id()


def _check_origin(request: web.Request) -> None:
    import frs_web as fw
    fw._check_same_origin(request)


def _clean(value, maximum: int, *, required: bool = False) -> str:
    result = " ".join(str(value or "").split()).strip()
    if required and not result:
        raise web.HTTPBadRequest(text="Preencha todos os campos obrigatórios.")
    if len(result) > maximum:
        raise web.HTTPBadRequest(text=f"Um dos campos ultrapassou o limite de {maximum} caracteres.")
    return result


def _https_url(value, field: str, *, required: bool = False) -> str:
    value = _clean(value, 500, required=required)
    if not value:
        return ""
    try:
        parsed = urlsplit(value)
    except ValueError:
        raise web.HTTPBadRequest(text=f"Endereço inválido em {field}.")
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise web.HTTPBadRequest(text=f"{field} precisa ser um endereço HTTPS válido.")
    return value


def _rate_limit(request: web.Request) -> None:
    now = time.monotonic()
    key = request.remote or "unknown"
    history = [stamp for stamp in _RATE_LIMIT.get(key, []) if now - stamp < 3600]
    if len(history) >= 4:
        raise web.HTTPTooManyRequests(text="Limite de solicitações atingido. Tente novamente mais tarde.")
    history.append(now)
    _RATE_LIMIT[key] = history


async def _site_member(request: web.Request) -> dict:
    from frs_site_auth import site_identity
    user = await site_identity(request)
    if not user:
        raise web.HTTPUnauthorized(text="Entre com sua conta FRS para solicitar uma parceria.")
    if user.get("role") not in {"member", "club_manager", "director"}:
        raise web.HTTPForbidden(text="Sua conta não pode enviar solicitações.")
    return user


async def partners_page(request: web.Request) -> web.StreamResponse:
    page = Path(__file__).parent / "web" / "partnerships.html"
    if not page.is_file():
        raise web.HTTPNotFound(text="Página de parcerias não instalada.")
    return web.FileResponse(page)


async def public_partners(request: web.Request) -> web.Response:
    rows = []
    with db.connect() as conn:
        rows = [dict(row) for row in conn.execute(
            """SELECT id,company_name,category,website_url,logo_url,
                      public_description,benefits,sort_order
               FROM partners
               WHERE guild_id=? AND status='approved'
               ORDER BY sort_order,company_name COLLATE NOCASE""",
            (_guild_id(),),
        ).fetchall()]
    return web.json_response(rows)


async def submit_application(request: web.Request) -> web.Response:
    _check_origin(request)
    user = await _site_member(request)
    _rate_limit(request)
    try:
        data = await request.json()
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Envie os dados da solicitação em JSON.")
    if not isinstance(data, dict):
        raise web.HTTPBadRequest(text="Formato de solicitação inválido.")

    company = _clean(data.get("company_name"), 80, required=True)
    category = _clean(data.get("category"), 45, required=True)
    contact = _clean(data.get("contact_name"), 60, required=True)
    email = _clean(data.get("contact_email"), 120, required=True).casefold()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        raise web.HTTPBadRequest(text="Informe um e-mail de contato válido.")
    website = _https_url(data.get("website_url"), "Site")
    description = _clean(data.get("public_description"), 360)
    proposal = _clean(data.get("proposal"), 1800, required=True)
    if len(proposal) < 25:
        raise web.HTTPBadRequest(text="Explique um pouco melhor a proposta (mínimo de 25 caracteres).")

    guild_id = _guild_id()
    actor_id = int(user["id"])
    with db.transaction() as conn:
        duplicate = conn.execute(
            """SELECT id,status FROM partners
               WHERE guild_id=? AND submitted_by=? AND company_name_key=? 
                 AND status IN ('pending','approved','paused') LIMIT 1""",
            (guild_id, actor_id, company.casefold()),
        ).fetchone()
        if duplicate:
            raise web.HTTPConflict(text="Você já possui uma solicitação ou parceria ativa com esse nome.")
        cur = conn.execute(
            """INSERT INTO partners
               (guild_id,company_name,company_name_key,category,contact_name,contact_email,
                website_url,public_description,proposal,submitted_by,status)
               VALUES(?,?,?,?,?,?,?,?,?,?,'pending')""",
            (guild_id, company, company.casefold(), category, contact, email,
             website, description, proposal, actor_id),
        )
        partner_id = int(cur.lastrowid)
        db.audit(conn, guild_id, actor_id, "partner.application.submitted",
                 "partner", partner_id, f"company={company}")
    return web.json_response({
        "id": partner_id,
        "status": "pending",
        "message": "Solicitação enviada. A Diretoria fará a análise pelo painel de parcerias.",
    }, status=201)


async def admin_partners(request: web.Request) -> web.Response:
    actor, _ = await _admin_identity(request)
    guild_id = _guild_id()
    with db.connect() as conn:
        items = [dict(row) for row in conn.execute(
            """SELECT id,company_name,category,contact_name,contact_email,website_url,
                      logo_url,public_description,proposal,benefits,status,admin_notes,
                      sort_order,submitted_by,reviewed_by,created_at,updated_at
               FROM partners WHERE guild_id=?
               ORDER BY CASE status WHEN 'pending' THEN 0 WHEN 'approved' THEN 1
                                    WHEN 'paused' THEN 2 ELSE 3 END,
                        created_at DESC,id DESC""",
            (guild_id,),
        ).fetchall()]
    return web.json_response({
        "items": items,
        "pending_count": sum(1 for item in items if item["status"] == "pending"),
        "approved_count": sum(1 for item in items if item["status"] == "approved"),
        "paused_count": sum(1 for item in items if item["status"] == "paused"),
    })


async def _admin_identity(request: web.Request) -> tuple[dict, set[str]]:
    import frs_web as fw
    return await fw._discord_member(request)


async def admin_update_partner(request: web.Request) -> web.Response:
    actor, _ = await _admin_identity(request)
    _check_origin(request)
    try:
        partner_id = int(request.match_info["partner_id"])
        data = await request.json()
    except (ValueError, TypeError, KeyError):
        raise web.HTTPBadRequest(text="Dados ou identificação da parceria inválidos.")
    if not isinstance(data, dict):
        raise web.HTTPBadRequest(text="Envie os dados em JSON.")

    status = str(data.get("status", "")).strip().casefold()
    if status not in {"pending", "approved", "rejected", "paused"}:
        raise web.HTTPBadRequest(text="Situação de parceria inválida.")
    category = _clean(data.get("category"), 45, required=True)
    website = _https_url(data.get("website_url"), "Site")
    logo = _https_url(data.get("logo_url"), "Logotipo")
    description = _clean(data.get("public_description"), 360)
    benefits = _clean(data.get("benefits"), 500)
    notes = _clean(data.get("admin_notes"), 800)
    try:
        sort_order = max(0, min(9999, int(data.get("sort_order", 100))))
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Ordem de exibição inválida.")

    guild_id = _guild_id()
    with db.transaction() as conn:
        current = conn.execute(
            "SELECT id,status,company_name FROM partners WHERE id=? AND guild_id=?",
            (partner_id, guild_id),
        ).fetchone()
        if not current:
            raise web.HTTPNotFound(text="Parceria não encontrada.")
        conn.execute(
            """UPDATE partners SET status=?,category=?,website_url=?,logo_url=?,
               public_description=?,benefits=?,admin_notes=?,sort_order=?,
               reviewed_by=?,reviewed_at=CURRENT_TIMESTAMP,updated_at=CURRENT_TIMESTAMP
               WHERE id=? AND guild_id=?""",
            (status, category, website, logo, description, benefits, notes,
             sort_order, int(actor["id"]), partner_id, guild_id),
        )
        db.audit(
            conn, guild_id, int(actor["id"]), "partner.updated", "partner", partner_id,
            f"company={current['company_name']};from={current['status']};to={status}",
        )
    return web.json_response({"id": partner_id, "status": status, "saved": True})

def _iso_date(value, field: str, *, required: bool = False) -> str:
    value = _clean(value, 10, required=required)
    if not value:
        return ""
    from datetime import date
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        raise web.HTTPBadRequest(text=f"{field} precisa estar no formato AAAA-MM-DD.")
    if parsed.isoformat() != value:
        raise web.HTTPBadRequest(text=f"{field} precisa estar no formato AAAA-MM-DD.")
    return value


async def admin_partner_agreement(request: web.Request) -> web.Response:
    actor, _ = await _admin_identity(request)
    partner_id = int(request.match_info["partner_id"])
    guild_id = _guild_id()
    with db.connect() as conn:
        partner = conn.execute(
            "SELECT id,status FROM partners WHERE id=? AND guild_id=?",
            (partner_id, guild_id),
        ).fetchone()
        if not partner:
            raise web.HTTPNotFound(text="Parceiro não encontrado.")
        agreement = conn.execute(
            """SELECT id,agreement_title,agreement_summary,start_date,end_date,
                      renewal_notice_days,status,created_at,updated_at
               FROM partner_agreements WHERE partner_id=? AND guild_id=?""",
            (partner_id, guild_id),
        ).fetchone()
        deliverables = [dict(row) for row in conn.execute(
            """SELECT id,title,details,due_date,status,completed_at,created_at,updated_at
               FROM partner_deliverables WHERE partner_id=? AND guild_id=?
               ORDER BY CASE status WHEN 'pending' THEN 0 WHEN 'in_progress' THEN 1
                                    WHEN 'completed' THEN 2 ELSE 3 END,
                        CASE WHEN due_date='' THEN 1 ELSE 0 END,due_date,id""",
            (partner_id, guild_id),
        ).fetchall()]
    return web.json_response({
        "agreement": dict(agreement) if agreement else None,
        "deliverables": deliverables,
    })


async def admin_save_partner_agreement(request: web.Request) -> web.Response:
    actor, _ = await _admin_identity(request)
    _check_origin(request)
    partner_id = int(request.match_info["partner_id"])
    try:
        data = await request.json()
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Envie os dados do acordo em JSON.")
    if not isinstance(data, dict):
        raise web.HTTPBadRequest(text="Formato de acordo inválido.")
    title = _clean(data.get("agreement_title"), 100, required=True)
    summary = _clean(data.get("agreement_summary"), 2000)
    start_date = _iso_date(data.get("start_date"), "Data inicial", required=True)
    end_date = _iso_date(data.get("end_date"), "Data final", required=True)
    if end_date < start_date:
        raise web.HTTPBadRequest(text="A data final não pode ser anterior à data inicial.")
    try:
        notice_days = int(data.get("renewal_notice_days", 30))
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="O aviso de renovação precisa ser um número de dias.")
    if not 0 <= notice_days <= 365:
        raise web.HTTPBadRequest(text="O aviso de renovação deve ficar entre 0 e 365 dias.")
    status = str(data.get("status", "active")).strip().casefold()
    if status not in {"active", "completed", "terminated"}:
        raise web.HTTPBadRequest(text="Situação do acordo inválida.")
    guild_id = _guild_id()
    with db.transaction() as conn:
        partner = conn.execute(
            "SELECT id,status FROM partners WHERE id=? AND guild_id=?",
            (partner_id, guild_id),
        ).fetchone()
        if not partner:
            raise web.HTTPNotFound(text="Parceiro não encontrado.")
        if partner["status"] not in {"approved", "paused"}:
            raise web.HTTPConflict(text="Apenas parceiros aprovados ou pausados podem ter acordo registrado.")
        conn.execute(
            """INSERT INTO partner_agreements
               (guild_id,partner_id,agreement_title,agreement_summary,start_date,end_date,
                renewal_notice_days,status,updated_by)
               VALUES(?,?,?,?,?,?,?,?,?)
               ON CONFLICT(partner_id) DO UPDATE SET
                 agreement_title=excluded.agreement_title,
                 agreement_summary=excluded.agreement_summary,
                 start_date=excluded.start_date,end_date=excluded.end_date,
                 renewal_notice_days=excluded.renewal_notice_days,
                 status=excluded.status,updated_by=excluded.updated_by,
                 updated_at=CURRENT_TIMESTAMP""",
            (guild_id, partner_id, title, summary, start_date, end_date,
             notice_days, status, int(actor["id"])),
        )
        db.audit(conn, guild_id, int(actor["id"]), "partner.agreement.saved",
                 "partner", partner_id, f"title={title};end={end_date};status={status}")
    return web.json_response({"saved": True, "partner_id": partner_id, "status": status})


async def admin_add_partner_deliverable(request: web.Request) -> web.Response:
    actor, _ = await _admin_identity(request)
    _check_origin(request)
    partner_id = int(request.match_info["partner_id"])
    try:
        data = await request.json()
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Envie os dados da entrega em JSON.")
    if not isinstance(data, dict):
        raise web.HTTPBadRequest(text="Formato de entrega inválido.")
    title = _clean(data.get("title"), 120, required=True)
    details = _clean(data.get("details"), 800)
    due_date = _iso_date(data.get("due_date"), "Prazo")
    guild_id = _guild_id()
    with db.transaction() as conn:
        partner = conn.execute(
            """SELECT p.id FROM partners p
               JOIN partner_agreements a ON a.partner_id=p.id AND a.guild_id=p.guild_id
               WHERE p.id=? AND p.guild_id=? AND p.status IN ('approved','paused')
                 AND a.status='active'""",
            (partner_id, guild_id),
        ).fetchone()
        if not partner:
            raise web.HTTPConflict(text="Registre um acordo ativo para este parceiro antes de adicionar entregas.")
        cur = conn.execute(
            """INSERT INTO partner_deliverables
               (guild_id,partner_id,title,details,due_date,created_by)
               VALUES(?,?,?,?,?,?)""",
            (guild_id, partner_id, title, details, due_date, int(actor["id"])),
        )
        deliverable_id = int(cur.lastrowid)
        db.audit(conn, guild_id, int(actor["id"]), "partner.deliverable.created",
                 "partner_deliverable", deliverable_id, f"partner={partner_id};title={title}")
    return web.json_response({"id": deliverable_id, "created": True}, status=201)


async def admin_update_partner_deliverable(request: web.Request) -> web.Response:
    actor, _ = await _admin_identity(request)
    _check_origin(request)
    try:
        deliverable_id = int(request.match_info["deliverable_id"])
        data = await request.json()
    except (ValueError, TypeError, KeyError):
        raise web.HTTPBadRequest(text="Dados ou identificação da entrega inválidos.")
    if not isinstance(data, dict):
        raise web.HTTPBadRequest(text="Formato de entrega inválido.")
    status = str(data.get("status", "")).strip().casefold()
    if status not in {"pending", "in_progress", "completed", "cancelled"}:
        raise web.HTTPBadRequest(text="Situação de entrega inválida.")
    guild_id = _guild_id()
    with db.transaction() as conn:
        current = conn.execute(
            "SELECT id,partner_id,title,status FROM partner_deliverables WHERE id=? AND guild_id=?",
            (deliverable_id, guild_id),
        ).fetchone()
        if not current:
            raise web.HTTPNotFound(text="Entrega não encontrada.")
        conn.execute(
            """UPDATE partner_deliverables SET status=?,
               completed_at=CASE WHEN ?='completed' THEN CURRENT_TIMESTAMP ELSE NULL END,
               updated_at=CURRENT_TIMESTAMP WHERE id=? AND guild_id=?""",
            (status, status, deliverable_id, guild_id),
        )
        db.audit(conn, guild_id, int(actor["id"]), "partner.deliverable.updated",
                 "partner_deliverable", deliverable_id,
                 f"partner={current['partner_id']};from={current['status']};to={status}")
    return web.json_response({"id": deliverable_id, "status": status, "saved": True})


# ---------------------------------------------------------------------------
# Partner-owned tournaments
# ---------------------------------------------------------------------------

TOURNAMENT_IMAGE_MAX_BYTES = 5 * 1024 * 1024
TOURNAMENT_UPLOAD_MAX_BYTES = 7 * 1024 * 1024


def _tournament_image_type(data: bytes) -> str | None:
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


async def partner_portal_page(request: web.Request) -> web.StreamResponse:
    page = Path(__file__).parent / "web" / "partner_portal.html"
    if not page.is_file():
        raise web.HTTPNotFound(text="Área do parceiro não instalada.")
    return web.FileResponse(
        page,
        headers={"Cache-Control": "no-store, no-cache, must-revalidate", "Pragma": "no-cache"},
    )


async def _partner_account(request: web.Request) -> dict:
    user = await _site_member(request)
    if user.get("provider") != "site" or int(user.get("id") or 0) >= 0:
        raise web.HTTPForbidden(text="Use a conta FRS vinculada ao perfil oficial desta parceria.")
    return user


def _clean_partner_date(value, field: str) -> str:
    value = _clean(value, 10)
    if not value:
        return ""
    from datetime import date
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        raise web.HTTPBadRequest(text=f"{field} precisa estar no formato AAAA-MM-DD.")
    if parsed.isoformat() != value:
        raise web.HTTPBadRequest(text=f"{field} precisa estar no formato AAAA-MM-DD.")
    return value


def _parse_tournament_teams(raw: str) -> list[int]:
    import json
    try:
        values = json.loads(raw or "[]")
    except (TypeError, ValueError):
        raise web.HTTPBadRequest(text="Seleção de clubes inválida.")
    if not isinstance(values, list) or not 2 <= len(values) <= 32:
        raise web.HTTPBadRequest(text="Selecione entre 2 e 32 clubes aprovados.")
    ids: list[int] = []
    for value in values:
        if isinstance(value, bool):
            raise web.HTTPBadRequest(text="A seleção contém um clube inválido.")
        try:
            club_id = int(value)
        except (TypeError, ValueError):
            raise web.HTTPBadRequest(text="A seleção contém um clube inválido.")
        if club_id <= 0 or club_id in ids:
            raise web.HTTPBadRequest(text="Remova clubes duplicados ou inválidos da seleção.")
        ids.append(club_id)
    return ids


def _selected_approved_clubs(conn, guild_id: int, club_ids: list[int]) -> list[dict]:
    placeholders = ",".join("?" for _ in club_ids)
    rows = [dict(row) for row in conn.execute(
        f"""SELECT id,name,short_name FROM clubs
            WHERE guild_id=? AND status='approved' AND id IN ({placeholders})
            ORDER BY name COLLATE NOCASE""",
        (guild_id, *club_ids),
    ).fetchall()]
    if len(rows) != len(club_ids):
        raise web.HTTPBadRequest(
            text="Um ou mais clubes não estão aprovados ou não pertencem à FRS. Atualize a lista e tente novamente."
        )
    return rows


def _tournament_items(conn, query: str, params: tuple) -> list[dict]:
    items = [dict(row) for row in conn.execute(query, params).fetchall()]
    for item in items:
        item["image_url"] = f"/api/partner/tournaments/{int(item['id'])}/image"
        item["teams"] = [dict(team) for team in conn.execute(
            """SELECT club_id,club_name_snapshot AS name,club_short_snapshot AS short_name
               FROM partner_tournament_teams
               WHERE tournament_id=? ORDER BY club_name_snapshot COLLATE NOCASE,club_id""",
            (item["id"],),
        ).fetchall()]
    return items


async def partner_workspace(request: web.Request) -> web.Response:
    user = await _partner_account(request)
    actor_id = int(user["id"])
    guild_id = _guild_id()
    with db.connect() as conn:
        profiles = [dict(row) for row in conn.execute(
            """SELECT id,company_name,category,status,logo_url
               FROM partners WHERE guild_id=? AND submitted_by=?
               ORDER BY company_name COLLATE NOCASE,id""",
            (guild_id, actor_id),
        ).fetchall()]
        active_profiles = [item for item in profiles if item["status"] == "approved"]
        clubs = [dict(row) for row in conn.execute(
            """SELECT id,name,short_name,division,image_url
               FROM clubs WHERE guild_id=? AND status='approved'
               ORDER BY name COLLATE NOCASE""",
            (guild_id,),
        ).fetchall()]
    return web.json_response({
        "profiles": profiles,
        "approved_profiles": active_profiles,
        "clubs": clubs,
        "can_submit": bool(active_profiles),
    }, headers={"Cache-Control": "no-store, private"})


async def partner_tournaments_mine(request: web.Request) -> web.Response:
    user = await _partner_account(request)
    actor_id = int(user["id"])
    with db.connect() as conn:
        items = _tournament_items(
            conn,
            """SELECT t.id,t.partner_id,p.company_name,t.full_name,t.description,
                      t.event_start,t.event_end,t.status,t.image_name,t.created_at,t.updated_at,
                      t.admin_note
               FROM partner_tournaments t
               JOIN partners p ON p.id=t.partner_id AND p.guild_id=t.guild_id
               WHERE t.guild_id=? AND p.submitted_by=?
               ORDER BY t.id DESC LIMIT 100""",
            (_guild_id(), actor_id),
        )
    return web.json_response({"items": items}, headers={"Cache-Control": "no-store, private"})


async def _save_partner_tournament(request: web.Request, tournament_id: int | None = None) -> web.Response:
    _check_origin(request)
    user = await _partner_account(request)
    actor_id = int(user["id"])
    guild_id = _guild_id()
    if request.content_length and request.content_length > TOURNAMENT_UPLOAD_MAX_BYTES:
        raise web.HTTPRequestEntityTooLarge(
            max_size=TOURNAMENT_UPLOAD_MAX_BYTES, actual_size=request.content_length
        )
    try:
        form = await request.post()
        partner_id = int(str(form.get("partner_id", "")).strip())
        full_name = _clean(form.get("full_name"), 160, required=True)
        description = _clean(form.get("description"), 1200)
        event_start = _clean_partner_date(form.get("event_start"), "Data inicial")
        event_end = _clean_partner_date(form.get("event_end"), "Data final")
        team_ids = _parse_tournament_teams(str(form.get("team_ids", "[]")))
    except web.HTTPException:
        raise
    except (ValueError, TypeError, AttributeError):
        raise web.HTTPBadRequest(text="Confira o nome, o perfil parceiro, as datas e os clubes selecionados.")
    if len(full_name) < 5:
        raise web.HTTPBadRequest(text="O nome completo do torneio precisa ter pelo menos 5 caracteres.")
    if event_start and event_end and event_end < event_start:
        raise web.HTTPBadRequest(text="A data final não pode ser anterior à data inicial.")

    upload = form.get("poster")
    image_data: bytes | None = None
    image_mime = ""
    image_name = ""
    if upload is not None and getattr(upload, "filename", ""):
        image_data = upload.file.read(TOURNAMENT_IMAGE_MAX_BYTES + 1)
        if len(image_data) > TOURNAMENT_IMAGE_MAX_BYTES:
            raise web.HTTPRequestEntityTooLarge(
                max_size=TOURNAMENT_IMAGE_MAX_BYTES, actual_size=len(image_data)
            )
        image_mime = _tournament_image_type(image_data) or ""
        if not image_mime:
            raise web.HTTPBadRequest(text="A arte do torneio precisa ser uma imagem PNG, JPG ou WEBP válida.")
        image_name = re.sub(r"[^A-Za-z0-9_.-]", "_", upload.filename or "torneio")[:100] or "torneio"

    with db.transaction() as conn:
        partner = conn.execute(
            """SELECT id,company_name,status FROM partners
               WHERE id=? AND guild_id=? AND submitted_by=?""",
            (partner_id, guild_id, actor_id),
        ).fetchone()
        if not partner:
            raise web.HTTPForbidden(text="Este perfil parceiro não pertence à sua conta FRS.")
        if partner["status"] != "approved":
            raise web.HTTPConflict(text="Somente uma parceria aprovada pode cadastrar torneios.")
        selected_clubs = _selected_approved_clubs(conn, guild_id, team_ids)

        if tournament_id is None:
            if image_data is None:
                raise web.HTTPBadRequest(text="Anexe a arte ou print oficial do torneio.")
            cur = conn.execute(
                """INSERT INTO partner_tournaments
                   (guild_id,partner_id,created_by,full_name,description,event_start,event_end,
                    image_name,image_mime,image_data,status)
                   VALUES(?,?,?,?,?,?,?,?,?,?,'pending')""",
                (guild_id, partner_id, actor_id, full_name, description, event_start,
                 event_end, image_name, image_mime, image_data),
            )
            saved_id = int(cur.lastrowid)
            action = "partner.tournament.submitted"
        else:
            current = conn.execute(
                """SELECT t.id,t.partner_id,t.status,t.image_name,t.image_mime,t.image_data
                   FROM partner_tournaments t
                   JOIN partners p ON p.id=t.partner_id AND p.guild_id=t.guild_id
                   WHERE t.id=? AND t.guild_id=? AND p.submitted_by=?""",
                (tournament_id, guild_id, actor_id),
            ).fetchone()
            if not current:
                raise web.HTTPNotFound(text="Torneio não encontrado no seu perfil parceiro.")
            if int(current["partner_id"]) != partner_id:
                raise web.HTTPForbidden(text="Um torneio não pode ser transferido entre perfis parceiros por este formulário.")
            if current["status"] == "paused":
                raise web.HTTPConflict(text="Este torneio está pausado. Peça à Diretoria para reabrir a edição.")
            if image_data is None:
                image_name = str(current["image_name"])
                image_mime = str(current["image_mime"])
                image_data = bytes(current["image_data"])
            conn.execute(
                """UPDATE partner_tournaments SET full_name=?,description=?,event_start=?,event_end=?,
                   image_name=?,image_mime=?,image_data=?,status='pending',
                   reviewed_by=NULL,reviewed_at=NULL,updated_at=CURRENT_TIMESTAMP
                   WHERE id=? AND guild_id=?""",
                (full_name, description, event_start, event_end, image_name, image_mime,
                 image_data, tournament_id, guild_id),
            )
            conn.execute(
                "DELETE FROM partner_tournament_teams WHERE tournament_id=?",
                (tournament_id,),
            )
            saved_id = tournament_id
            action = "partner.tournament.resubmitted"

        conn.executemany(
            """INSERT INTO partner_tournament_teams
               (tournament_id,club_id,club_name_snapshot,club_short_snapshot)
               VALUES(?,?,?,?)""",
            [(saved_id, int(club["id"]), club["name"], club["short_name"]) for club in selected_clubs],
        )
        db.audit(
            conn, guild_id, actor_id, action, "partner_tournament", saved_id,
            f"partner={partner_id};name={full_name};teams={len(selected_clubs)}",
        )

    return web.json_response({
        "id": saved_id,
        "status": "pending",
        "message": "Torneio enviado à Diretoria para aprovação. Ele só aparecerá no portal público depois de aprovado.",
    }, status=201 if tournament_id is None else 200)


async def submit_partner_tournament(request: web.Request) -> web.Response:
    return await _save_partner_tournament(request)


async def update_partner_tournament(request: web.Request) -> web.Response:
    try:
        tournament_id = int(request.match_info["tournament_id"])
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Identificador de torneio inválido.")
    return await _save_partner_tournament(request, tournament_id)


async def partner_tournament_image(request: web.Request) -> web.Response:
    tournament_id = int(request.match_info["tournament_id"])
    user = await _partner_account(request)
    with db.connect() as conn:
        row = conn.execute(
            """SELECT t.image_name,t.image_mime,t.image_data
               FROM partner_tournaments t
               JOIN partners p ON p.id=t.partner_id AND p.guild_id=t.guild_id
               WHERE t.id=? AND t.guild_id=? AND p.submitted_by=?""",
            (tournament_id, _guild_id(), int(user["id"])),
        ).fetchone()
    if not row:
        raise web.HTTPNotFound(text="Imagem não encontrada.")
    return web.Response(
        body=bytes(row["image_data"]), content_type=row["image_mime"],
        headers={"Content-Disposition": "inline",
                 "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


async def admin_partner_tournament_image(request: web.Request) -> web.Response:
    from frs_web import _discord_member
    await _discord_member(request)
    try:
        tournament_id = int(request.match_info["tournament_id"])
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Identificador inválido.")
    with db.connect() as conn:
        row = conn.execute(
            """SELECT image_name,image_mime,image_data FROM partner_tournaments
               WHERE id=? AND guild_id=?""",
            (tournament_id, _guild_id()),
        ).fetchone()
    if not row:
        raise web.HTTPNotFound(text="Arte do torneio não encontrada.")
    return web.Response(
        body=bytes(row["image_data"]), content_type=row["image_mime"],
        headers={"Content-Disposition": "inline",
                 "Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


async def public_partner_tournaments(request: web.Request) -> web.Response:
    guild_id = _guild_id()
    with db.connect() as conn:
        items = _tournament_items(
            conn,
            """SELECT t.id,t.partner_id,p.company_name,p.logo_url AS partner_logo_url,
                      t.full_name,t.description,t.event_start,t.event_end,t.image_name,t.created_at
               FROM partner_tournaments t
               JOIN partners p ON p.id=t.partner_id AND p.guild_id=t.guild_id
               WHERE t.guild_id=? AND t.status='approved' AND p.status='approved'
               ORDER BY CASE WHEN t.event_start='' THEN 1 ELSE 0 END,
                        t.event_start,t.id DESC LIMIT 100""",
            (guild_id,),
        )
        for item in items:
            item["image_url"] = f"/api/partner-tournaments/{int(item['id'])}/image"
    return web.json_response(items, headers={"Cache-Control": "public, max-age=60"})


async def public_partner_tournament_image(request: web.Request) -> web.Response:
    try:
        tournament_id = int(request.match_info["tournament_id"])
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Identificador de torneio inválido.")
    with db.connect() as conn:
        row = conn.execute(
            """SELECT t.image_name,t.image_mime,t.image_data
               FROM partner_tournaments t
               JOIN partners p ON p.id=t.partner_id AND p.guild_id=t.guild_id
               WHERE t.id=? AND t.guild_id=? AND t.status='approved' AND p.status='approved'""",
            (tournament_id, _guild_id()),
        ).fetchone()
    if not row:
        raise web.HTTPNotFound(text="Arte pública do torneio não encontrada.")
    return web.Response(
        body=bytes(row["image_data"]), content_type=row["image_mime"],
        headers={"Content-Disposition": "inline",
                 "Cache-Control": "public, max-age=300", "X-Content-Type-Options": "nosniff"},
    )


async def admin_partner_tournaments(request: web.Request) -> web.Response:
    actor, _ = await _admin_identity(request)
    guild_id = _guild_id()
    with db.connect() as conn:
        items = _tournament_items(
            conn,
            """SELECT t.id,t.partner_id,p.company_name,p.status AS partner_status,
                      t.full_name,t.description,t.event_start,t.event_end,t.status,
                      t.image_name,t.created_by,t.admin_note,t.created_at,t.updated_at
               FROM partner_tournaments t
               JOIN partners p ON p.id=t.partner_id AND p.guild_id=t.guild_id
               WHERE t.guild_id=?
               ORDER BY CASE t.status WHEN 'pending' THEN 0 WHEN 'approved' THEN 1
                                      WHEN 'rejected' THEN 2 ELSE 3 END,
                        t.id DESC LIMIT 200""",
            (guild_id,),
        )
        for item in items:
            item["image_url"] = f"/api/admin/partner-tournaments/{int(item['id'])}/image"
    return web.json_response({
        "items": items,
        "pending_count": sum(1 for item in items if item["status"] == "pending"),
        "approved_count": sum(1 for item in items if item["status"] == "approved"),
    }, headers={"Cache-Control": "no-store, private"})


async def admin_update_partner_tournament(request: web.Request) -> web.Response:
    actor, _ = await _admin_identity(request)
    _check_origin(request)
    try:
        tournament_id = int(request.match_info["tournament_id"])
        data = await request.json()
        status = str(data.get("status", "")).strip().casefold()
        note = _clean(data.get("admin_note"), 800)
    except (ValueError, TypeError, AttributeError):
        raise web.HTTPBadRequest(text="Torneio ou decisão inválida.")
    if status not in {"pending", "approved", "rejected", "paused"}:
        raise web.HTTPBadRequest(text="Situação de torneio inválida.")
    guild_id = _guild_id()
    with db.transaction() as conn:
        current = conn.execute(
            """SELECT t.id,t.status,p.status AS partner_status,p.company_name,t.full_name
               FROM partner_tournaments t
               JOIN partners p ON p.id=t.partner_id AND p.guild_id=t.guild_id
               WHERE t.id=? AND t.guild_id=?""",
            (tournament_id, guild_id),
        ).fetchone()
        if not current:
            raise web.HTTPNotFound(text="Torneio de parceiro não encontrado.")
        if status == "approved" and current["partner_status"] != "approved":
            raise web.HTTPConflict(text="A parceria precisa estar aprovada antes de publicar o torneio.")
        conn.execute(
            """UPDATE partner_tournaments SET status=?,admin_note=?,reviewed_by=?,
               reviewed_at=CURRENT_TIMESTAMP,updated_at=CURRENT_TIMESTAMP
               WHERE id=? AND guild_id=?""",
            (status, note, int(actor["id"]), tournament_id, guild_id),
        )
        db.audit(
            conn, guild_id, int(actor["id"]), "partner.tournament.reviewed",
            "partner_tournament", tournament_id,
            f"partner={current['company_name']};name={current['full_name']};from={current['status']};to={status}",
        )
    return web.json_response({"id": tournament_id, "status": status, "saved": True})
