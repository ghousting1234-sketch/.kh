from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from aiohttp import web

import frs_database as db


SCHEMA = """
CREATE TABLE IF NOT EXISTS frs_institution_notices (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 guild_id INTEGER NOT NULL,
 title TEXT NOT NULL,
 body TEXT NOT NULL,
 category TEXT NOT NULL DEFAULT 'Geral',
 priority TEXT NOT NULL DEFAULT 'normal',
 status TEXT NOT NULL DEFAULT 'published',
 published_at TEXT,
 created_by INTEGER NOT NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 CHECK(priority IN ('normal','important','urgent')),
 CHECK(status IN ('draft','published'))
);
CREATE INDEX IF NOT EXISTS idx_frs_institution_notices_public
 ON frs_institution_notices(guild_id,status,published_at DESC);
CREATE TABLE IF NOT EXISTS frs_regulations (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 guild_id INTEGER NOT NULL,
 title TEXT NOT NULL,
 category TEXT NOT NULL,
 body TEXT NOT NULL,
 version TEXT NOT NULL,
 effective_date TEXT NOT NULL DEFAULT '',
 status TEXT NOT NULL DEFAULT 'published',
 created_by INTEGER NOT NULL,
 published_at TEXT,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 CHECK(status IN ('draft','published'))
);
CREATE INDEX IF NOT EXISTS idx_frs_regulations_public
 ON frs_regulations(guild_id,status,published_at DESC);

CREATE TABLE IF NOT EXISTS frs_club_weekly_votes (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 guild_id INTEGER NOT NULL,
 title TEXT NOT NULL,
 starts_at TEXT NOT NULL,
 ends_at TEXT NOT NULL,
 status TEXT NOT NULL DEFAULT 'scheduled',
 created_by INTEGER NOT NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 closed_at TEXT,
 CHECK(status IN ('scheduled','open','closed'))
);
CREATE INDEX IF NOT EXISTS idx_frs_club_weekly_votes_public
 ON frs_club_weekly_votes(guild_id,status,starts_at,ends_at);
CREATE UNIQUE INDEX IF NOT EXISTS idx_frs_one_live_club_vote
 ON frs_club_weekly_votes(guild_id) WHERE status IN ('scheduled','open');

CREATE TABLE IF NOT EXISTS frs_club_weekly_candidates (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 vote_id INTEGER NOT NULL,
 club_id INTEGER NOT NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(vote_id,club_id),
 FOREIGN KEY(vote_id) REFERENCES frs_club_weekly_votes(id) ON DELETE CASCADE,
 FOREIGN KEY(club_id) REFERENCES clubs(id) ON DELETE RESTRICT
);
CREATE TABLE IF NOT EXISTS frs_club_weekly_ballots (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 vote_id INTEGER NOT NULL,
 club_id INTEGER NOT NULL,
 account_id INTEGER NOT NULL,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 UNIQUE(vote_id,account_id),
 FOREIGN KEY(vote_id) REFERENCES frs_club_weekly_votes(id) ON DELETE CASCADE,
 FOREIGN KEY(club_id) REFERENCES clubs(id) ON DELETE RESTRICT
);
CREATE INDEX IF NOT EXISTS idx_frs_club_weekly_ballots_vote
 ON frs_club_weekly_ballots(vote_id,club_id);

CREATE TABLE IF NOT EXISTS frs_institution_awards (
 id INTEGER PRIMARY KEY AUTOINCREMENT,
 guild_id INTEGER NOT NULL,
 category TEXT NOT NULL,
 title TEXT NOT NULL,
 recipient_type TEXT NOT NULL,
 recipient_id INTEGER,
 recipient_name TEXT NOT NULL,
 description TEXT NOT NULL DEFAULT '',
 season TEXT NOT NULL DEFAULT '',
 image_url TEXT NOT NULL DEFAULT '',
 status TEXT NOT NULL DEFAULT 'published',
 created_by INTEGER NOT NULL,
 published_at TEXT,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 CHECK(recipient_type IN ('club','player','person')),
 CHECK(status IN ('draft','published'))
);
CREATE INDEX IF NOT EXISTS idx_frs_institution_awards_public
 ON frs_institution_awards(guild_id,status,published_at DESC);
CREATE TABLE IF NOT EXISTS frs_club_weekly_vote_awards (
 vote_id INTEGER NOT NULL,
 club_id INTEGER NOT NULL,
 award_id INTEGER NOT NULL UNIQUE,
 created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
 PRIMARY KEY(vote_id,club_id),
 FOREIGN KEY(vote_id) REFERENCES frs_club_weekly_votes(id) ON DELETE CASCADE,
 FOREIGN KEY(club_id) REFERENCES clubs(id) ON DELETE RESTRICT,
 FOREIGN KEY(award_id) REFERENCES frs_institution_awards(id) ON DELETE CASCADE
);
"""


