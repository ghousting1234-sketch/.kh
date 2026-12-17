from __future__ import annotations

import hashlib
import hmac
import re
import secrets
import time

from aiohttp import web

import frs_database as db

SESSION_SECONDS = 30 * 24 * 60 * 60
SESSION_REFRESH_WINDOW = 7 * 24 * 60 * 60
PBKDF2_ROUNDS = 310_000
_USERNAME = re.compile(r"^[A-Za-z0-9_.-]{3,24}$")
_ATTEMPTS: dict[tuple[str, str], list[float]] = {}


def _guild_id() -> int:
    import frs_web as fw
    return fw._guild_id()


def _check_origin(request: web.Request) -> None:
    import frs_web as fw
    fw._check_same_origin(request)


def _rate_limit(request: web.Request, action: str, maximum: int = 8) -> None:
    now = time.time()
    address = request.remote or "unknown"
    key = (action, address)
    attempts = [stamp for stamp in _ATTEMPTS.get(key, []) if now - stamp < 600]
    if len(attempts) >= maximum:
        raise web.HTTPTooManyRequests(
            text="Muitas tentativas. Aguarde alguns minutos antes de tentar novamente.",
            headers={"Retry-After": "600"},
        )
    attempts.append(now)
    _ATTEMPTS[key] = attempts
    if len(_ATTEMPTS) > 2000:
        for old_key, values in list(_ATTEMPTS.items()):
            fresh = [stamp for stamp in values if now - stamp < 600]
            if fresh:
                _ATTEMPTS[old_key] = fresh
            else:
                _ATTEMPTS.pop(old_key, None)


def _password_hash(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ROUNDS)
    return "pbkdf2_sha256$" + str(PBKDF2_ROUNDS) + "$" + salt.hex() + "$" + digest.hex()


def _password_matches(password: str, stored: str) -> bool:
    try:
        algorithm, rounds_raw, salt_hex, digest_hex = stored.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        rounds = int(rounds_raw)
        if rounds < 100_000 or rounds > 1_000_000:
            return False
        digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                                     bytes.fromhex(salt_hex), rounds)
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


def _account_user(row) -> dict:
    account_id = int(row["id"])
    return {
        "id": -account_id,
        "account_id": account_id,
        "site_account_id": account_id,
        "username": str(row["username"]),
        "global_name": str(row["display_name"]),
        "display_name": str(row["display_name"]),
        "provider": "site",
        "role": str(row["role"]),
    }


async def site_identity(request: web.Request) -> dict | None:
    """Return a site-account identity, or None when no valid site session exists."""
    sid = request.cookies.get("frs_site_session", "")
    if not sid:
        return None
    session_hash = hashlib.sha256(sid.encode("utf-8")).hexdigest()
    now = int(time.time())
    with db.connect() as conn:
        row = conn.execute(
            """SELECT a.id,a.username,a.display_name,a.role,a.status,s.expires_at
               FROM frs_site_sessions s
               JOIN frs_site_accounts a ON a.id=s.account_id
               WHERE s.session_hash=? AND a.guild_id=?""",
            (session_hash, _guild_id()),
        ).fetchone()
        if not row or int(row["expires_at"]) < now or row["status"] != "active":
            if row:
                conn.execute("DELETE FROM frs_site_sessions WHERE session_hash=?", (session_hash,))
            return None
        expires_at = int(row["expires_at"])
        if expires_at - now <= SESSION_REFRESH_WINDOW:
            expires_at = now + SESSION_SECONDS
            conn.execute(
                """UPDATE frs_site_sessions
                   SET expires_at=?,last_seen_at=CURRENT_TIMESTAMP
                   WHERE session_hash=? AND expires_at>=?""",
                (expires_at, session_hash, now),
            )
            request["frs_site_session_refresh"] = (sid, expires_at)
        else:
            conn.execute(
                "UPDATE frs_site_sessions SET last_seen_at=CURRENT_TIMESTAMP WHERE session_hash=?",
                (session_hash,),
            )
    user = _account_user(row)
    request["frs_site_identity"] = user
    return user