def ensure_schema() -> None:
    conn = db.connect()
    try:
        conn.executescript(SCHEMA)
    finally:
        conn.close()


def _guild_id() -> int:
    import frs_web as fw
    return fw._guild_id()


def _check_origin(request: web.Request) -> None:
    import frs_web as fw
    fw._check_same_origin(request)


async def _director(request: web.Request) -> dict:
    import frs_web as fw
    user, _roles = await fw._discord_member(request)
    return user


async def _member(request: web.Request) -> dict:
    from frs_site_auth import site_identity
    user = await site_identity(request)
    if not user:
        raise web.HTTPUnauthorized(text="Entre na sua conta FRS para participar da votação.")
    if user.get("role") not in {"member", "club_manager", "director"}:
        raise web.HTTPForbidden(text="Sua conta não pode participar desta votação.")
    return user


def _clean(value, maximum: int, *, required: bool = False) -> str:
    result = " ".join(str(value or "").split()).strip()
    if required and not result:
        raise web.HTTPBadRequest(text="Preencha os campos obrigatórios.")
    if len(result) > maximum:
        raise web.HTTPBadRequest(text=f"Um campo ultrapassou o limite de {maximum} caracteres.")
    return result


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value, field: str) -> str:
    raw = _clean(value, 80, required=True)
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        raise web.HTTPBadRequest(text=f"Data ou horário inválido: {field}.")
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).isoformat(timespec="seconds")


def _json_object(data) -> dict:
    if not isinstance(data, dict):
        raise web.HTTPBadRequest(text="Formato JSON inválido.")
    return data


def _published_time(status: str) -> str | None:
    return _now().isoformat(timespec="seconds") if status == "published" else None


async def institution_page(request: web.Request) -> web.StreamResponse:
    page = Path(__file__).parent / "web" / "federation.html"
    if not page.is_file():
        raise web.HTTPNotFound(text="Central institucional não instalada.")
    return web.FileResponse(page)


async def admin_institution_page(request: web.Request) -> web.StreamResponse:
    await _director(request)
    page = Path(__file__).parent / "web" / "institution_admin.html"
    if not page.is_file():
        raise web.HTTPNotFound(text="Painel institucional não instalado.")
    return web.FileResponse(
        page,
        headers={"Cache-Control": "no-store, no-cache, must-revalidate", "Pragma": "no-cache"},
    )


async def public_notices(request: web.Request) -> web.Response:
    guild_id = _guild_id()
    rows = db.connect()
    try:
        data = [dict(row) for row in rows.execute(
            """SELECT id,title,body,category,priority,published_at,created_at
               FROM frs_institution_notices
               WHERE guild_id=? AND status='published'
                 AND (published_at IS NULL OR published_at<=?)
               ORDER BY CASE priority WHEN 'urgent' THEN 0 WHEN 'important' THEN 1 ELSE 2 END,
                        COALESCE(published_at,created_at) DESC
               LIMIT 30""",
            (guild_id, _now().isoformat(timespec="seconds")),
        ).fetchall()]
    finally:
        rows.close()
    return web.json_response(data)


async def public_regulations(request: web.Request) -> web.Response:
    guild_id = _guild_id()
    with db.connect() as conn:
        rows = conn.execute(
            """SELECT id,title,category,body,version,effective_date,published_at,created_at
               FROM frs_regulations
               WHERE guild_id=? AND status='published'
               ORDER BY COALESCE(effective_date,'') DESC,published_at DESC,id DESC
               LIMIT 100""",
            (guild_id,),
        ).fetchall()
    return web.json_response([dict(row) for row in rows])


async def public_club_department(request: web.Request) -> web.Response:
    guild_id = _guild_id()
    with db.connect() as conn:
        rows = conn.execute(
            """SELECT c.id,c.name,c.short_name,c.division,c.image_url,
                 (SELECT COUNT(*) FROM players p
                  WHERE p.guild_id=c.guild_id AND p.club_id=c.id AND p.status='active') AS players,
                 (SELECT COUNT(*) FROM club_members cm
                  WHERE cm.guild_id=c.guild_id AND cm.club_id=c.id AND cm.status='active') AS members,
                 (SELECT COUNT(*) FROM matches m
                  WHERE m.guild_id=c.guild_id
                    AND (m.home_club_id=c.id OR m.away_club_id=c.id)) AS matches,
                 (SELECT MAX(ca.created_at) FROM club_announcements ca
                  WHERE ca.guild_id=c.guild_id AND ca.club_id=c.id) AS last_announcement
               FROM clubs c
               WHERE c.guild_id=? AND c.status='approved'
               ORDER BY c.division COLLATE NOCASE,c.sort_order ASC,c.name COLLATE NOCASE
               LIMIT 300""",
            (guild_id,),
        ).fetchall()
    return web.json_response([dict(row) for row in rows])


async def public_press(request: web.Request) -> web.Response:
    guild_id = _guild_id()
    with db.connect() as conn:
        rows = conn.execute(
            """SELECT id,title,category,body,source_url,image_url,created_at
               FROM press_releases
               WHERE guild_id=? AND status='published'
               ORDER BY COALESCE(reviewed_at,created_at) DESC LIMIT 20""",
            (guild_id,),
        ).fetchall()
    return web.json_response([dict(row) for row in rows])


async def public_awards(request: web.Request) -> web.Response:
    guild_id = _guild_id()
    with db.connect() as conn:
        rows = conn.execute(
            """SELECT id,category,title,recipient_type,recipient_name,description,
                      season,image_url,published_at,created_at
               FROM frs_institution_awards
               WHERE guild_id=? AND status='published'
               ORDER BY COALESCE(published_at,created_at) DESC LIMIT 30""",
            (guild_id,),
        ).fetchall()
    return web.json_response([dict(row) for row in rows])


def _current_vote(conn: sqlite3.Connection, guild_id: int) -> dict | None:
    now = _now().isoformat(timespec="seconds")
    conn.execute(
        """UPDATE frs_club_weekly_votes SET status='open'
           WHERE guild_id=? AND status='scheduled' AND starts_at<=? AND ends_at>?""",
        (guild_id, now, now),
    )
    expired = conn.execute(
        """SELECT id FROM frs_club_weekly_votes
           WHERE guild_id=? AND status IN ('scheduled','open') AND ends_at<=?""",
        (guild_id, now),
    ).fetchall()
    conn.execute(
        """UPDATE frs_club_weekly_votes SET status='closed',closed_at=?
           WHERE guild_id=? AND status IN ('scheduled','open') AND ends_at<=?""",
        (now, guild_id, now),
    )
    for expired_vote in expired:
        _publish_vote_awards(conn, int(expired_vote["id"]), 0)
    row = conn.execute(
        """SELECT * FROM frs_club_weekly_votes
           WHERE guild_id=? AND status IN ('open','scheduled','closed')
           ORDER BY CASE status WHEN 'open' THEN 0 WHEN 'scheduled' THEN 1 ELSE 2 END,
                    created_at DESC,id DESC LIMIT 1""",
        (guild_id,),
    ).fetchone()
    return dict(row) if row else None