def _new_site_session(account_id: int, user_agent: str = "") -> tuple[str, int]:
    sid = secrets.token_urlsafe(48)
    expires_at = int(time.time()) + SESSION_SECONDS
    safe_user_agent = " ".join(str(user_agent or "").split())[:240]
    with db.transaction() as conn:
        conn.execute(
            """INSERT INTO frs_site_sessions(session_hash,account_id,expires_at,user_agent)
               VALUES(?,?,?,?)""",
            (hashlib.sha256(sid.encode("utf-8")).hexdigest(), account_id, expires_at, safe_user_agent),
        )
        conn.execute(
            "UPDATE frs_site_accounts SET last_login_at=CURRENT_TIMESTAMP WHERE id=?",
            (account_id,),
        )
    return sid, expires_at


def _session_cookie(response: web.StreamResponse, sid: str, expires_at: int) -> None:
    response.set_cookie(
        "frs_site_session", sid, max_age=max(1, expires_at - int(time.time())),
        httponly=True, secure=True, samesite="Lax", path="/",
    )


async def register(request: web.Request) -> web.Response:
    _check_origin(request)
    _rate_limit(request, "register", maximum=5)
    try:
        data = await request.json()
        username = str(data.get("username", "")).strip()
        display_name = " ".join(str(data.get("display_name", "")).split()).strip()
        password = str(data.get("password", ""))
    except (ValueError, TypeError, AttributeError):
        raise web.HTTPBadRequest(text="Preencha usuário, nome de exibição e senha.")
    if not _USERNAME.fullmatch(username):
        raise web.HTTPBadRequest(text="O usuário deve ter de 3 a 24 caracteres: letras, números, ponto, hífen ou sublinhado.")
    if not display_name or len(display_name) > 40:
        raise web.HTTPBadRequest(text="O nome de exibição deve ter de 1 a 40 caracteres.")
    if len(password) < 10 or len(password) > 128:
        raise web.HTTPBadRequest(text="A senha precisa ter de 10 a 128 caracteres.")
    guild_id = _guild_id()
    try:
        with db.transaction() as conn:
            cur = conn.execute(
                """INSERT INTO frs_site_accounts
                   (guild_id,username,username_key,display_name,password_hash,role,status)
                   VALUES(?,?,?,?,?,'member','active')""",
                (guild_id, username, username.casefold(), display_name, _password_hash(password)),
            )
            account_id = int(cur.lastrowid)
            db.audit(conn, guild_id, -account_id, "site.account.registered",
                     "site_account", account_id, f"username={username}")
    except Exception as exc:
        if "UNIQUE constraint failed" in str(exc):
            raise web.HTTPConflict(text="Este nome de usuário já está em uso. Escolha outro.")
        raise
    sid, expires_at = _new_site_session(account_id, request.headers.get("User-Agent", ""))
    response = web.json_response({
        "registered": True,
        "user": {"id": account_id, "username": username, "display_name": display_name, "role": "member"},
        "message": "Conta FRS criada. Você já pode acessar as áreas abertas aos membros."
    }, status=201)
    _session_cookie(response, sid, expires_at)
    return response


async def login(request: web.Request) -> web.Response:
    _check_origin(request)
    _rate_limit(request, "login", maximum=10)
    try:
        data = await request.json()
        username = str(data.get("username", "")).strip()
        password = str(data.get("password", ""))
    except (ValueError, TypeError, AttributeError):
        raise web.HTTPBadRequest(text="Informe usuário e senha.")
    with db.connect() as conn:
        row = conn.execute(
            """SELECT id,username,display_name,password_hash,role,status
               FROM frs_site_accounts WHERE guild_id=? AND username_key=?""",
            (_guild_id(), username.casefold()),
        ).fetchone()
    if not row or row["status"] != "active" or not _password_matches(password, row["password_hash"]):
        with db.transaction() as conn:
            db.audit(
                conn, _guild_id(), -int(row["id"]) if row else 0,
                "site.account.login_failed", "site_account",
                int(row["id"]) if row else None,
                "Tentativa de acesso recusada; credenciais inválidas.",
            )
        raise web.HTTPUnauthorized(text="Usuário ou senha incorretos.")
    sid, expires_at = _new_site_session(int(row["id"]), request.headers.get("User-Agent", ""))
    with db.transaction() as conn:
        db.audit(conn, _guild_id(), -int(row["id"]), "site.account.login_succeeded",
                 "site_account", int(row["id"]), "Acesso autorizado por usuário e senha.")
    response = web.json_response({
        "authenticated": True,
        "user": {"id": int(row["id"]), "username": row["username"],
                 "display_name": row["display_name"], "role": row["role"]},
    })
    _session_cookie(response, sid, expires_at)
    return response