def _vote_payload(conn: sqlite3.Connection, vote: dict | None, account_id: int | None = None) -> dict | None:
    if not vote:
        return None
    rows = conn.execute(
        """SELECT c.id,c.name,c.short_name,c.division,c.image_url,
                  COUNT(b.id) AS votes
           FROM frs_club_weekly_candidates vc
           JOIN clubs c ON c.id=vc.club_id
           LEFT JOIN frs_club_weekly_ballots b
             ON b.vote_id=vc.vote_id AND b.club_id=vc.club_id
           WHERE vc.vote_id=? AND c.guild_id=?
           GROUP BY c.id
           ORDER BY votes DESC,c.name COLLATE NOCASE""",
        (vote["id"], vote["guild_id"]),
    ).fetchall()
    candidates = [dict(row) for row in rows]
    total = sum(int(row["votes"]) for row in candidates)
    for item in candidates:
        item["percent"] = round((int(item["votes"]) / total) * 100, 1) if total else 0
    my_vote = None
    if account_id:
        existing = conn.execute(
            "SELECT club_id FROM frs_club_weekly_ballots WHERE vote_id=? AND account_id=?",
            (vote["id"], account_id),
        ).fetchone()
        my_vote = int(existing["club_id"]) if existing else None
    winners = []
    if vote["status"] == "closed" and candidates:
        highest = max(int(item["votes"]) for item in candidates)
        if highest > 0:
            winners = [int(item["id"]) for item in candidates if int(item["votes"]) == highest]
    return {
        "id": int(vote["id"]),
        "title": vote["title"],
        "starts_at": vote["starts_at"],
        "ends_at": vote["ends_at"],
        "status": vote["status"],
        "total_votes": total,
        "my_vote": my_vote,
        "winner_ids": winners,
        "candidates": candidates,
    }


def _publish_vote_awards(conn: sqlite3.Connection, vote_id: int, actor_id: int) -> list[int]:
    vote_row = conn.execute(
        "SELECT * FROM frs_club_weekly_votes WHERE id=? AND status='closed'",
        (vote_id,),
    ).fetchone()
    if not vote_row:
        return []
    vote = dict(vote_row)
    existing = conn.execute(
        "SELECT 1 FROM frs_club_weekly_vote_awards WHERE vote_id=? LIMIT 1",
        (vote_id,),
    ).fetchone()
    if existing:
        return []
    rows = conn.execute(
        """SELECT c.id,c.name,COUNT(b.id) AS votes
           FROM frs_club_weekly_candidates vc
           JOIN clubs c ON c.id=vc.club_id
           LEFT JOIN frs_club_weekly_ballots b
             ON b.vote_id=vc.vote_id AND b.club_id=vc.club_id
           WHERE vc.vote_id=? AND c.guild_id=?
           GROUP BY c.id""",
        (vote_id, vote["guild_id"]),
    ).fetchall()
    results = [dict(row) for row in rows]
    if not results:
        return []
    highest = max(int(row["votes"]) for row in results)
    if highest <= 0:
        return []
    now = _now().isoformat(timespec="seconds")
    season = f"{vote['starts_at'][:10]} a {vote['ends_at'][:10]}"
    award_ids = []
    for winner in results:
        if int(winner["votes"]) != highest:
            continue
        title = f"Clube da Semana · {vote['title']}"
        description = (
            f"Reconhecimento definido pela votação semanal da comunidade FRS. "
            f"Resultado: {highest} voto(s)."
        )
        cur = conn.execute(
            """INSERT INTO frs_institution_awards
               (guild_id,category,title,recipient_type,recipient_id,recipient_name,
                description,season,status,created_by,published_at)
               VALUES(?, 'Clube da Semana', ?, 'club', ?, ?, ?, ?, 'published', ?, ?)""",
            (vote["guild_id"], title, winner["id"], winner["name"],
             description, season, actor_id, now),
        )
        award_id = int(cur.lastrowid)
        conn.execute(
            """INSERT INTO frs_club_weekly_vote_awards(vote_id,club_id,award_id)
               VALUES(?,?,?)""",
            (vote_id, winner["id"], award_id),
        )
        award_ids.append(award_id)
    if award_ids:
        db.audit(
            conn, int(vote["guild_id"]), actor_id,
            "institution.club_of_week.awarded", "club_vote", vote_id,
            f"award_ids={','.join(map(str, award_ids))}; votes_per_winner={highest}",
        )
    return award_ids


async def public_current_vote(request: web.Request) -> web.Response:
    guild_id = _guild_id()
    account_id = None
    try:
        from frs_site_auth import site_identity
        user = await site_identity(request)
        if user:
            account_id = int(user.get("site_account_id") or 0) or None
    except Exception:
        account_id = None
    with db.transaction() as conn:
        vote = _current_vote(conn, guild_id)
        payload = _vote_payload(conn, vote, account_id)
    return web.json_response(payload or {})


async def cast_vote(request: web.Request) -> web.Response:
    _check_origin(request)
    user = await _member(request)
    try:
        vote_id = int(request.match_info["vote_id"])
        data = _json_object(await request.json())
        club_id = int(data.get("club_id"))
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Votação ou clube inválido.")
    guild_id = _guild_id()
    account_id = int(user.get("site_account_id") or 0)
    if account_id <= 0:
        raise web.HTTPUnauthorized(text="Não foi possível identificar sua conta FRS.")
    now = _now().isoformat(timespec="seconds")
    with db.transaction() as conn:
        vote_row = conn.execute(
            "SELECT * FROM frs_club_weekly_votes WHERE id=? AND guild_id=?",
            (vote_id, guild_id),
        ).fetchone()
        if not vote_row:
            raise web.HTTPNotFound(text="Votação não encontrada.")
        vote = dict(vote_row)
        if vote["status"] == "scheduled" and vote["starts_at"] <= now:
            conn.execute("UPDATE frs_club_weekly_votes SET status='open' WHERE id=?", (vote_id,))
            vote["status"] = "open"
        if vote["ends_at"] <= now:
            conn.execute(
                "UPDATE frs_club_weekly_votes SET status='closed',closed_at=? WHERE id=?",
                (now, vote_id),
            )
            vote["status"] = "closed"
        if vote["status"] != "open" or vote["starts_at"] > now or vote["ends_at"] <= now:
            raise web.HTTPConflict(text="Esta votação não está aberta.")
        candidate = conn.execute(
            """SELECT 1 FROM frs_club_weekly_candidates vc
               JOIN clubs c ON c.id=vc.club_id
               WHERE vc.vote_id=? AND vc.club_id=? AND c.guild_id=? AND c.status='approved'""",
            (vote_id, club_id, guild_id),
        ).fetchone()
        if not candidate:
            raise web.HTTPBadRequest(text="Este clube não participa da votação.")
        try:
            conn.execute(
                """INSERT INTO frs_club_weekly_ballots(vote_id,club_id,account_id)
                   VALUES(?,?,?)""",
                (vote_id, club_id, account_id),
            )
        except sqlite3.IntegrityError:
            raise web.HTTPConflict(text="Sua conta já registrou um voto nesta votação.")
        db.audit(conn, guild_id, int(user["id"]), "institution.club_vote.cast",
                 "club_vote", vote_id, f"club_id={club_id}; account_id={account_id}")
    return web.json_response({"message": "Voto registrado com sucesso."}, status=201)


async def admin_institution_summary(request: web.Request) -> web.Response:
    await _director(request)
    guild_id = _guild_id()
    with db.connect() as conn:
        _current_vote(conn, guild_id)
        clubs = [dict(row) for row in conn.execute(
            """SELECT id,name,short_name,division FROM clubs
               WHERE guild_id=? AND status='approved'
               ORDER BY division COLLATE NOCASE,name COLLATE NOCASE""",
            (guild_id,),
        ).fetchall()]
        players = [dict(row) for row in conn.execute(
            """SELECT id,player_name,position FROM players
               WHERE guild_id=? AND status='active'
               ORDER BY player_name COLLATE NOCASE LIMIT 300""",
            (guild_id,),
        ).fetchall()]
        notices = [dict(row) for row in conn.execute(
            """SELECT id,title,category,priority,status,published_at,created_at
               FROM frs_institution_notices WHERE guild_id=?
               ORDER BY id DESC LIMIT 30""",
            (guild_id,),
        ).fetchall()]
        vote_rows = [dict(row) for row in conn.execute(
            """SELECT v.id,v.title,v.starts_at,v.ends_at,v.status,v.created_at,
                      COUNT(b.id) AS total_votes
               FROM frs_club_weekly_votes v
               LEFT JOIN frs_club_weekly_ballots b ON b.vote_id=v.id
               WHERE v.guild_id=? GROUP BY v.id
               ORDER BY v.id DESC LIMIT 20""",
            (guild_id,),
        ).fetchall()]
        awards = [dict(row) for row in conn.execute(
            """SELECT id,category,title,recipient_type,recipient_name,description,
                      season,status,published_at,created_at
               FROM frs_institution_awards WHERE guild_id=?
               ORDER BY id DESC LIMIT 30""",
            (guild_id,),
        ).fetchall()]
        regulations = [dict(row) for row in conn.execute(
            """SELECT id,title,category,version,effective_date,status,published_at,created_at
               FROM frs_regulations WHERE guild_id=?
               ORDER BY id DESC LIMIT 50""",
            (guild_id,),
        ).fetchall()]
        counts = {
            "notices": conn.execute("SELECT COUNT(*) FROM frs_institution_notices WHERE guild_id=? AND status='published'", (guild_id,)).fetchone()[0],
            "open_votes": conn.execute("SELECT COUNT(*) FROM frs_club_weekly_votes WHERE guild_id=? AND status IN ('scheduled','open')", (guild_id,)).fetchone()[0],
            "awards": conn.execute("SELECT COUNT(*) FROM frs_institution_awards WHERE guild_id=? AND status='published'", (guild_id,)).fetchone()[0],
            "regulations": conn.execute("SELECT COUNT(*) FROM frs_regulations WHERE guild_id=? AND status='published'", (guild_id,)).fetchone()[0],
            "pending_cases": conn.execute("SELECT COUNT(*) FROM disciplinary_cases WHERE guild_id=? AND decision='pending'", (guild_id,)).fetchone()[0],
            "closed_cases": conn.execute("SELECT COUNT(*) FROM disciplinary_cases WHERE guild_id=? AND decision<>'pending'", (guild_id,)).fetchone()[0],
        }
    return web.json_response({
        "counts": counts, "clubs": clubs, "players": players,
        "notices": notices, "votes": vote_rows, "awards": awards, "regulations": regulations,
    })