async def logout(request: web.Request) -> web.Response:
    sid = request.cookies.get("frs_site_session", "")
    if sid:
        with db.transaction() as conn:
            conn.execute(
                "DELETE FROM frs_site_sessions WHERE session_hash=?",
                (hashlib.sha256(sid.encode("utf-8")).hexdigest(),),
            )
    legacy = request.cookies.get("frs_session", "")
    if legacy:
        import frs_web as fw
        fw._WEB_SESSIONS.pop(legacy, None)
        with db.transaction() as conn:
            conn.execute(
                "DELETE FROM frs_web_sessions WHERE session_hash=?",
                (hashlib.sha256(legacy.encode("utf-8")).hexdigest(),),
            )
    response = web.json_response({"logged_out": True})
    response.del_cookie("frs_site_session", path="/")
    response.del_cookie("frs_session", path="/")
    return response


async def change_password(request: web.Request) -> web.Response:
    user = await site_identity(request)
    if not user:
        raise web.HTTPUnauthorized(text="Entre com sua conta FRS.")
    _check_origin(request)
    try:
        data = await request.json()
        current_password = str(data.get("current_password", ""))
        new_password = str(data.get("new_password", ""))
    except (ValueError, TypeError, AttributeError):
        raise web.HTTPBadRequest(text="Informe a senha atual e a nova senha.")
    if not 10 <= len(new_password) <= 128:
        raise web.HTTPBadRequest(text="A nova senha precisa ter de 10 a 128 caracteres.")
    account_id = int(user["account_id"])
    with db.transaction() as conn:
        row = conn.execute(
            "SELECT password_hash FROM frs_site_accounts WHERE id=? AND guild_id=? AND status='active'",
            (account_id, _guild_id()),
        ).fetchone()
        if not row or not _password_matches(current_password, row["password_hash"]):
            raise web.HTTPUnauthorized(text="A senha atual está incorreta.")
        conn.execute(
            "UPDATE frs_site_accounts SET password_hash=? WHERE id=? AND guild_id=?",
            (_password_hash(new_password), account_id, _guild_id()),
        )
        # Revoke every other session while keeping the current browser signed in.
        current_sid = request.cookies.get("frs_site_session", "")
        current_hash = hashlib.sha256(current_sid.encode("utf-8")).hexdigest()
        conn.execute(
            "DELETE FROM frs_site_sessions WHERE account_id=? AND session_hash<>?",
            (account_id, current_hash),
        )
        db.audit(conn, _guild_id(), -account_id, "site.account.password_changed",
                 "site_account", account_id, "A própria conta alterou a senha; outras sessões foram encerradas.")
    return web.json_response({"changed": True, "message": "Senha alterada. Outras sessões foram encerradas."})


async def me(request: web.Request) -> web.Response:
    user = await site_identity(request)
    if user:
        return web.json_response({
            "authenticated": True, "provider": "site",
            "user": {"id": user["account_id"], "username": user["username"],
                     "display_name": user["display_name"], "role": user["role"],
                     "provider": "site"},
        })

    # A sessão Discord também conta como uma sessão reconhecida do site.
    import frs_web as fw
    discord_session = fw._load_discord_session(request)
    if not discord_session:
        raise web.HTTPUnauthorized(text="Entre com sua conta FRS ou Discord.")
    discord_user = discord_session.get("user") or {}
    discord_id = int(discord_user.get("id") or 0)
    if not discord_id:
        raise web.HTTPUnauthorized(text="Sessão Discord inválida. Entre novamente.")

    # Quando a conta Discord já foi vinculada a uma credencial FRS, troca para
    # a sessão nativa automaticamente, sem pedir senha outra vez.
    with db.connect() as conn:
        linked = conn.execute(
            """SELECT id,username,display_name,role
               FROM frs_site_accounts
               WHERE guild_id=? AND source_discord_id=? AND status='active'""",
            (_guild_id(), discord_id),
        ).fetchone()
    if linked:
        sid, expires_at = _new_site_session(int(linked["id"]), request.headers.get("User-Agent", ""))
        request["frs_site_session_refresh"] = (sid, expires_at)
        return web.json_response({
            "authenticated": True, "provider": "site",
            "user": {"id": int(linked["id"]), "username": linked["username"],
                     "display_name": linked["display_name"], "role": linked["role"],
                     "provider": "site"},
        })

    username = str(discord_user.get("username") or discord_user.get("global_name") or "Discord")
    display_name = str(discord_user.get("global_name") or discord_user.get("username") or "Usuário Discord")
    return web.json_response({
        "authenticated": True, "provider": "discord",
        "user": {"id": discord_id, "username": username,
                 "display_name": display_name, "role": "discord",
                 "provider": "discord"},
    })


async def create_director_account(request: web.Request) -> web.Response:
    import frs_web as fw
    actor, roles = await fw._discord_member(request)
    if "director" not in roles and "diretoria" not in roles and not roles.intersection(fw._management_role_names()):
        raise web.HTTPForbidden(text="Somente a Diretoria pode criar sua credencial independente do site.")
    fw._check_same_origin(request)
    try:
        data = await request.json()
        username = str(data.get("username", "")).strip()
        display_name = " ".join(str(data.get("display_name", actor.get("global_name") or actor.get("username") or "Diretoria")).split()).strip()
        password = str(data.get("password", ""))
    except (ValueError, TypeError, AttributeError):
        raise web.HTTPBadRequest(text="Preencha usuário, nome e senha.")
    if not _USERNAME.fullmatch(username):
        raise web.HTTPBadRequest(text="O usuário deve ter de 3 a 24 caracteres: letras, números, ponto, hífen ou sublinhado.")
    if not display_name or len(display_name) > 40 or len(password) < 10 or len(password) > 128:
        raise web.HTTPBadRequest(text="Nome inválido ou senha fora do limite de 10 a 128 caracteres.")
    guild_id = fw._guild_id()
    source_discord_id = int(actor["id"]) if actor.get("provider") != "site" else None
    try:
        with db.transaction() as conn:
            if actor.get("provider") == "site":
                account_id = int(actor["account_id"])
                conn.execute(
                    """UPDATE frs_site_accounts
                       SET username=?,username_key=?,display_name=?,password_hash=?,role='director',status='active'
                       WHERE id=? AND guild_id=?""",
                    (username, username.casefold(), display_name, _password_hash(password),
                     account_id, guild_id),
                )
            else:
                existing = conn.execute(
                    "SELECT id FROM frs_site_accounts WHERE guild_id=? AND source_discord_id=?",
                    (guild_id, source_discord_id),
                ).fetchone()
                if existing:
                    account_id = int(existing["id"])
                    conn.execute(
                        """UPDATE frs_site_accounts SET username=?,username_key=?,display_name=?,
                           password_hash=?,role='director',status='active'
                           WHERE id=? AND guild_id=?""",
                        (username, username.casefold(), display_name, _password_hash(password),
                         account_id, guild_id),
                    )
                else:
                    cur = conn.execute(
                        """INSERT INTO frs_site_accounts
                           (guild_id,username,username_key,display_name,password_hash,role,status,source_discord_id)
                           VALUES(?,?,?,?,?,'director','active',?)""",
                        (guild_id, username, username.casefold(), display_name,
                         _password_hash(password), source_discord_id),
                    )
                    account_id = int(cur.lastrowid)
            db.audit(conn, guild_id, int(actor["id"]), "site.director_account.created",
                     "site_account", account_id, f"username={username}")
    except Exception as exc:
        if "UNIQUE constraint failed" in str(exc):
            raise web.HTTPConflict(text="Esse nome de usuário já está em uso.")
        raise
    # Ao trocar a credencial, encerra sessões antigas. Preserva somente a sessão
    # atual quando a Diretoria já estava autenticada por conta FRS.
    current_sid = request.cookies.get("frs_site_session", "")
    current_hash = hashlib.sha256(current_sid.encode("utf-8")).hexdigest() if current_sid else ""
    with db.transaction() as conn:
        if current_hash:
            conn.execute(
                "DELETE FROM frs_site_sessions WHERE account_id=? AND session_hash<>?",
                (account_id, current_hash),
            )
        else:
            conn.execute("DELETE FROM frs_site_sessions WHERE account_id=?", (account_id,))
        db.audit(conn, guild_id, int(actor["id"]), "site.account.director_credential_rotated",
                 "site_account", account_id, "Credencial da Diretoria atualizada; sessões anteriores invalidadas.")
    # Mantém a pessoa conectada após criar/vincular a credencial da Diretoria.
    sid, expires_at = _new_site_session(account_id, request.headers.get("User-Agent", ""))
    response = web.json_response({
        "created": True, "account_id": account_id, "username": username,
        "message": "Credencial da Diretoria criada e vinculada. Sua sessão já está ativa."
    }, status=201)
    _session_cookie(response, sid, expires_at)
    return response