async def admin_create_notice(request: web.Request) -> web.Response:
    _check_origin(request)
    user = await _director(request)
    data = _json_object(await request.json())
    title = _clean(data.get("title"), 120, required=True)
    body = _clean(data.get("body"), 5000, required=True)
    category = _clean(data.get("category") or "Geral", 35, required=True)
    priority = _clean(data.get("priority") or "normal", 15).casefold()
    status = _clean(data.get("status") or "published", 15).casefold()
    if priority not in {"normal", "important", "urgent"}:
        raise web.HTTPBadRequest(text="Prioridade inválida.")
    if status not in {"draft", "published"}:
        raise web.HTTPBadRequest(text="Status inválido.")
    guild_id = _guild_id()
    with db.transaction() as conn:
        cur = conn.execute(
            """INSERT INTO frs_institution_notices
               (guild_id,title,body,category,priority,status,published_at,created_by)
               VALUES(?,?,?,?,?,?,?,?)""",
            (guild_id, title, body, category, priority, status,
             _published_time(status), int(user["id"])),
        )
        notice_id = int(cur.lastrowid)
        db.audit(conn, guild_id, int(user["id"]), "institution.notice.created",
                 "institution_notice", notice_id, f"title={title}; status={status}")
    return web.json_response({"id": notice_id, "message": "Comunicado salvo."}, status=201)


async def admin_create_vote(request: web.Request) -> web.Response:
    _check_origin(request)
    user = await _director(request)
    data = _json_object(await request.json())
    title = _clean(data.get("title"), 120, required=True)
    starts_at = _iso(data.get("starts_at"), "início")
    ends_at = _iso(data.get("ends_at"), "encerramento")
    start = datetime.fromisoformat(starts_at)
    end = datetime.fromisoformat(ends_at)
    duration = end - start
    if duration.total_seconds() < 3600:
        raise web.HTTPBadRequest(text="A votação precisa durar pelo menos uma hora.")
    if duration.total_seconds() > 8 * 86400:
        raise web.HTTPBadRequest(text="A votação semanal não pode ultrapassar oito dias.")
    if end <= _now():
        raise web.HTTPBadRequest(text="O encerramento precisa estar no futuro.")
    raw_ids = data.get("club_ids")
    if not isinstance(raw_ids, list):
        raise web.HTTPBadRequest(text="Selecione os clubes participantes.")
    try:
        club_ids = sorted({int(value) for value in raw_ids})
    except (TypeError, ValueError):
        raise web.HTTPBadRequest(text="Lista de clubes inválida.")
    if len(club_ids) < 2 or len(club_ids) > 32:
        raise web.HTTPBadRequest(text="Selecione entre 2 e 32 clubes.")
    guild_id = _guild_id()
    now = _now().isoformat(timespec="seconds")
    status = "open" if starts_at <= now else "scheduled"
    with db.transaction() as conn:
        _current_vote(conn, guild_id)
        placeholders = ",".join("?" for _ in club_ids)
        approved = conn.execute(
            f"""SELECT id FROM clubs WHERE guild_id=? AND status='approved'
                AND id IN ({placeholders})""",
            (guild_id, *club_ids),
        ).fetchall()
        if len(approved) != len(club_ids):
            raise web.HTTPBadRequest(text="Todos os participantes precisam ser clubes filiados e aprovados.")
        try:
            cur = conn.execute(
                """INSERT INTO frs_club_weekly_votes
                   (guild_id,title,starts_at,ends_at,status,created_by)
                   VALUES(?,?,?,?,?,?)""",
                (guild_id, title, starts_at, ends_at, status, int(user["id"])),
            )
        except sqlite3.IntegrityError:
            raise web.HTTPConflict(text="Já existe uma votação semanal aberta ou agendada. Encerre-a antes de criar outra.")
        vote_id = int(cur.lastrowid)
        conn.executemany(
            "INSERT INTO frs_club_weekly_candidates(vote_id,club_id) VALUES(?,?)",
            [(vote_id, club_id) for club_id in club_ids],
        )
        db.audit(conn, guild_id, int(user["id"]), "institution.club_vote.created",
                 "club_vote", vote_id, f"title={title}; candidates={len(club_ids)}")
    return web.json_response({"id": vote_id, "status": status, "message": "Votação semanal criada."}, status=201)