async def admin_accounts(request: web.Request) -> web.Response:
    import frs_web as fw
    await fw._discord_member(request)
    with db.connect() as conn:
        rows = [dict(row) for row in conn.execute(
            """SELECT id,username,display_name,role,status,created_at,last_login_at
               FROM frs_site_accounts WHERE guild_id=?
               ORDER BY CASE role WHEN 'director' THEN 0 WHEN 'club_manager' THEN 1 ELSE 2 END,
                        username_key LIMIT 250""",
            (fw._guild_id(),),
        ).fetchall()]
    return web.json_response(rows)


def _session_client_label(user_agent: str) -> str:
    value = str(user_agent or "").casefold()
    browser = ("Edge" if "edg/" in value else "Opera" if "opr/" in value
               else "Chrome" if "chrome/" in value else "Firefox" if "firefox/" in value
               else "Safari" if "safari/" in value else "Navegador não identificado")
    platform = ("Android" if "android" in value else
                "iPhone/iPad" if "iphone" in value or "ipad" in value else
                "Windows" if "windows" in value else
                "macOS" if "mac os" in value or "macintosh" in value else
                "Linux" if "linux" in value else "dispositivo não identificado")
    return f"{browser} · {platform}"


async def admin_security_overview(request: web.Request) -> web.Response:
    import frs_web as fw
    actor, _ = await fw._discord_member(request)
    guild_id = fw._guild_id()
    now = int(time.time())
    current_sid = request.cookies.get("frs_site_session", "")
    current_hash = hashlib.sha256(current_sid.encode("utf-8")).hexdigest() if current_sid else ""

    with db.transaction() as conn:
        conn.execute("DELETE FROM frs_site_sessions WHERE expires_at<?", (now,))
        sessions = [dict(row) for row in conn.execute(
            """SELECT s.session_hash,s.account_id,s.created_at,s.last_seen_at,s.expires_at,
                      s.user_agent,a.username,a.display_name,a.role,a.status
               FROM frs_site_sessions s
               JOIN frs_site_accounts a ON a.id=s.account_id
               WHERE a.guild_id=? AND s.expires_at>=?
               ORDER BY CASE a.role WHEN 'director' THEN 0 WHEN 'club_manager' THEN 1 ELSE 2 END,
                        s.last_seen_at DESC LIMIT 250""",
            (guild_id, now),
        ).fetchall()]
        account_count = int(conn.execute(
            "SELECT COUNT(*) FROM frs_site_accounts WHERE guild_id=? AND status='active'",
            (guild_id,),
        ).fetchone()[0] or 0)
        events = [dict(row) for row in conn.execute(
            """SELECT al.id,al.actor_id,al.action,al.entity,al.entity_id,al.details,al.created_at,
                      sa.username AS site_username,sa.display_name AS site_display_name
               FROM audit_log al
               LEFT JOIN frs_site_accounts sa
                 ON sa.id=-al.actor_id AND al.actor_id<0 AND sa.guild_id=al.guild_id
               WHERE al.guild_id=? AND (
                   al.action LIKE 'site.account.%' OR al.action LIKE 'site.security.%')
               ORDER BY al.id DESC LIMIT 60""",
            (guild_id,),
        ).fetchall()]
        db.audit(conn, guild_id, int(actor["id"]), "site.security.sessions_viewed",
                 "security", None, "Diretoria consultou sessões e eventos de segurança.")

    public_sessions = []
    for row in sessions:
        public_sessions.append({
            "session_key": row["session_hash"],
            "account_id": int(row["account_id"]),
            "username": row["username"],
            "display_name": row["display_name"],
            "role": row["role"],
            "account_status": row["status"],
            "client": _session_client_label(row["user_agent"]),
            "created_at": row["created_at"],
            "last_seen_at": row["last_seen_at"],
            "expires_at": int(row["expires_at"]),
            "is_current": bool(current_hash and row["session_hash"] == current_hash),
        })

    return web.json_response({
        "summary": {
            "active_accounts": account_count,
            "active_sessions": len(public_sessions),
            "director_sessions": sum(1 for item in public_sessions if item["role"] == "director"),
        },
        "sessions": public_sessions,
        "events": events,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }, headers={"Cache-Control": "no-store, private"})