async def admin_close_vote(request: web.Request) -> web.Response:
    _check_origin(request)
    user = await _director(request)
    try:
        vote_id = int(request.match_info["vote_id"])
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Votação inválida.")
    guild_id = _guild_id()
    now = _now().isoformat(timespec="seconds")
    with db.transaction() as conn:
        row = conn.execute(
            "SELECT id,status FROM frs_club_weekly_votes WHERE id=? AND guild_id=?",
            (vote_id, guild_id),
        ).fetchone()
        if not row:
            raise web.HTTPNotFound(text="Votação não encontrada.")
        if row["status"] == "closed":
            payload = _vote_payload(conn, dict(conn.execute(
                "SELECT * FROM frs_club_weekly_votes WHERE id=?", (vote_id,)
            ).fetchone()))
            return web.json_response({"message": "Votação já encerrada.", "vote": payload})
        conn.execute(
            """UPDATE frs_club_weekly_votes SET status='closed',closed_at=?
               WHERE id=? AND guild_id=?""",
            (now, vote_id, guild_id),
        )
        vote = dict(conn.execute(
            "SELECT * FROM frs_club_weekly_votes WHERE id=?", (vote_id,)
        ).fetchone())
        _publish_vote_awards(conn, vote_id, int(user["id"]))
        payload = _vote_payload(conn, vote)
        db.audit(conn, guild_id, int(user["id"]), "institution.club_vote.closed",
                 "club_vote", vote_id, f"total_votes={payload['total_votes']}")
    return web.json_response({"message": "Votação encerrada e resultado arquivado.", "vote": payload})


async def admin_create_regulation(request: web.Request) -> web.Response:
    _check_origin(request)
    user = await _director(request)
    data = _json_object(await request.json())
    title = _clean(data.get("title"), 140, required=True)
    category = _clean(data.get("category"), 55, required=True)
    body = _clean(data.get("body"), 12000, required=True)
    version = _clean(data.get("version"), 40, required=True)
    effective_date = _clean(data.get("effective_date"), 30)
    status = _clean(data.get("status") or "published", 15).casefold()
    if len(body) < 30:
        raise web.HTTPBadRequest(text="O regulamento precisa ter pelo menos 30 caracteres.")
    if status not in {"draft", "published"}:
        raise web.HTTPBadRequest(text="Status de publicação inválido.")
    if effective_date:
        try:
            datetime.fromisoformat(effective_date)
        except ValueError:
            raise web.HTTPBadRequest(text="Data de vigência inválida.")
    guild_id = _guild_id()
    with db.transaction() as conn:
        cur = conn.execute(
            """INSERT INTO frs_regulations
               (guild_id,title,category,body,version,effective_date,status,created_by,published_at)
               VALUES(?,?,?,?,?,?,?,?,?)""",
            (guild_id,title,category,body,version,effective_date,status,int(user["id"]),
             _published_time(status)),
        )
        regulation_id = int(cur.lastrowid)
        db.audit(conn,guild_id,int(user["id"]),"institution.regulation.created",
                 "regulation",regulation_id,f"title={title}; version={version}; status={status}")
    return web.json_response({"id":regulation_id,"message":"Regulamento registrado."},status=201)