async def admin_revoke_session(request: web.Request) -> web.Response:
    import frs_web as fw
    actor, _ = await fw._discord_member(request)
    fw._check_same_origin(request)
    session_key = str(request.match_info.get("session_key", "")).casefold()
    if not re.fullmatch(r"[a-f0-9]{64}", session_key):
        raise web.HTTPBadRequest(text="Identificador de sessão inválido.")
    current_sid = request.cookies.get("frs_site_session", "")
    current_hash = hashlib.sha256(current_sid.encode("utf-8")).hexdigest() if current_sid else ""
    if current_hash and hmac.compare_digest(current_hash, session_key):
        raise web.HTTPConflict(text="Não é possível encerrar a sessão que está usando o painel agora.")
    with db.transaction() as conn:
        target = conn.execute(
            """SELECT s.account_id,a.username FROM frs_site_sessions s
               JOIN frs_site_accounts a ON a.id=s.account_id
               WHERE s.session_hash=? AND a.guild_id=?""",
            (session_key, fw._guild_id()),
        ).fetchone()
        if not target:
            raise web.HTTPNotFound(text="Sessão não encontrada ou já encerrada.")
        conn.execute("DELETE FROM frs_site_sessions WHERE session_hash=?", (session_key,))
        db.audit(conn, fw._guild_id(), int(actor["id"]), "site.security.session_revoked",
                 "site_account", int(target["account_id"]),
                 f"Sessão de @{target['username']} encerrada pela Diretoria.")
    return web.json_response({"revoked": True}, headers={"Cache-Control": "no-store, private"})


async def admin_revoke_account_sessions(request: web.Request) -> web.Response:
    import frs_web as fw
    actor, _ = await fw._discord_member(request)
    fw._check_same_origin(request)
    try:
        account_id = int(request.match_info["account_id"])
        data = await request.json()
        confirmation = str(data.get("confirmation", "")).strip()
    except (ValueError, TypeError, AttributeError):
        raise web.HTTPBadRequest(text="Conta ou confirmação inválida.")
    current_sid = request.cookies.get("frs_site_session", "")
    current_hash = hashlib.sha256(current_sid.encode("utf-8")).hexdigest() if current_sid else ""
    with db.transaction() as conn:
        target = conn.execute(
            "SELECT username FROM frs_site_accounts WHERE id=? AND guild_id=?",
            (account_id, fw._guild_id()),
        ).fetchone()
        if not target:
            raise web.HTTPNotFound(text="Conta FRS não encontrada.")
        if not hmac.compare_digest(confirmation.casefold(), str(target["username"]).casefold()):
            raise web.HTTPBadRequest(text="A confirmação precisa ser exatamente o usuário da conta.")
        if int(actor.get("account_id") or 0) == account_id and current_hash:
            revoked = conn.execute(
                "DELETE FROM frs_site_sessions WHERE account_id=? AND session_hash<>?",
                (account_id, current_hash),
            ).rowcount
            detail = "Outras sessões encerradas pelo titular; a sessão atual foi preservada."
        else:
            revoked = conn.execute(
                "DELETE FROM frs_site_sessions WHERE account_id=?",
                (account_id,),
            ).rowcount
            detail = "Todas as sessões encerradas pela Diretoria."
        db.audit(conn, fw._guild_id(), int(actor["id"]), "site.security.account_sessions_revoked",
                 "site_account", account_id, detail)
    return web.json_response({"revoked_count": int(revoked or 0)},
                             headers={"Cache-Control": "no-store, private"})