async def admin_create_award(request: web.Request) -> web.Response:
    _check_origin(request)
    user = await _director(request)
    data = _json_object(await request.json())
    category = _clean(data.get("category"), 50, required=True)
    title = _clean(data.get("title"), 120, required=True)
    description = _clean(data.get("description"), 1200)
    season = _clean(data.get("season"), 60)
    recipient_type = _clean(data.get("recipient_type") or "person", 15).casefold()
    status = _clean(data.get("status") or "published", 15).casefold()
    if recipient_type not in {"club", "player", "person"}:
        raise web.HTTPBadRequest(text="Tipo de homenageado inválido.")
    if status not in {"draft", "published"}:
        raise web.HTTPBadRequest(text="Status inválido.")
    guild_id = _guild_id()
    recipient_id = None
    recipient_name = _clean(data.get("recipient_name"), 100)
    raw_id = data.get("recipient_id")
    with db.connect() as conn:
        if recipient_type == "club":
            try:
                recipient_id = int(raw_id)
            except (ValueError, TypeError):
                raise web.HTTPBadRequest(text="Selecione um clube.")
            row = conn.execute(
                "SELECT name FROM clubs WHERE id=? AND guild_id=? AND status='approved'",
                (recipient_id, guild_id),
            ).fetchone()
            if not row:
                raise web.HTTPBadRequest(text="Clube não encontrado ou não aprovado.")
            recipient_name = str(row["name"])
        elif recipient_type == "player":
            try:
                recipient_id = int(raw_id)
            except (ValueError, TypeError):
                raise web.HTTPBadRequest(text="Selecione um jogador.")
            row = conn.execute(
                "SELECT player_name FROM players WHERE id=? AND guild_id=? AND status='active'",
                (recipient_id, guild_id),
            ).fetchone()
            if not row:
                raise web.HTTPBadRequest(text="Jogador não encontrado ou inativo.")
            recipient_name = str(row["player_name"])
        elif len(recipient_name) < 2:
            raise web.HTTPBadRequest(text="Informe o nome da pessoa homenageada.")
    image_url = _clean(data.get("image_url"), 500)
    if image_url:
        from urllib.parse import urlsplit
        parsed = urlsplit(image_url)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
            raise web.HTTPBadRequest(text="A imagem precisa usar um endereço HTTPS válido.")
    with db.transaction() as conn:
        cur = conn.execute(
            """INSERT INTO frs_institution_awards
               (guild_id,category,title,recipient_type,recipient_id,recipient_name,
                description,season,image_url,status,created_by,published_at)
               VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
            (guild_id, category, title, recipient_type, recipient_id, recipient_name,
             description, season, image_url, status, int(user["id"]), _published_time(status)),
        )
        award_id = int(cur.lastrowid)
        db.audit(conn, guild_id, int(user["id"]), "institution.award.created",
                 "institution_award", award_id, f"title={title}; recipient={recipient_name}")
    return web.json_response({"id": award_id, "message": "Reconhecimento registrado."}, status=201)


async def public_integrity_summary(request: web.Request) -> web.Response:
    guild_id = _guild_id()
    with db.connect() as conn:
        pending = conn.execute(
            "SELECT COUNT(*) FROM disciplinary_cases WHERE guild_id=? AND decision='pending'",
            (guild_id,),
        ).fetchone()[0]
        concluded = conn.execute(
            "SELECT COUNT(*) FROM disciplinary_cases WHERE guild_id=? AND decision<>'pending'",
            (guild_id,),
        ).fetchone()[0]
        audited = conn.execute(
            """SELECT COUNT(*) FROM audit_log
               WHERE guild_id=? AND created_at>=datetime('now','-30 days')""",
            (guild_id,),
        ).fetchone()[0]
    return web.json_response({
        "pending_cases": pending,
        "concluded_cases": concluded,
        "audited_actions_last_30_days": audited,
        "report_url": "/denunciar",
        "message": "Denúncias e decisões administrativas são encaminhadas à Diretoria e registradas nos controles internos da Federação.",
    })