async def admin_reset_password(request: web.Request) -> web.Response:
    import frs_web as fw
    actor, _ = await fw._discord_member(request)
    fw._check_same_origin(request)
    try:
        account_id = int(request.match_info["account_id"])
        data = await request.json()
        password = str(data.get("password", ""))
    except (ValueError, TypeError, AttributeError):
        raise web.HTTPBadRequest(text="Conta ou senha inválida.")
    if not 10 <= len(password) <= 128:
        raise web.HTTPBadRequest(text="A nova senha precisa ter de 10 a 128 caracteres.")
    with db.transaction() as conn:
        target = conn.execute(
            "SELECT id,username FROM frs_site_accounts WHERE id=? AND guild_id=?",
            (account_id, fw._guild_id()),
        ).fetchone()
        if not target:
            raise web.HTTPNotFound(text="Conta FRS não encontrada.")
        if int(actor.get("account_id") or 0) == account_id:
            raise web.HTTPConflict(text="Para trocar sua própria senha, use Minha conta. A redefinição administrativa é para outras contas.")
        linked_actor = actor.get("provider") != "site" and conn.execute(
            "SELECT id FROM frs_site_accounts WHERE guild_id=? AND source_discord_id=? AND id=?",
            (fw._guild_id(), int(actor["id"]), account_id),
        ).fetchone()
        if linked_actor:
            raise web.HTTPConflict(text="Para trocar sua própria senha, use Minha conta.")
        conn.execute(
            "UPDATE frs_site_accounts SET password_hash=? WHERE id=? AND guild_id=?",
            (_password_hash(password), account_id, fw._guild_id()),
        )
        conn.execute("DELETE FROM frs_site_sessions WHERE account_id=?", (account_id,))
        db.audit(conn, fw._guild_id(), int(actor["id"]), "site.account.password_reset",
                 "site_account", account_id, "Senha redefinida pela Diretoria; sessões invalidadas.")
    return web.json_response({"id": account_id, "username": target["username"],
                              "message": "Senha redefinida e sessões antigas encerradas."})


async def admin_update_account(request: web.Request) -> web.Response:
    import frs_web as fw
    actor, _ = await fw._discord_member(request)
    fw._check_same_origin(request)
    try:
        account_id = int(request.match_info["account_id"])
        data = await request.json()
        role = str(data.get("role", "")).strip().casefold()
        status = str(data.get("status", "active")).strip().casefold()
    except (ValueError, TypeError, AttributeError):
        raise web.HTTPBadRequest(text="Conta ou permissão inválida.")
    if role not in {"member", "club_manager", "director"} or status not in {"active", "disabled"}:
        raise web.HTTPBadRequest(text="Permissão ou situação inválida.")
    with db.transaction() as conn:
        target = conn.execute(
            "SELECT id,username,role FROM frs_site_accounts WHERE id=? AND guild_id=?",
            (account_id, fw._guild_id()),
        ).fetchone()
        if not target:
            raise web.HTTPNotFound(text="Conta do site não encontrada.")
        if account_id == int(actor.get("account_id") or 0) and (status != "active" or role != "director"):
            raise web.HTTPConflict(text="Não é possível remover seu próprio acesso de Diretoria.")
        if target["role"] == "director" and (role != "director" or status != "active"):
            active_directors = conn.execute(
                "SELECT COUNT(*) FROM frs_site_accounts WHERE guild_id=? AND role='director' AND status='active'",
                (fw._guild_id(),),
            ).fetchone()[0]
            if int(active_directors) <= 1:
                raise web.HTTPConflict(text="A Federação precisa manter ao menos uma conta de Diretoria ativa.")
        conn.execute(
            "UPDATE frs_site_accounts SET role=?,status=? WHERE id=? AND guild_id=?",
            (role, status, account_id, fw._guild_id()),
        )
        if status != "active":
            conn.execute("DELETE FROM frs_site_sessions WHERE account_id=?", (account_id,))
        db.audit(conn, fw._guild_id(), int(actor["id"]), "site.account.permissions_updated",
                 "site_account", account_id, f"role={role};status={status}")
    return web.json_response({"id": account_id, "role": role, "status": status})
