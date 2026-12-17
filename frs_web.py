from __future__ import annotations

import asyncio
import logging
import os
import re
from pathlib import Path

from aiohttp import web

import frs_database as db
import frs_community as community

log = logging.getLogger("frs.web")
REPO_ROOT = Path(__file__).parent
WEB_ROOT = REPO_ROOT / "web"
ROOT = WEB_ROOT if WEB_ROOT.is_dir() else REPO_ROOT

# --- Autenticação Discord e área privada da Diretoria ---
import secrets
import time
from urllib.parse import urlencode
import aiohttp

_OAUTH_STATES: dict[str, tuple[str, float, str]] = {}
_WEB_SESSIONS: dict[str, dict] = {}
_ROLE_CACHE: dict[int, tuple[float, dict[str, str]]] = {}
SESSION_SECONDS = 90 * 24 * 60 * 60
SESSION_REFRESH_WINDOW = 30 * 24 * 60 * 60
STATE_SECONDS = 10 * 60
DISCORD_API = "https://discord.com/api/v10"


def _oauth_config() -> tuple[str, str, str]:
    values = (
        os.getenv("FRS_DISCORD_CLIENT_ID", "").strip(),
        os.getenv("FRS_DISCORD_CLIENT_SECRET", "").strip(),
        os.getenv("FRS_DISCORD_REDIRECT_URI", "").strip(),
    )
    if not all(values):
        raise web.HTTPServiceUnavailable(text="Login Discord ainda não configurado pela equipe.")
    return values


def _load_discord_session(request: web.Request) -> dict | None:
    """Load a revocable Discord web session from SQLite and renew it near expiry."""
    sid = request.cookies.get("frs_session", "")
    if not sid:
        return None
    import hashlib, json
    session_hash = hashlib.sha256(sid.encode("utf-8")).hexdigest()
    now = int(time.time())
    with db.connect() as conn:
        row = conn.execute(
            "SELECT user_data,expires_at FROM frs_web_sessions WHERE session_hash=?",
            (session_hash,),
        ).fetchone()
    if not row or int(row["expires_at"]) < now:
        _WEB_SESSIONS.pop(sid, None)
        if row:
            with db.transaction() as conn:
                conn.execute("DELETE FROM frs_web_sessions WHERE session_hash=?", (session_hash,))
        return None
    try:
        user = json.loads(row["user_data"])
    except (ValueError, TypeError):
        return None
    if not isinstance(user, dict) or not user.get("id"):
        return None

    expires_at = int(row["expires_at"])
    session_data = {"user": user, "expires_at": expires_at}
    if expires_at - now <= SESSION_REFRESH_WINDOW:
        expires_at = now + SESSION_SECONDS
        with db.transaction() as conn:
            changed = conn.execute(
                """UPDATE frs_web_sessions SET expires_at=?
                   WHERE session_hash=? AND expires_at>=?""",
                (expires_at, session_hash, now),
            ).rowcount
        if changed != 1:
            _WEB_SESSIONS.pop(sid, None)
            return None
        session_data["expires_at"] = expires_at
        request["frs_discord_session_refresh"] = (sid, expires_at)
    _WEB_SESSIONS[sid] = session_data
    return session_data


@web.middleware
async def _session_cookie_middleware(request: web.Request, handler):
    request["myx_trace_id"] = secrets.token_hex(16)
    request["myx_started_at"] = time.monotonic()
    try:
        response = await handler(request)
    except web.HTTPException as exc:
        response = exc
    site_refresh = request.get("frs_site_session_refresh")
    if site_refresh:
        from frs_site_auth import _session_cookie
        _session_cookie(response, site_refresh[0], site_refresh[1])
    discord_refresh = request.get("frs_discord_session_refresh")
    if discord_refresh:
        response.set_cookie(
            "frs_session", discord_refresh[0],
            max_age=max(1, int(discord_refresh[1]) - int(time.time())),
            httponly=True, secure=True, samesite="Lax", path="/",
        )

    # Defense-in-depth headers for the entire FRS site and private APIs.
    response.headers.setdefault("X-MYX-Trace-ID", request.get("myx_trace_id", ""))
    if request.path.startswith("/api/myx/") and request.get("myx_actor_id") and request.get("myx_guild_id"):
        try:
            import myx_observability
            resource = getattr(getattr(request.match_info, "route", None), "resource", None)
            route_name = getattr(resource, "canonical", request.path)
            route_code = re.sub(r"[^a-zA-Z0-9_.-]+", "_", str(route_name)).strip("_")[:140]
            elapsed = max(0, int((time.monotonic() - request.get("myx_started_at", time.monotonic())) * 1000))
            state = "success" if response.status < 400 else "failure"
            myx_observability.record_event(
                request["myx_guild_id"], request["myx_actor_id"],
                request["myx_trace_id"], "myx_web", "api_request",
                state, elapsed, f"{request.method.lower()}_{route_code}",
            )
        except Exception:
            log.warning("Não foi possível registrar evento de observabilidade MYX.")
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    response.headers.setdefault("X-Permitted-Cross-Domain-Policies", "none")
    response.headers.setdefault(
        "Content-Security-Policy",
        "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: https:; connect-src 'self'; object-src 'none'; "
        "base-uri 'self'; form-action 'self'; frame-ancestors 'none'",
    )
    if request.secure or request.headers.get("X-Forwarded-Proto", "").casefold() == "https":
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")
    if request.path == "/admin" or request.path.startswith("/api/admin/"):
        response.headers["Cache-Control"] = "no-store, private"
        response.headers["X-Robots-Tag"] = "noindex, nofollow"
    return response


def _management_role_names() -> set[str]:
    from frs_identity import MANAGEMENT_ROLES
    return {name.casefold() for name in MANAGEMENT_ROLES}


async def login(request: web.Request) -> web.Response:
    client_id, _, redirect_uri = _oauth_config()
    state, binding = secrets.token_urlsafe(32), secrets.token_urlsafe(24)
    now = time.time()
    next_path = request.query.get("next", "/admin")
    if next_path not in {"/", "/admin", "/myx", "/minha-carta", "/clube", "/conta", "/seu-clube"}:
        next_path = "/admin"
    _OAUTH_STATES[state] = (binding, now + STATE_SECONDS, next_path)
    for key, (_, expires, _) in list(_OAUTH_STATES.items()):
        if expires < now:
            _OAUTH_STATES.pop(key, None)
    query = urlencode({
        "client_id": client_id, "redirect_uri": redirect_uri,
        "response_type": "code", "scope": "identify",
        "state": state,
    })
    response = web.HTTPFound(f"https://discord.com/oauth2/authorize?{query}")
    response.set_cookie("frs_oauth_state", f"{state}.{binding}", max_age=STATE_SECONDS,
                        httponly=True, samesite="Lax", secure=True, path="/")
    return response


async def oauth_callback(request: web.Request) -> web.Response:
    # O callback nunca deve deixar uma falha externa do Discord afetar o processo do bot.
    code, state = request.query.get("code", ""), request.query.get("state", "")
    expected = _OAUTH_STATES.get(state)
    cookie = request.cookies.get("frs_oauth_state", "")
    fallback = expected[2] if expected else "/clube"

    if request.query.get("error"):
        _OAUTH_STATES.pop(state, None)
        return web.HTTPFound(f"{fallback}?login=cancelled")
    if not code or not expected or expected[1] < time.time():
        _OAUTH_STATES.pop(state, None)
        return web.HTTPFound(f"{fallback}?login=expired")
    if not secrets.compare_digest(cookie, f"{state}.{expected[0]}"):
        _OAUTH_STATES.pop(state, None)
        log.warning("Callback OAuth recusado: cookie/state não conferem.")
        return web.HTTPFound(f"{fallback}?login=invalid")

    # Consome o state somente depois de validar o vínculo com o cookie.
    _OAUTH_STATES.pop(state, None)
    try:
        client_id, client_secret, redirect_uri = _oauth_config()
        timeout = aiohttp.ClientTimeout(total=10, connect=4, sock_read=6)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(f"{DISCORD_API}/oauth2/token", data={
                "client_id": client_id, "client_secret": client_secret,
                "grant_type": "authorization_code", "code": code,
                "redirect_uri": redirect_uri,
            }, headers={"Content-Type": "application/x-www-form-urlencoded"}) as token_response:
                data = await token_response.json(content_type=None)
                if token_response.status != 200 or not isinstance(data, dict):
                    log.warning("Falha na troca OAuth Discord: HTTP %s", token_response.status)
                    return web.HTTPFound(f"{fallback}?login=discord_error")
        token = str(data.get("access_token", ""))
        if not token:
            log.warning("Discord OAuth retornou resposta sem access_token.")
            return web.HTTPFound(f"{fallback}?login=discord_error")
        expires_in = data.get("expires_in", SESSION_SECONDS)
        try:
            expires_in = max(60, min(int(expires_in), SESSION_SECONDS))
        except (TypeError, ValueError):
            expires_in = SESSION_SECONDS
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(f"{DISCORD_API}/users/@me",
                                   headers={"Authorization": f"Bearer {token}"}) as user_response:
                user_data = await user_response.json(content_type=None)
                if user_response.status != 200 or not isinstance(user_data, dict) or not user_data.get("id"):
                    return web.HTTPFound(f"{fallback}?login=discord_error")
        sid = secrets.token_urlsafe(40)
        session_expiry = time.time() + SESSION_SECONDS
        session_data = {"user": user_data, "expires_at": session_expiry}
        _WEB_SESSIONS[sid] = session_data
        import hashlib, json
        with db.transaction() as conn:
            conn.execute(
                """INSERT INTO frs_web_sessions(session_hash,discord_id,user_data,expires_at)
                   VALUES(?,?,?,?)""",
                (hashlib.sha256(sid.encode()).hexdigest(),int(user_data["id"]),
                 json.dumps(user_data),int(session_expiry)),
            )
        response = web.HTTPFound(expected[2])
        response.del_cookie("frs_oauth_state", path="/")
        response.set_cookie("frs_session", sid, max_age=SESSION_SECONDS, httponly=True,
                            samesite="Lax", secure=True, path="/")
        return response
    except (aiohttp.ClientError, asyncio.TimeoutError, ValueError, TypeError):
        log.exception("Falha de rede/processamento no callback OAuth Discord.")
        return web.HTTPFound(f"{fallback}?login=discord_error")
    except web.HTTPException:
        raise
    except Exception:
        log.exception("Erro inesperado isolado no callback OAuth Discord.")
        return web.HTTPFound(f"{fallback}?login=error")


async def logout(request: web.Request) -> web.Response:
    from frs_site_auth import logout as site_logout
    return await site_logout(request)


async def _discord_member(request: web.Request) -> tuple[dict, set[str]]:
    # Prefer native FRS accounts. Discord OAuth remains as a migration/fallback path.
    from frs_site_auth import site_identity
    site_user = await site_identity(request)
    if site_user and site_user.get("role") == "director":
        request["myx_actor_id"] = _myx_actor_id(site_user)
        request["myx_guild_id"] = _guild_id()
        return site_user, {"director", "diretoria"}
    sid = request.cookies.get("frs_session", "")
    if site_user and not sid:
        raise web.HTTPForbidden(text="Sua conta FRS não possui permissão de Diretoria.")
    session_data = _load_discord_session(request)
    if not session_data or session_data["expires_at"] < time.time():
        _WEB_SESSIONS.pop(sid, None)
        raise web.HTTPUnauthorized(text="Sessão expirada. Entre com Discord novamente.")
    user = session_data.get("user") or {}
    if not user.get("id"):
        raise web.HTTPUnauthorized(text="Sessão Discord inválida. Entre novamente.")
    user_id = int(user["id"])
    guild_id = _guild_id()
    with db.connect() as conn:
        saved = conn.execute(
            "SELECT roles FROM frs_directorate_access WHERE guild_id=? AND discord_id=? AND active=1",
            (guild_id, user_id),
        ).fetchone()
    if saved:
        try:
            import json
            request["myx_actor_id"] = user_id
            request["myx_guild_id"] = guild_id
            return user, set(json.loads(saved["roles"] or "[]"))
        except (ValueError, TypeError):
            request["myx_actor_id"] = user_id
            request["myx_guild_id"] = guild_id
            return user, {"diretoria"}
    bot_token = os.getenv("DISCORD_TOKEN", "").strip()
    if not bot_token:
        raise web.HTTPServiceUnavailable(text="Integração do bot não configurada (DISCORD_TOKEN).")
    timeout = aiohttp.ClientTimeout(total=12)
    bot_headers = {"Authorization": f"Bot {bot_token}"}
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.get(f"{DISCORD_API}/guilds/{guild_id}", headers=bot_headers) as response:
            guild = await response.json(content_type=None)
            if response.status != 200 or not isinstance(guild, dict):
                raise web.HTTPServiceUnavailable(text="O bot não consegue consultar o servidor oficial. Confira FRS_GUILD_ID e se o bot está no servidor.")
        if str(guild.get("owner_id", "")) == str(user_id):
            names = {"proprietário do servidor", "diretoria"}
        else:
            async with session.get(f"{DISCORD_API}/guilds/{guild_id}/members/{user_id}",
                                   headers=bot_headers) as response:
                member = await response.json(content_type=None)
                if response.status == 404:
                    raise web.HTTPForbidden(text="Sua conta não está no servidor definido em FRS_GUILD_ID. Confira se o ID é do servidor correto.")
                if response.status != 200 or not isinstance(member, dict):
                    raise web.HTTPServiceUnavailable(text="Não foi possível consultar seus cargos pelo bot. Confira se o bot continua no servidor oficial.")
            cached = _ROLE_CACHE.get(guild_id)
            if not cached or cached[0] < time.time():
                async with session.get(f"{DISCORD_API}/guilds/{guild_id}/roles", headers=bot_headers) as response:
                    role_data = await response.json(content_type=None)
                    if response.status != 200 or not isinstance(role_data, list):
                        raise web.HTTPServiceUnavailable(text="Não foi possível carregar os cargos do servidor.")
                    role_map = {str(role["id"]): str(role["name"]) for role in role_data}
                    _ROLE_CACHE[guild_id] = (time.time() + 300, role_map)
            else:
                role_map = cached[1]
            names = {role_map[rid].casefold() for rid in member.get("roles", []) if rid in role_map}
            if not names.intersection(_management_role_names()):
                raise web.HTTPForbidden(text="Seu usuário foi encontrado, mas não tem um cargo autorizado da Diretoria.")
    import json
    with db.transaction() as conn:
        conn.execute(
            """INSERT INTO frs_directorate_access(guild_id,discord_id,username,roles,active,authorized_at,last_seen)
               VALUES(?,?,?,?,1,CURRENT_TIMESTAMP,CURRENT_TIMESTAMP)
               ON CONFLICT(guild_id,discord_id) DO UPDATE SET
                 username=excluded.username,roles=excluded.roles,active=1,last_seen=CURRENT_TIMESTAMP""",
            (guild_id,user_id,str(user.get("global_name") or user.get("username") or ""),json.dumps(sorted(names))),
        )
    request["myx_actor_id"] = user_id
    request["myx_guild_id"] = guild_id
    return user, names


async def admin_page(request: web.Request) -> web.StreamResponse:
    page = ROOT / "admin.html"
    if not page.is_file():
        raise web.HTTPNotFound(text="Painel privado não instalado.")
    return web.FileResponse(
        page,
        headers={"Cache-Control": "no-store, no-cache, must-revalidate", "Pragma": "no-cache"},
    )


async def myx_command_center_page(request: web.Request) -> web.StreamResponse:
    """Private MYX command studio; reuses the existing Directorate access gate."""
    try:
        await _discord_member(request)
    except web.HTTPUnauthorized:
        raise web.HTTPFound("/auth/discord?next=%2Fmyx")
    page = Path(__file__).parent / "myx-studio.html"
    if not page.is_file():
        raise web.HTTPNotFound(text="MYX Command Studio não instalado.")
    return web.FileResponse(
        page,
        headers={"Cache-Control": "no-store, no-cache, must-revalidate", "Pragma": "no-cache"},
    )


async def myx_dashboard(request: web.Request) -> web.Response:
    user, roles = await _discord_member(request)
    bot_instance = request.app.get("discord_bot")
    try:
        with db.connect() as conn:
            conn.execute("SELECT 1").fetchone()
            tables = {
                row["name"] for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name IN ('myx_ai_messages','myx_ai_facts')"
                ).fetchall()
            }
        database_ok = True
    except Exception:
        database_ok = False
        tables = set()

    core_configured = bool(
        os.getenv("MYX_CORE_URL", "").strip()
        and os.getenv("MYX_CORE_API_KEY", "").strip()
    )
    local_provider_configured = any(
        os.getenv(name, "").strip()
        for name in ("GROQ_API_KEY", "KAFOX_API_KEY", "OPENROUTER_API_KEY")
    ) or bool(
        os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
        and os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
    )
    gateway_ready = bool(bot_instance and getattr(bot_instance, "is_ready", lambda: False)())
    guilds = getattr(bot_instance, "guilds", []) if bot_instance else []
    commands = getattr(bot_instance, "commands", []) if bot_instance else []
    display_name = (
        user.get("global_name")
        or user.get("display_name")
        or user.get("username")
        or user.get("name")
        or "Diretoria"
    )
    return web.json_response({
        "ok": True,
        "user": {"name": str(display_name)[:80]},
        "runtime": {
            "gateway": "online" if gateway_ready else "offline",
            "guilds": len(guilds),
            "prefix_commands": len(commands),
            "database": "online" if database_ok else "unavailable",
            "memory_schema": "ready" if {"myx_ai_messages", "myx_ai_facts"}.issubset(tables) else "pending",
            "core_configured": core_configured,
            "local_provider_configured": local_provider_configured,
            "uptime_seconds": max(0, int(time.time() - request.app.get("frs_started_at", time.time()))),
            "role_count": len(roles),
        },
        "capabilities": {
            "static_python_analysis": True,
            "static_javascript_metrics": True,
            "source_execution": False,
            "source_persistence": False,
            "external_repository_access": False,
        },
    }, headers={"Cache-Control": "no-store, private"})


async def myx_analyze_code(request: web.Request) -> web.Response:
    await _discord_member(request)
    if request.content_length is not None and request.content_length > 120 * 1024:
        raise web.HTTPRequestEntityTooLarge(max_size=120 * 1024, actual_size=request.content_length)
    try:
        payload = await request.json()
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Envie um objeto JSON válido.")
    if not isinstance(payload, dict):
        raise web.HTTPBadRequest(text="O corpo precisa ser um objeto JSON.")
    source = payload.get("source", "")
    language = payload.get("language", "python")
    try:
        from myx_code_analysis import analyze_source
        result = analyze_source(language, source)
    except ValueError as exc:
        raise web.HTTPBadRequest(text=str(exc))
    except Exception as exc:
        log.warning("Falha isolada na análise estática MYX (%s).", type(exc).__name__)
        raise web.HTTPInternalServerError(text="Não foi possível concluir a análise estática.")
    return web.json_response(result, headers={"Cache-Control": "no-store, private"})


def _myx_actor_id(user: dict) -> int:
    raw = user.get("id") or user.get("account_id")
    try:
        actor_id = int(raw)
    except (TypeError, ValueError):
        raise web.HTTPUnauthorized(text="Não foi possível identificar sua conta autorizada.")
    if actor_id <= 0:
        raise web.HTTPUnauthorized(text="Identidade de usuário inválida.")
    return actor_id


async def myx_list_tasks(request: web.Request) -> web.Response:
    await _discord_member(request)
    try:
        import myx_control_plane as control
        tasks = control.list_tasks(_guild_id(), limit=60)
    except Exception as exc:
        log.warning("Falha ao listar tarefas MYX (%s).", type(exc).__name__)
        raise web.HTTPInternalServerError(text="Não foi possível carregar as tarefas.")
    return web.json_response({"tasks": tasks, "execution_enabled": False},
                             headers={"Cache-Control": "no-store, private"})


async def myx_create_task(request: web.Request) -> web.Response:
    user, _ = await _discord_member(request)
    _check_same_origin(request)
    if request.content_length is not None and request.content_length > 24 * 1024:
        raise web.HTTPRequestEntityTooLarge(max_size=24 * 1024, actual_size=request.content_length)
    try:
        data = await request.json()
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Envie um objeto JSON válido.")
    if not isinstance(data, dict):
        raise web.HTTPBadRequest(text="O corpo precisa ser um objeto JSON.")
    try:
        import myx_control_plane as control
        task = control.create_task(
            _guild_id(),
            _myx_actor_id(user),
            title=data.get("title"),
            goal=data.get("goal"),
            task_type=data.get("task_type"),
            scope=data.get("scope"),
            plan=data.get("plan"),
            risks=data.get("risks"),
        )
    except control.ControlPlaneError as exc:
        raise web.HTTPBadRequest(text=str(exc))
    except Exception as exc:
        log.warning("Falha ao criar tarefa MYX (%s).", type(exc).__name__)
        raise web.HTTPInternalServerError(text="Não foi possível criar o rascunho.")
    return web.json_response({"task": task, "message": "Rascunho criado; nenhuma ação foi executada."},
                             status=201, headers={"Cache-Control": "no-store, private"})


async def myx_submit_task(request: web.Request) -> web.Response:
    user, _ = await _discord_member(request)
    _check_same_origin(request)
    try:
        import myx_control_plane as control
        task_id = int(request.match_info["task_id"])
        task = control.submit_for_approval(_guild_id(), task_id, _myx_actor_id(user))
    except ValueError as exc:
        raise web.HTTPBadRequest(text=str(exc))
    except Exception as exc:
        if isinstance(exc, web.HTTPException):
            raise
        log.warning("Falha ao enviar tarefa MYX (%s).", type(exc).__name__)
        raise web.HTTPInternalServerError(text="Não foi possível enviar a tarefa para aprovação.")
    return web.json_response({"task": task}, headers={"Cache-Control": "no-store, private"})


async def myx_decide_task(request: web.Request) -> web.Response:
    user, _ = await _discord_member(request)
    _check_same_origin(request)
    try:
        data = await request.json()
        if not isinstance(data, dict):
            raise ValueError("Envie uma decisão válida.")
        import myx_control_plane as control
        task_id = int(request.match_info["task_id"])
        task = control.decide_task(
            _guild_id(), task_id, _myx_actor_id(user),
            data.get("decision", ""), data.get("reason", ""),
        )
    except ValueError as exc:
        raise web.HTTPBadRequest(text=str(exc))
    except Exception as exc:
        if isinstance(exc, web.HTTPException):
            raise
        log.warning("Falha ao decidir tarefa MYX (%s).", type(exc).__name__)
        raise web.HTTPInternalServerError(text="Não foi possível registrar a decisão.")
    return web.json_response({"task": task}, headers={"Cache-Control": "no-store, private"})


async def myx_cancel_task(request: web.Request) -> web.Response:
    user, _ = await _discord_member(request)
    _check_same_origin(request)
    try:
        import myx_control_plane as control
        task_id = int(request.match_info["task_id"])
        task = control.cancel_task(_guild_id(), task_id, _myx_actor_id(user))
    except ValueError as exc:
        raise web.HTTPBadRequest(text=str(exc))
    except Exception as exc:
        if isinstance(exc, web.HTTPException):
            raise
        log.warning("Falha ao cancelar tarefa MYX (%s).", type(exc).__name__)
        raise web.HTTPInternalServerError(text="Não foi possível cancelar a tarefa.")
    return web.json_response({"task": task}, headers={"Cache-Control": "no-store, private"})


async def myx_list_agents(request: web.Request) -> web.Response:
    await _discord_member(request)
    import myx_agents
    return web.json_response(
        {"agents": myx_agents.list_agents(), "execution_enabled": False},
        headers={"Cache-Control": "no-store, private"},
    )


async def myx_agent_history(request: web.Request) -> web.Response:
    user, _ = await _discord_member(request)
    import myx_agents
    runs = myx_agents.list_runs(_guild_id(), _myx_actor_id(user), limit=25)
    return web.json_response(
        {"runs": runs, "scope": "current_user_and_guild"},
        headers={"Cache-Control": "no-store, private"},
    )


async def myx_run_agent(request: web.Request) -> web.Response:
    user, _ = await _discord_member(request)
    _check_same_origin(request)
    if request.content_length is not None and request.content_length > 16 * 1024:
        raise web.HTTPRequestEntityTooLarge(max_size=16 * 1024, actual_size=request.content_length)
    try:
        data = await request.json()
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Envie um objeto JSON válido.")
    if not isinstance(data, dict):
        raise web.HTTPBadRequest(text="O corpo precisa ser um objeto JSON.")
    task_id = data.get("task_id")
    if task_id not in (None, ""):
        try:
            task_id = int(task_id)
        except (TypeError, ValueError):
            raise web.HTTPBadRequest(text="ID da tarefa inválido.")
    else:
        task_id = None
    try:
        import myx_agents
        result = await myx_agents.run_agent(
            _guild_id(),
            _myx_actor_id(user),
            data.get("agent_id", ""),
            data.get("instruction", ""),
            task_id=task_id,
            trace_id=request.get("myx_trace_id"),
        )
    except myx_agents.AgentUnavailable as exc:
        raise web.HTTPServiceUnavailable(text=str(exc))
    except myx_agents.AgentError as exc:
        raise web.HTTPBadRequest(text=str(exc))
    except Exception as exc:
        log.warning("Falha isolada no orquestrador MYX (%s).", type(exc).__name__)
        raise web.HTTPInternalServerError(text="Não foi possível concluir a execução do agente.")
    return web.json_response({"run": result}, headers={"Cache-Control": "no-store, private"})


async def myx_delete_agent_run(request: web.Request) -> web.Response:
    user, _ = await _discord_member(request)
    _check_same_origin(request)
    try:
        run_id = int(request.match_info["run_id"])
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="ID de execução inválido.")
    import myx_agents
    removed = myx_agents.delete_run(_guild_id(), _myx_actor_id(user), run_id)
    if not removed:
        raise web.HTTPNotFound(text="Execução não encontrada nesta conta.")
    return web.json_response({"deleted": True}, headers={"Cache-Control": "no-store, private"})


async def myx_integrations_status(request: web.Request) -> web.Response:
    user, _ = await _discord_member(request)
    import myx_integrations as integrations
    return web.json_response({
        "connectors": integrations.connector_status(),
        "checks": integrations.list_checks(_guild_id(), _myx_actor_id(user), limit=12),
        "secret_values_exposed": False,
    }, headers={"Cache-Control": "no-store, private"})


async def myx_check_integration(request: web.Request) -> web.Response:
    user, _ = await _discord_member(request)
    _check_same_origin(request)
    try:
        data = await request.json()
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Envie um objeto JSON válido.")
    if not isinstance(data, dict):
        raise web.HTTPBadRequest(text="O corpo precisa ser um objeto JSON.")
    try:
        import myx_integrations as integrations
        provider = integrations.check_provider_allowed(data.get("provider", ""))
        if provider == "github":
            result = await integrations.check_github(
                _guild_id(), _myx_actor_id(user), data.get("repository", "")
            )
        else:
            result = await integrations.check_railway(_guild_id(), _myx_actor_id(user))
    except integrations.IntegrationError as exc:
        raise web.HTTPBadRequest(text=str(exc))
    except Exception as exc:
        log.warning("Falha isolada na validação de conector MYX (%s).", type(exc).__name__)
        raise web.HTTPInternalServerError(text="Não foi possível validar o conector.")
    return web.json_response({"result": result}, headers={"Cache-Control": "no-store, private"})


async def myx_observability_overview(request: web.Request) -> web.Response:
    await _discord_member(request)
    import myx_observability
    data = myx_observability.overview(_guild_id(), window_hours=24)
    return web.json_response(data, headers={"Cache-Control": "no-store, private"})


async def myx_workspace_preferences(request: web.Request) -> web.Response:
    user, _ = await _discord_member(request)
    import myx_workspace
    prefs = myx_workspace.get_preferences(_guild_id(), _myx_actor_id(user))
    return web.json_response(prefs, headers={"Cache-Control": "no-store, private"})


async def myx_save_workspace_preferences(request: web.Request) -> web.Response:
    user, _ = await _discord_member(request)
    _check_same_origin(request)
    try:
        data = await request.json()
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Envie um objeto JSON válido.")
    if not isinstance(data, dict):
        raise web.HTTPBadRequest(text="O corpo precisa ser um objeto JSON.")
    try:
        import myx_workspace
        prefs = myx_workspace.save_preferences(
            _guild_id(), _myx_actor_id(user),
            theme=data.get("theme", ""),
            density=data.get("density", ""),
            visible_modules=data.get("visible_modules"),
        )
    except myx_workspace.WorkspaceError as exc:
        raise web.HTTPBadRequest(text=str(exc))
    return web.json_response(prefs, headers={"Cache-Control": "no-store, private"})


async def myx_workspace_memory(request: web.Request) -> web.Response:
    user, _ = await _discord_member(request)
    import myx_memory
    guild_id = _guild_id()
    owner_id = _myx_actor_id(user)
    history = myx_memory.load_history(guild_id, owner_id, limit=16)
    facts = myx_memory.list_facts(
        guild_id, owner_id, limit=20, include_disabled=True
    )
    return web.json_response({
        "enabled": myx_memory.is_enabled(guild_id, owner_id),
        "history": history,
        "facts": facts,
        "message_count": len(history),
        "fact_count": len(facts),
    }, headers={"Cache-Control": "no-store, private"})


async def myx_workspace_memory_update(request: web.Request) -> web.Response:
    user, _ = await _discord_member(request)
    _check_same_origin(request)
    try:
        data = await request.json()
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Envie um objeto JSON válido.")
    if not isinstance(data, dict) or not isinstance(data.get("enabled"), bool):
        raise web.HTTPBadRequest(text="Informe enabled como true ou false.")
    import myx_memory
    myx_memory.set_enabled(_guild_id(), _myx_actor_id(user), data["enabled"])
    return web.json_response(
        {"enabled": data["enabled"]},
        headers={"Cache-Control": "no-store, private"},
    )


async def myx_workspace_memory_delete(request: web.Request) -> web.Response:
    user, _ = await _discord_member(request)
    _check_same_origin(request)
    import myx_memory
    removed = myx_memory.forget_everything(_guild_id(), _myx_actor_id(user))
    return web.json_response(
        {"enabled": False, "deleted": removed},
        headers={"Cache-Control": "no-store, private"},
    )


async def myx_workspace_chat(request: web.Request) -> web.Response:
    user, _ = await _discord_member(request)
    _check_same_origin(request)
    if request.content_length is not None and request.content_length > 64 * 1024:
        raise web.HTTPRequestEntityTooLarge(max_size=64 * 1024, actual_size=request.content_length)
    try:
        data = await request.json()
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Envie um objeto JSON válido.")
    if not isinstance(data, dict):
        raise web.HTTPBadRequest(text="O corpo precisa ser um objeto JSON.")
    try:
        import myx_workspace
        result = await myx_workspace.run_stateless_chat(
            _guild_id(), _myx_actor_id(user),
            data.get("messages", data.get("message", "")), request.get("myx_trace_id", ""),
        )
    except myx_workspace.WorkspaceError as exc:
        raise web.HTTPBadRequest(text=str(exc))
    except myx_workspace.WorkspaceUnavailable as exc:
        raise web.HTTPServiceUnavailable(text=str(exc))
    except Exception as exc:
        log.warning("Falha no chat Unified MYX (%s).", type(exc).__name__)
        raise web.HTTPInternalServerError(text="Não foi possível concluir a mensagem.")
    return web.json_response({"message": result}, headers={"Cache-Control": "no-store, private"})


async def admin_me(request: web.Request) -> web.Response:
    user, roles = await _discord_member(request)
    avatar = user.get("avatar")
    avatar_url = (f"https://cdn.discordapp.com/avatars/{user['id']}/{avatar}.png?size=128"
                  if avatar and int(user.get("id") or 0) > 0 else
                  "https://cdn.discordapp.com/embed/avatars/0.png")
    return web.json_response({
        "id": user.get("id"), "account_id": user.get("account_id"),
        "username": user.get("global_name") or user.get("username", "Diretoria"),
        "avatar": avatar_url, "roles": sorted(roles),
        "provider": user.get("provider", "discord"),
    })


async def admin_overview(request: web.Request) -> web.Response:
    await _discord_member(request)
    guild_id = _guild_id()
    queries = {
        "club_requests": "SELECT COUNT(*) FROM club_requests WHERE guild_id=? AND status='pending'",
        "pending_cases": "SELECT COUNT(*) FROM disciplinary_cases WHERE guild_id=? AND decision='pending'",
        "pending_news": "SELECT COUNT(*) FROM press_releases WHERE guild_id=? AND status='pending'",
        "matches": "SELECT COUNT(*) FROM matches WHERE guild_id=?",
        "clubs": "SELECT COUNT(*) FROM clubs WHERE guild_id=? AND status='approved'",
        "players": "SELECT COUNT(*) FROM players WHERE guild_id=? AND status='active'",
    }
    with db.connect() as conn:
        counts = {key: conn.execute(sql, (guild_id,)).fetchone()[0] for key, sql in queries.items()}
    return web.json_response(counts)




def _guild_id() -> int:
    value = os.getenv("FRS_WEB_GUILD_ID", os.getenv("FRS_GUILD_ID", "")).strip()
    if not value.isdigit():
        raise web.HTTPServiceUnavailable(
            text="Configure FRS_WEB_GUILD_ID (ou FRS_GUILD_ID) para selecionar o servidor oficial."
        )
    return int(value)


def _rows(sql: str, params: tuple = ()) -> list[dict]:
    with db.connect() as conn:
        return [dict(row) for row in conn.execute(sql, params).fetchall()]




async def player_page(request: web.Request) -> web.StreamResponse:
    try:
        player_id = int(request.match_info["player_id"])
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="ID de jogador inválido.")
    page = ROOT / "player.html"
    if not page.is_file():
        raise web.HTTPNotFound(text="Perfil de jogador não instalado.")
    player = _rows(
        """SELECT p.player_name,p.position,p.photo_url,c.name AS club_name
           FROM players p LEFT JOIN clubs c ON c.id=p.club_id
           WHERE p.id=? AND p.guild_id=? AND p.status='active' LIMIT 1""",
        (player_id, _guild_id()),
    )
    if not player:
        raise web.HTTPNotFound(text="Perfil de jogador não encontrado.")
    from html import escape as html_escape
    from urllib.parse import urlparse
    site = os.getenv("FRS_SITE_URL", "").strip().rstrip("/")
    if not site:
        site = f"{request.scheme}://{request.host}"
    base = site + f"/jogador/{player_id}"
    photo = str(player[0].get("photo_url") or "https://cdn.discordapp.com/embed/avatars/0.png")
    if not photo.startswith("https://"):
        photo = site + f"/api/players/{player_id}/photo"
    description = f"Perfil oficial FRS · {player[0]['position']} · {player[0]['club_name'] or 'Agente livre'} · Estatísticas e conquistas de carreira."
    metadata = (
        f'<meta property="og:type" content="profile">'
        f'<meta property="og:site_name" content="FRS Official">'
        f'<meta property="og:title" content="{html_escape(str(player[0]["player_name"]) + " · Carreira FRS", quote=True)}">'
        f'<meta property="og:description" content="{html_escape(description, quote=True)}">'
        f'<meta property="og:url" content="{html_escape(base, quote=True)}">'
        f'<meta property="og:image" content="{html_escape(photo, quote=True)}">'
        f'<meta name="twitter:card" content="summary_large_image">'
    )
    content = page.read_text(encoding="utf-8").replace("<head>", "<head>" + metadata, 1)
    return web.Response(text=content, content_type="text/html", charset="utf-8",
                        headers={"Cache-Control": "no-store"})


async def public_player_profile(request: web.Request) -> web.Response:
    try:
        player_id = int(request.match_info["player_id"])
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="ID de jogador inválido.")
    guild_id = _guild_id()
    with db.connect() as conn:
        player = conn.execute(
            """SELECT p.id,p.player_name,p.position,p.photo_url,p.roblox_username,p.roblox_user_id,
                      p.status,p.created_at,c.id AS club_id,c.name AS club_name,
                      c.short_name AS club_short_name,c.image_url AS club_image
               FROM players p LEFT JOIN clubs c ON c.id=p.club_id
               WHERE p.id=? AND p.guild_id=? AND p.status='active'""",
            (player_id, guild_id),
        ).fetchone()
        if not player:
            raise web.HTTPNotFound(text="Perfil não encontrado ou não está público.")
        stats = conn.execute(
            """SELECT COUNT(DISTINCT m.id) AS matches,
                      COALESCE(SUM(s.goals),0) AS goals,
                      COALESCE(SUM(s.assists),0) AS assists,
                      COALESCE(SUM(s.minutes_played),0) AS minutes_played,
                      AVG(s.rating) AS rating,
                      SUM(CASE WHEN (s.club_id=m.home_club_id AND m.home_score>m.away_score)
                                     OR (s.club_id=m.away_club_id AND m.away_score>m.home_score)
                               THEN 1 ELSE 0 END) AS wins,
                      SUM(CASE WHEN m.home_score=m.away_score THEN 1 ELSE 0 END) AS draws,
                      SUM(CASE WHEN (s.club_id=m.home_club_id AND m.home_score<m.away_score)
                                     OR (s.club_id=m.away_club_id AND m.away_score<m.home_score)
                               THEN 1 ELSE 0 END) AS losses
               FROM player_match_stats s JOIN matches m ON m.id=s.match_id
               WHERE s.guild_id=? AND s.player_id=? AND m.status='official'""",
            (guild_id, player_id),
        ).fetchone()
        club_history = [dict(r) for r in conn.execute(
            """SELECT c.id,c.name,c.short_name,
                      MIN(m.played_at) AS first_match,MAX(m.played_at) AS last_match,
                      COUNT(DISTINCT m.id) AS matches,
                      COALESCE(SUM(s.goals),0) AS goals,
                      COALESCE(SUM(s.assists),0) AS assists
               FROM player_match_stats s JOIN matches m ON m.id=s.match_id
               JOIN clubs c ON c.id=s.club_id
               WHERE s.guild_id=? AND s.player_id=? AND m.status='official'
               GROUP BY c.id,c.name,c.short_name
               ORDER BY first_match ASC""",
            (guild_id, player_id),
        ).fetchall()]
        awards = [dict(r) for r in conn.execute(
            """SELECT a.id,a.category,c.name AS competition_name,c.season
               FROM awards a JOIN competitions c ON c.id=a.competition_id
               WHERE a.guild_id=? AND a.player_id=? AND a.status='winner'
               ORDER BY c.created_at DESC,a.id DESC""",
            (guild_id, player_id),
        ).fetchall()]
        club_titles = [dict(r) for r in conn.execute(
            """SELECT DISTINCT c.id AS competition_id,c.name AS competition_name,
                      c.season,cl.name AS club_name
               FROM player_match_stats s
               JOIN matches m ON m.id=s.match_id
               JOIN competitions c ON c.id=m.competition_id
               JOIN clubs cl ON cl.id=c.champion_club_id
               WHERE s.guild_id=? AND s.player_id=? AND m.status='official'
                 AND s.club_id=c.champion_club_id
               ORDER BY c.created_at DESC""",
            (guild_id, player_id),
        ).fetchall()]
        movements = [dict(r) for r in conn.execute(
            """SELECT mv.movement_type,mv.created_at,
                      old.name AS from_club_name,new.name AS to_club_name,mv.notes
               FROM player_movements mv
               LEFT JOIN clubs old ON old.id=mv.from_club_id
               LEFT JOIN clubs new ON new.id=mv.to_club_id
               WHERE mv.guild_id=? AND mv.player_id=?
               ORDER BY mv.created_at DESC,mv.id DESC LIMIT 15""",
            (guild_id, player_id),
        ).fetchall()]
        recent_matches = [dict(r) for r in conn.execute(
            """SELECT m.id,m.played_at,m.home_score,m.away_score,
                      h.short_name AS home_team,a.short_name AS away_team,
                      c.name AS competition_name,s.goals,s.assists,s.minutes_played,s.rating,
                      CASE WHEN (s.club_id=m.home_club_id AND m.home_score>m.away_score)
                                 OR (s.club_id=m.away_club_id AND m.away_score>m.home_score)
                           THEN 'V' WHEN m.home_score=m.away_score THEN 'E' ELSE 'D' END AS outcome
               FROM player_match_stats s JOIN matches m ON m.id=s.match_id
               JOIN clubs h ON h.id=m.home_club_id JOIN clubs a ON a.id=m.away_club_id
               LEFT JOIN competitions c ON c.id=m.competition_id
               WHERE s.guild_id=? AND s.player_id=? AND m.status='official'
               ORDER BY m.played_at DESC,m.id DESC LIMIT 12""",
            (guild_id, player_id),
        ).fetchall()]
    from datetime import datetime, timezone
    try:
        joined = datetime.fromisoformat(str(player["created_at"]).replace("Z", "+00:00"))
        if joined.tzinfo is None:
            joined = joined.replace(tzinfo=timezone.utc)
        career_days = max(0, (datetime.now(timezone.utc) - joined).days)
    except (TypeError, ValueError):
        career_days = 0
    payload = dict(player)
    if not payload.get("photo_url") and payload.get("roblox_user_id"):
        payload["photo_url"] = f"/api/players/{player_id}/photo"
    payload.update({key: int(stats[key] or 0) for key in
                    ("matches","goals","assists","minutes_played","wins","draws","losses")})
    payload["rating"] = round(float(stats["rating"]), 2) if stats["rating"] is not None else None
    payload["career_days"] = career_days
    payload["club_history"] = club_history
    payload["awards"] = awards
    payload["trophies"] = _rows(
        """SELECT id,trophy_name,category,quantity,season,image_url,notes
           FROM player_trophies WHERE guild_id=? AND player_id=?
           ORDER BY category COLLATE NOCASE,trophy_name COLLATE NOCASE""",
        (guild_id, player_id),
    )
    payload["club_titles"] = club_titles
    payload["movements"] = movements
    payload["recent_matches"] = recent_matches
    return web.json_response(payload, headers={"Cache-Control": "no-store"})


async def admin_player_trophies(request: web.Request) -> web.Response:
    await _discord_member(request)
    return web.json_response(_rows(
        """SELECT t.id,t.player_id,p.player_name,t.trophy_name,t.category,t.quantity,
                  t.season,t.image_url,t.notes
           FROM player_trophies t JOIN players p ON p.id=t.player_id
           WHERE t.guild_id=? ORDER BY p.player_name COLLATE NOCASE,t.trophy_name COLLATE NOCASE""",
        (_guild_id(),),
    ))


async def admin_save_player_trophy(request: web.Request) -> web.Response:
    user, _ = await _discord_member(request)
    _check_same_origin(request)
    try:
        data = await request.json()
        player_id = int(data.get("player_id"))
        trophy_name = " ".join(str(data.get("trophy_name", "")).split()).strip()
        category = " ".join(str(data.get("category", "Competição")).split()).strip()
        quantity = int(data.get("quantity", 1))
        season = " ".join(str(data.get("season", "Carreira")).split()).strip() or "Carreira"
        image_url = str(data.get("image_url", "")).strip()
        notes = str(data.get("notes", "")).strip()
    except (ValueError, TypeError, AttributeError):
        raise web.HTTPBadRequest(text="Confira jogador, nome do troféu e quantidade.")
    if not trophy_name or len(trophy_name) > 80 or len(category) > 40:
        raise web.HTTPBadRequest(text="Nome do troféu (até 80) e categoria (até 40) são obrigatórios.")
    if not 1 <= quantity <= 999 or len(season) > 40 or len(notes) > 300:
        raise web.HTTPBadRequest(text="Quantidade, temporada ou observação fora do limite.")
    if image_url:
        from urllib.parse import urlparse
        parsed = urlparse(image_url)
        if parsed.scheme != "https" or not parsed.netloc or len(image_url) > 500:
            raise web.HTTPBadRequest(text="A miniatura precisa ser uma URL HTTPS válida.")
    guild_id = _guild_id()
    with db.transaction() as conn:
        player = conn.execute(
            "SELECT id FROM players WHERE id=? AND guild_id=? AND status='active'",
            (player_id, guild_id),
        ).fetchone()
        if not player:
            raise web.HTTPNotFound(text="Jogador ativo não encontrado.")
        conn.execute(
            """INSERT INTO player_trophies
               (guild_id,player_id,trophy_name,category,quantity,season,image_url,notes,awarded_by)
               VALUES(?,?,?,?,?,?,?,?,?)
               ON CONFLICT(guild_id,player_id,trophy_name,season) DO UPDATE SET
                 category=excluded.category,quantity=excluded.quantity,image_url=excluded.image_url,
                 notes=excluded.notes,awarded_by=excluded.awarded_by,created_at=CURRENT_TIMESTAMP""",
            (guild_id,player_id,trophy_name,category,quantity,season,image_url,notes,int(user["id"])),
        )
        row = conn.execute(
            """SELECT id FROM player_trophies
               WHERE guild_id=? AND player_id=? AND trophy_name=? AND season=?""",
            (guild_id,player_id,trophy_name,season),
        ).fetchone()
        db.audit(conn,guild_id,int(user["id"]),"web.player_trophy.saved","player_trophy",
                 int(row["id"]),f"player={player_id};name={trophy_name};quantity={quantity}")
    return web.json_response({"saved":True,"id":int(row["id"]),"quantity":quantity},status=201)


async def admin_delete_player_trophy(request: web.Request) -> web.Response:
    user, _ = await _discord_member(request)
    _check_same_origin(request)
    try:
        trophy_id = int(request.match_info["trophy_id"])
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Troféu inválido.")
    guild_id = _guild_id()
    with db.transaction() as conn:
        cur = conn.execute("DELETE FROM player_trophies WHERE id=? AND guild_id=?",
                           (trophy_id,guild_id))
        if cur.rowcount != 1:
            raise web.HTTPNotFound(text="Troféu não encontrado.")
        db.audit(conn,guild_id,int(user["id"]),"web.player_trophy.deleted","player_trophy",trophy_id)
    return web.json_response({"deleted":True,"id":trophy_id})


async def admin_match_players(request: web.Request) -> web.Response:
    await _discord_member(request)
    try:
        match_id = int(request.match_info["match_id"])
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Partida inválida.")
    guild_id = _guild_id()
    rows = _rows(
        """SELECT p.id,p.player_name,p.club_id,c.short_name AS club_short_name,
                  COALESCE(s.goals,0) AS goals,COALESCE(s.assists,0) AS assists,
                  COALESCE(s.minutes_played,0) AS minutes_played,s.rating
           FROM matches m JOIN players p ON p.guild_id=m.guild_id
             AND p.club_id IN (m.home_club_id,m.away_club_id) AND p.status='active'
           JOIN clubs c ON c.id=p.club_id
           LEFT JOIN player_match_stats s ON s.match_id=m.id AND s.player_id=p.id
           WHERE m.id=? AND m.guild_id=?
           ORDER BY c.short_name,p.player_name COLLATE NOCASE""",
        (match_id,guild_id),
    )
    if not rows:
        exists = _rows("SELECT id FROM matches WHERE id=? AND guild_id=?", (match_id,guild_id))
        if not exists:
            raise web.HTTPNotFound(text="Partida não encontrada.")
    return web.json_response(rows)


async def admin_save_player_stats(request: web.Request) -> web.Response:
    user, _ = await _discord_member(request)
    _check_same_origin(request)
    try:
        match_id = int(request.match_info["match_id"])
        data = await request.json()
        entries = data.get("players", [])
        if not isinstance(entries, list) or len(entries) > 40:
            raise ValueError
    except (ValueError, TypeError, AttributeError):
        raise web.HTTPBadRequest(text="Envie uma lista válida de jogadores.")
    guild_id = _guild_id()
    with db.transaction() as conn:
        match = conn.execute(
            """SELECT id,home_club_id,away_club_id,status FROM matches
               WHERE id=? AND guild_id=?""", (match_id,guild_id)
        ).fetchone()
        if not match or match["status"] != "official":
            raise web.HTTPConflict(text="Publique o placar oficial antes das estatísticas individuais.")
        allowed = {int(match["home_club_id"]), int(match["away_club_id"])}
        seen = set()
        saved = 0
        for item in entries:
            if not isinstance(item, dict):
                raise web.HTTPBadRequest(text="Registro individual inválido.")
            try:
                player_id = int(item.get("player_id"))
                club_id = int(item.get("club_id"))
                goals = int(item.get("goals",0))
                assists = int(item.get("assists",0))
                minutes = int(item.get("minutes_played",0))
                rating_raw = item.get("rating")
                rating = None if rating_raw in (None,"") else float(rating_raw)
            except (ValueError,TypeError):
                raise web.HTTPBadRequest(text="Gols, assistências, minutos ou nota inválidos.")
            if player_id in seen or club_id not in allowed or min(goals,assists,minutes) < 0 or minutes > 180:
                raise web.HTTPBadRequest(text="Confira jogadores duplicados, clube, gols, assistências e minutos.")
            if rating is not None and not 0 <= rating <= 10:
                raise web.HTTPBadRequest(text="A nota deve ficar entre 0 e 10.")
            player = conn.execute(
                """SELECT id FROM players WHERE id=? AND guild_id=? AND club_id=? AND status='active'""",
                (player_id,guild_id,club_id),
            ).fetchone()
            if not player:
                raise web.HTTPBadRequest(text="Um jogador não pertence mais ao clube informado ou está inativo.")
            seen.add(player_id)
            conn.execute(
                """INSERT INTO player_match_stats
                   (guild_id,match_id,player_id,club_id,goals,assists,minutes_played,rating,updated_by)
                   VALUES(?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(match_id,player_id) DO UPDATE SET
                     club_id=excluded.club_id,goals=excluded.goals,assists=excluded.assists,
                     minutes_played=excluded.minutes_played,rating=excluded.rating,
                     updated_by=excluded.updated_by,updated_at=CURRENT_TIMESTAMP""",
                (guild_id,match_id,player_id,club_id,goals,assists,minutes,rating,int(user["id"])),
            )
            saved += 1
        db.audit(conn,guild_id,int(user["id"]),"web.match.player_stats_saved",
                 "match",match_id,f"players={saved}")
    return web.json_response({"match_id":match_id,"players_saved":saved,
                              "message":"Estatísticas individuais salvas."})


async def healthz(request: web.Request) -> web.Response:
    """Railway health probe: confirms the HTTP process and SQLite are responsive."""
    try:
        with db.connect() as conn:
            conn.execute("SELECT 1").fetchone()
        return web.json_response({"ok": True, "service": "frs-web"})
    except Exception:
        log.exception("FRS health check failed.")
        return web.json_response({"ok": False, "service": "frs-web"}, status=503)


async def index(request: web.Request) -> web.StreamResponse:
    page = ROOT / "index.html"
    if not page.is_file():
        raise web.HTTPNotFound(text="FRS web interface not installed.")
    return web.FileResponse(page)


async def overview(request: web.Request) -> web.Response:
    guild_id = _guild_id()
    queries = {
        "clubs": "SELECT COUNT(*) FROM clubs WHERE guild_id=? AND status='approved'",
        "players": "SELECT COUNT(*) FROM players WHERE guild_id=? AND status='active'",
        "competitions": "SELECT COUNT(*) FROM competitions WHERE guild_id=?",
        "matches": "SELECT COUNT(*) FROM matches WHERE guild_id=?",
        "news": "SELECT COUNT(*) FROM press_releases WHERE guild_id=? AND status='published'",
    }
    with db.connect() as conn:
        counts = {key: conn.execute(sql, (guild_id,)).fetchone()[0] for key, sql in queries.items()}
    return web.json_response(counts)


async def matches(request: web.Request) -> web.Response:
    rows = _rows("""
        SELECT m.id, m.home_score, m.away_score, m.status, m.played_at,
               m.scheduled_at, m.stage, m.group_code, m.round_no,
               h.name AS home_name, h.short_name AS home_short_name,
               a.name AS away_name, a.short_name AS away_short_name,
               c.name AS competition_name, c.season
        FROM matches m
        LEFT JOIN clubs h ON h.id=m.home_club_id
        LEFT JOIN clubs a ON a.id=m.away_club_id
        LEFT JOIN competitions c ON c.id=m.competition_id
        WHERE m.guild_id=?
        ORDER BY CASE WHEN m.status IN ('live','in_progress','ao_vivo') THEN 0 ELSE 1 END,
                 COALESCE(m.scheduled_at,m.played_at) DESC
        LIMIT 100
    """, (_guild_id(),))
    return web.json_response(rows)


async def clubs(request: web.Request) -> web.Response:
    rows = _rows("""
        SELECT id, name, short_name, division, image_url, status
        FROM clubs WHERE guild_id=? AND status='approved'
        ORDER BY division COLLATE NOCASE,sort_order ASC,name COLLATE NOCASE LIMIT 200
    """, (_guild_id(),))
    return web.json_response(rows)


async def public_club_profile(request: web.Request) -> web.Response:
    try:
        club_id = int(request.match_info["club_id"])
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="ID de clube inválido.")
    guild_id = _guild_id()
    with db.connect() as conn:
        club = conn.execute(
            """SELECT id,name,short_name,division,image_url
               FROM clubs WHERE id=? AND guild_id=? AND status='approved'""",
            (club_id, guild_id),
        ).fetchone()
        if not club:
            raise web.HTTPNotFound(text="Clube não encontrado ou ainda não aprovado.")
        stats = conn.execute(
            """SELECT COUNT(m.id) AS played,
                      SUM(CASE WHEN (m.home_club_id=? AND m.home_score>m.away_score)
                                    OR (m.away_club_id=? AND m.away_score>m.home_score) THEN 1 ELSE 0 END) AS wins,
                      SUM(CASE WHEN m.home_score=m.away_score THEN 1 ELSE 0 END) AS draws,
                      SUM(CASE WHEN (m.home_club_id=? AND m.home_score<m.away_score)
                                    OR (m.away_club_id=? AND m.away_score<m.home_score) THEN 1 ELSE 0 END) AS losses,
                      SUM(CASE WHEN m.home_club_id=? THEN m.home_score
                               WHEN m.away_club_id=? THEN m.away_score ELSE 0 END) AS goals_for,
                      SUM(CASE WHEN m.home_club_id=? THEN m.away_score
                               WHEN m.away_club_id=? THEN m.home_score ELSE 0 END) AS goals_against
               FROM matches m WHERE m.guild_id=? AND m.status='official'
                 AND (m.home_club_id=? OR m.away_club_id=?)""",
            (club_id, club_id, club_id, club_id, club_id, club_id,
             club_id, club_id, guild_id, club_id, club_id),
        ).fetchone()
        roster = [dict(row) for row in conn.execute(
            """SELECT p.id,p.player_name,p.position,p.photo_url,
                      COUNT(DISTINCT m.id) AS matches,
                      COALESCE(SUM(s.goals),0) AS goals,
                      COALESCE(SUM(s.assists),0) AS assists,
                      AVG(s.rating) AS average_rating
               FROM players p
               LEFT JOIN player_match_stats s ON s.player_id=p.id AND s.guild_id=p.guild_id
               LEFT JOIN matches m ON m.id=s.match_id AND m.guild_id=s.guild_id AND m.status='official'
               WHERE p.guild_id=? AND p.club_id=? AND p.status='active'
               GROUP BY p.id,p.player_name,p.position,p.photo_url
               ORDER BY goals DESC,assists DESC,p.player_name COLLATE NOCASE""",
            (guild_id, club_id),
        ).fetchall()]
        competitions_rows = [dict(row) for row in conn.execute(
            """SELECT cp.id,cp.name,cp.season,cp.division,cp.status
               FROM competition_entries e JOIN competitions cp ON cp.id=e.competition_id
               WHERE e.guild_id=? AND e.club_id=?
               ORDER BY cp.season DESC,cp.created_at DESC LIMIT 30""",
            (guild_id, club_id),
        ).fetchall()]
        match_rows = [dict(row) for row in conn.execute(
            """SELECT m.id,m.status,m.home_score,m.away_score,m.scheduled_at,m.played_at,
                      h.name AS home_name,h.short_name AS home_short_name,
                      a.name AS away_name,a.short_name AS away_short_name,
                      cp.name AS competition_name
               FROM matches m
               JOIN clubs h ON h.id=m.home_club_id JOIN clubs a ON a.id=m.away_club_id
               LEFT JOIN competitions cp ON cp.id=m.competition_id
               WHERE m.guild_id=? AND (m.home_club_id=? OR m.away_club_id=?)
               ORDER BY CASE WHEN m.status='official' THEN 0 ELSE 1 END,
                        COALESCE(m.played_at,m.scheduled_at) DESC,m.id DESC LIMIT 12""",
            (guild_id, club_id, club_id),
        ).fetchall()]
    stats_data = {key: int(stats[key] or 0) for key in
                  ("played","wins","draws","losses","goals_for","goals_against")}
    stats_data["goal_difference"] = stats_data["goals_for"] - stats_data["goals_against"]
    stats_data["points"] = stats_data["wins"] * 3 + stats_data["draws"]
    club_data = dict(club)
    if not club_data.get("image_url"):
        club_data["image_url"] = f"/api/clubs/{club_id}/image"
    return web.json_response({"club": club_data, "stats": stats_data,
                              "roster": roster, "competitions": competitions_rows,
                              "matches": match_rows,
                              "source": "official_matches_and_federation_records"})


async def public_club_page(request: web.Request) -> web.StreamResponse:
    try:
        club_id = int(request.match_info["club_id"])
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="ID de clube inválido.")
    page = ROOT / "club_public.html"
    if not page.is_file():
        raise web.HTTPNotFound(text="Página pública de clubes não instalada.")
    club = _rows(
        "SELECT name,short_name,division,image_url FROM clubs WHERE id=? AND guild_id=? AND status='approved' LIMIT 1",
        (club_id, _guild_id()),
    )
    if not club:
        raise web.HTTPNotFound(text="Clube não encontrado ou ainda não aprovado.")
    from html import escape as html_escape
    site = os.getenv("FRS_SITE_URL", "").strip().rstrip("/") or f"{request.scheme}://{request.host}"
    page_url = site + f"/time/{club_id}"
    image_url = str(club[0].get("image_url") or "").strip()
    if not image_url.startswith("https://"):
        image_url = site + f"/api/clubs/{club_id}/image"
    description = f"Clube filiado à FRS · {club[0]['short_name']} · {club[0]['division']} · Elenco, desempenho e competições."
    metadata = (
        '<meta property="og:type" content="website">'
        '<meta property="og:site_name" content="FRS Official">'
        f'<meta property="og:title" content="{html_escape(str(club[0]["name"]) + " · FRS Official", quote=True)}">'
        f'<meta property="og:description" content="{html_escape(description, quote=True)}">'
        f'<meta property="og:url" content="{html_escape(page_url, quote=True)}">'
        f'<meta property="og:image" content="{html_escape(image_url, quote=True)}">'
        '<meta name="twitter:card" content="summary_large_image">'
    )
    content = page.read_text(encoding="utf-8").replace("<head>", "<head>" + metadata, 1)
    return web.Response(text=content, content_type="text/html", charset="utf-8",
                        headers={"Cache-Control": "no-store"})


async def players(request: web.Request) -> web.Response:
    rows = _rows("""
        SELECT p.id, p.player_name, p.position, p.photo_url, p.status,
               c.name AS club_name, c.short_name AS club_short_name
        FROM players p LEFT JOIN clubs c ON c.id=p.club_id
        WHERE p.guild_id=? AND p.status='active'
        ORDER BY p.player_name COLLATE NOCASE LIMIT 300
    """, (_guild_id(),))
    return web.json_response(rows)


async def competitions(request: web.Request) -> web.Response:
    rows = _rows("""
        SELECT id, name, season, division, status, champion_club_id,
               runner_up_club_id, closed_at, category
        FROM competitions WHERE guild_id=? AND archived_at IS NULL
        ORDER BY season DESC, sort_order ASC, created_at DESC LIMIT 100
    """, (_guild_id(),))
    return web.json_response(rows)


async def news(request: web.Request) -> web.Response:
    rows = _rows("""
        SELECT id, title, category, body, source_url, image_url, created_at
        FROM press_releases WHERE guild_id=? AND status='published'
        ORDER BY COALESCE(reviewed_at,created_at) DESC LIMIT 30
    """, (_guild_id(),))
    return web.json_response(rows)


async def public_competition_standings(request: web.Request) -> web.Response:
    try:
        competition_id = int(request.match_info["competition_id"])
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Competição inválida.")
    from frs_analytics import competition_standings
    with db.connect() as conn:
        result = competition_standings(conn, _guild_id(), competition_id)
    if not result:
        raise web.HTTPNotFound(text="Competição não encontrada ou arquivada.")
    return web.json_response(result)


async def public_leaderboards(request: web.Request) -> web.Response:
    try:
        limit = int(request.query.get("limit", "10"))
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Limite de ranking inválido.")
    from frs_analytics import player_leaderboards
    with db.connect() as conn:
        result = player_leaderboards(conn, _guild_id(), limit)
    return web.json_response(result)


async def admin_operations(request: web.Request) -> web.Response:
    await _discord_member(request)
    guild_id = _guild_id()
    queries = {
        "club_requests": "SELECT COUNT(*) FROM club_requests WHERE guild_id=? AND status='pending'",
        "press_reviews": "SELECT COUNT(*) FROM press_releases WHERE guild_id=? AND status='pending'",
        "disciplinary_cases": "SELECT COUNT(*) FROM disciplinary_cases WHERE guild_id=? AND decision='pending'",
        "player_cards": "SELECT COUNT(*) FROM player_cards WHERE guild_id=? AND status='pending'",
        "upcoming_matches": """SELECT COUNT(*) FROM matches WHERE guild_id=?
                               AND status<>'official' AND TRIM(COALESCE(scheduled_at,''))<>''""",
        "contracts_expiring": """SELECT COUNT(*) FROM player_contracts WHERE guild_id=?
                                 AND status='active' AND date(end_date) BETWEEN date('now') AND date('now','+14 days')""",
        "loans_due": """SELECT COUNT(*) FROM player_loans WHERE guild_id=?
                        AND status='active' AND date(end_date) BETWEEN date('now') AND date('now','+14 days')""",
        "matches_missing_player_stats": """SELECT COUNT(*) FROM matches m WHERE m.guild_id=?
                 AND m.status='official' AND NOT EXISTS (
                   SELECT 1 FROM player_match_stats s WHERE s.match_id=m.id AND s.guild_id=m.guild_id)""",
        "active_competitions": "SELECT COUNT(*) FROM competitions WHERE guild_id=? AND status='active' AND archived_at IS NULL",
    }
    with db.connect() as conn:
        counts = {key: int(conn.execute(sql, (guild_id,)).fetchone()[0] or 0)
                  for key, sql in queries.items()}
        recent = [dict(row) for row in conn.execute(
            """SELECT al.id,al.actor_id,al.action,al.entity,al.entity_id,al.details,al.created_at,
                      sa.username AS site_username,sa.display_name AS site_display_name
               FROM audit_log al
               LEFT JOIN frs_site_accounts sa
                 ON sa.id=-al.actor_id AND al.actor_id<0 AND sa.guild_id=al.guild_id
               WHERE al.guild_id=? ORDER BY al.id DESC LIMIT 15""",
            (guild_id,),
        ).fetchall()]
    alerts = [
        {"key": "club_requests", "label": "Solicitações de clubes aguardando análise", "count": counts["club_requests"], "priority": "high" if counts["club_requests"] else "normal"},
        {"key": "press_reviews", "label": "Matérias aguardando revisão", "count": counts["press_reviews"], "priority": "normal"},
        {"key": "disciplinary_cases", "label": "Processos STJD pendentes", "count": counts["disciplinary_cases"], "priority": "high" if counts["disciplinary_cases"] else "normal"},
        {"key": "player_cards", "label": "Cartas de jogador aguardando validação", "count": counts["player_cards"], "priority": "normal"},
        {"key": "contracts_expiring", "label": "Contratos vencendo em até 14 dias", "count": counts["contracts_expiring"], "priority": "normal"},
        {"key": "loans_due", "label": "Empréstimos com retorno em até 14 dias", "count": counts["loans_due"], "priority": "normal"},
        {"key": "upcoming_matches", "label": "Partidas com data cadastrada", "count": counts["upcoming_matches"], "priority": "normal"},
        {"key": "matches_missing_player_stats", "label": "Partidas oficiais sem estatísticas individuais", "count": counts["matches_missing_player_stats"], "priority": "normal"},
    ]
    return web.json_response({"counts": counts, "alerts": alerts, "recent_activity": recent,
                              "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})


async def admin_system_health(request: web.Request) -> web.Response:
    """Live, read-only checks for FRS code modules, routes, SQLite and integrations."""
    await _discord_member(request)
    guild_id = _guild_id()
    checked_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    checks: list[dict] = []

    def add_check(key: str, label: str, status: str, details: str) -> None:
        checks.append({"key": key, "label": label, "status": status, "details": details})

    route_paths = {route.resource.canonical for route in request.app.router.routes()}
    required_routes = {
        "/healthz", "/api/auth/me", "/api/admin/me", "/api/admin/operations",
        "/api/admin/system-health", "/denunciar", "/api/ragdoll-reports",
        "/api/ragdoll-reports/mine", "/api/admin/ragdoll-reports",
        "/api/admin/matches/{match_id}/players",
        "/api/admin/matches/{match_id}/player-stats",
        "/api/partner/workspace", "/api/partner/tournaments",
        "/api/admin/partner-tournaments", "/api/partner-tournaments",
        "/api/players/{player_id}", "/api/competitions",
        "/api/clubs", "/api/leaderboards",
    }
    missing_routes = sorted(required_routes - route_paths)
    add_check(
        "routes", "Rotas e APIs",
        "ok" if not missing_routes else "error",
        "Todas as rotas essenciais estão registradas." if not missing_routes
        else "Rotas ausentes: " + ", ".join(missing_routes),
    )

    required_tables = {
        "clubs", "players", "competitions", "competition_entries", "matches",
        "player_match_stats", "frs_site_accounts", "frs_site_sessions",
        "audit_log", "disciplinary_cases", "partners", "partner_agreements",
        "partner_deliverables", "partner_tournaments", "partner_tournament_teams",
        "ragdoll_reports", "ragdoll_report_evidence",
    }
    table_names: set[str] = set()
    database_ok = False
    database_details = "Banco indisponível."
    data_counts: dict[str, int] = {}
    try:
        with db.connect() as conn:
            conn.execute("SELECT 1").fetchone()
            table_names = {
                str(row["name"]) for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
            missing_tables = sorted(required_tables - table_names)
            integrity = str(conn.execute("PRAGMA quick_check").fetchone()[0])
            database_ok = integrity.casefold() == "ok" and not missing_tables
            database_details = (
                "SQLite íntegro; tabelas essenciais presentes."
                if database_ok else
                ("Integridade SQLite: " + integrity + ". " if integrity.casefold() != "ok" else "")
                + ("Tabelas ausentes: " + ", ".join(missing_tables) if missing_tables else "")
            )
            count_queries = {
                "clubs": "SELECT COUNT(*) FROM clubs WHERE guild_id=? AND status='approved'",
                "players": "SELECT COUNT(*) FROM players WHERE guild_id=? AND status='active'",
                "competitions": "SELECT COUNT(*) FROM competitions WHERE guild_id=?",
                "matches": "SELECT COUNT(*) FROM matches WHERE guild_id=?",
                "official_matches": "SELECT COUNT(*) FROM matches WHERE guild_id=? AND status='official'",
                "pending_reports": "SELECT COUNT(*) FROM ragdoll_reports WHERE guild_id=? AND status='pending'",
                "pending_stjd": "SELECT COUNT(*) FROM disciplinary_cases WHERE guild_id=? AND decision='pending'",
            }
            for key, sql in count_queries.items():
                if key != "pending_reports" or "ragdoll_reports" in table_names:
                    data_counts[key] = int(conn.execute(sql, (guild_id,)).fetchone()[0] or 0)
    except Exception as exc:
        log.exception("FRS live database diagnostics failed.")
        database_details = f"Falha na consulta SQLite ({type(exc).__name__})."
    add_check("database", "Banco de dados SQLite", "ok" if database_ok else "error", database_details)

    database_file = Path(db.DB_PATH)
    persistent_configured = bool(getattr(db, "PERSISTENT_DB_PATH", ""))
    try:
        db_exists = database_file.is_file()
        db_bytes = database_file.stat().st_size if db_exists else 0
    except OSError:
        db_exists, db_bytes = False, 0
    storage_ok = persistent_configured and db_exists
    add_check(
        "storage", "Volume persistente",
        "ok" if storage_ok else "warning",
        (f"Volume configurado e banco presente ({db_bytes / (1024 * 1024):.2f} MB)."
         if storage_ok else
         "Banco local encontrado, mas o caminho de volume persistente não foi confirmado."
         if db_exists else "Arquivo do banco não encontrado no caminho configurado."),
    )

    try:
        import importlib.util
        module_names = (
            "frs_core", "frs_database", "frs_site_auth", "frs_identity",
            "frs_community", "frs_analytics", "frs_operations",
            "frs_competitions", "frs_market", "frs_awards", "frs_cards",
            "frs_club_center", "frs_matchmaking", "frs_control_center",
            "frs_federation_center", "frs_press_center", "frs_reports",
            "frs_stjd", "frs_partners", "frs_web",
        )
        missing_modules = [name for name in module_names if importlib.util.find_spec(name) is None]
        add_check(
            "modules", "Módulos Python da Federação",
            "ok" if not missing_modules else "error",
            f"{len(module_names) - len(missing_modules)}/{len(module_names)} módulos encontrados."
            + ((" Ausentes: " + ", ".join(missing_modules)) if missing_modules else ""),
        )
    except Exception as exc:
        add_check("modules", "Módulos Python da Federação", "warning",
                  f"Não foi possível verificar os módulos ({type(exc).__name__}).")

    auth_ok = {"frs_site_accounts", "frs_site_sessions"}.issubset(table_names) and {
        "/api/auth/me", "/api/auth/login", "/api/auth/register"
    }.issubset(route_paths)
    add_check(
        "auth", "Contas e autenticação FRS",
        "ok" if auth_ok else "error",
        "Rotas de autenticação e tabelas de sessão disponíveis."
        if auth_ok else "Faltam rotas ou tabelas necessárias ao login FRS.",
    )

    reports_ok = {"ragdoll_reports", "ragdoll_report_evidence"}.issubset(table_names) and {
        "/denunciar", "/api/ragdoll-reports", "/api/ragdoll-reports/mine",
        "/api/admin/ragdoll-reports",
    }.issubset(route_paths)
    add_check(
        "reports", "Central de denúncias Ragdoll",
        "ok" if reports_ok else "error",
        "Recebimento, protocolos e consulta privada de provas disponíveis."
        if reports_ok else "A estrutura de denúncias ou alguma rota está ausente.",
    )

    bot = request.app.get("discord_bot")
    try:
        guild = bot.get_guild(guild_id) if bot and bot.is_ready() else None
        discord_ready = bool(bot and bot.is_ready() and guild)
        add_check(
            "discord", "Bot e servidor Discord",
            "ok" if discord_ready else "warning",
            f"Bot conectado e servidor oficial localizado ({guild.name})."
            if discord_ready else
            "Bot ainda não está pronto ou não localizou o servidor oficial no cache.",
        )
    except Exception as exc:
        add_check("discord", "Bot e servidor Discord", "warning",
                  f"Não foi possível confirmar a conexão ({type(exc).__name__}).")

    try:
        import importlib.util
        missing_voice_packages = [
            package for package in ("nacl", "davey")
            if importlib.util.find_spec(package) is None
        ]
        voice_ok = not missing_voice_packages
        add_check(
            "voice", "Recursos de voz do Discord (opcional)",
            "ok" if voice_ok else "warning",
            "Dependências de voz encontradas."
            if voice_ok else
            "Voz indisponível neste ambiente: " + ", ".join(missing_voice_packages)
            + ". O bot de texto e o site continuam independentes desse recurso.",
        )
    except Exception as exc:
        add_check("voice", "Recursos de voz do Discord (opcional)", "warning",
                  f"Não foi possível verificar dependências de voz ({type(exc).__name__}).")

    roblox_configured = bool(os.getenv("ROBLOX_OPEN_CLOUD_API_KEY", "").strip())
    add_check(
        "roblox", "Integração Roblox Open Cloud",
        "warning",
        ("Chave detectada. A permissão e a resposta externa não são testadas neste painel."
         if roblox_configured else
         "ROBLOX_OPEN_CLOUD_API_KEY não está configurada."),
    )

    stjd_ok = "disciplinary_cases" in table_names
    add_check("stjd", "Registros disciplinares / STJD",
              "ok" if stjd_ok else "error",
              "Tabela disciplinar acessível." if stjd_ok else "Tabela disciplinary_cases ausente.")

    partnership_ok = {"partners", "partner_agreements", "partner_deliverables"}.issubset(table_names)
    add_check("partners", "Parcerias institucionais",
              "ok" if partnership_ok else "error",
              "Parceiros, acordos e entregas disponíveis."
              if partnership_ok else "Faltam tabelas da central de parcerias.")
    partner_tournaments_ok = {"partner_tournaments", "partner_tournament_teams"}.issubset(table_names) and {
        "/api/partner/workspace", "/api/partner/tournaments",
        "/api/admin/partner-tournaments", "/api/partner-tournaments",
    }.issubset(route_paths)
    add_check(
        "partner_tournaments", "Torneios de parceiros",
        "ok" if partner_tournaments_ok else "error",
        "Portal de parceiros, seleção de clubes e aprovação da Diretoria disponíveis."
        if partner_tournaments_ok else "Falta a estrutura ou alguma rota de torneios de parceiros.",
    )


    error_count = sum(1 for item in checks if item["status"] == "error")
    warning_count = sum(1 for item in checks if item["status"] == "warning")
    overall = "error" if error_count else "warning" if warning_count else "ok"
    started_at = float(request.app.get("frs_started_at", time.time()))
    return web.json_response({
        "overall": overall,
        "summary": {"ok": len(checks) - error_count - warning_count,
                    "warning": warning_count, "error": error_count, "total": len(checks)},
        "checked_at": checked_at,
        "uptime_seconds": max(0, int(time.time() - started_at)),
        "source": {
            "branch": os.getenv("RAILWAY_GIT_BRANCH", ""),
            "commit": os.getenv("RAILWAY_GIT_COMMIT_SHA", ""),
        },
        "statistics": data_counts,
        "checks": checks,
    })


def _check_same_origin(request: web.Request) -> None:
    origin = request.headers.get("Origin")
    if origin:
        from urllib.parse import urlparse
        parsed = urlparse(origin)
        if parsed.netloc.casefold() != request.host.casefold():
            raise web.HTTPForbidden(text="Origem da solicitação não autorizada.")


async def admin_competitions(request: web.Request) -> web.Response:
    await _discord_member(request)
    rows = _rows(
        """SELECT cp.id,cp.name,cp.season,cp.division,cp.status,cp.category,
                  cp.sort_order,cp.archived_at,COUNT(e.id) AS club_count
           FROM competitions cp
           LEFT JOIN competition_entries e ON e.competition_id=cp.id AND e.guild_id=cp.guild_id
           WHERE cp.guild_id=?
           GROUP BY cp.id
           ORDER BY cp.season DESC,cp.sort_order ASC,cp.id DESC LIMIT 200""",
        (_guild_id(),),
    )
    return web.json_response(rows)


async def admin_pending_clubs(request: web.Request) -> web.Response:
    await _discord_member(request)
    rows = _rows(
        """SELECT id,name,short_name,division,status,created_at
           FROM clubs WHERE guild_id=? AND status='pending'
           ORDER BY created_at ASC,id ASC LIMIT 100""",
        (_guild_id(),),
    )
    return web.json_response(rows)


async def admin_decide_pending_club(request: web.Request) -> web.Response:
    user, _ = await _discord_member(request)
    _check_same_origin(request)
    try:
        club_id = int(request.match_info["club_id"])
        data = await request.json()
        decision = str(data.get("decision", "")).strip().casefold()
    except (ValueError, TypeError, KeyError, AttributeError):
        raise web.HTTPBadRequest(text="Cadastro ou decisão de clube inválidos.")
    if decision not in {"approved", "rejected"}:
        raise web.HTTPBadRequest(text="Escolha aprovar ou rejeitar.")
    guild_id = _guild_id()
    with db.transaction() as conn:
        club = conn.execute(
            "SELECT id,name,division,status FROM clubs WHERE id=? AND guild_id=? AND status='pending'",
            (club_id, guild_id),
        ).fetchone()
        if not club:
            raise web.HTTPConflict(text="Este cadastro já foi analisado ou não existe.")
        if decision == "approved":
            total = conn.execute(
                "SELECT COUNT(*) FROM clubs WHERE guild_id=? AND division=? AND status='approved'",
                (guild_id, club["division"]),
            ).fetchone()[0]
            if total >= 12:
                raise web.HTTPConflict(text="Essa divisão já atingiu o limite de 12 clubes.")
        updated = conn.execute(
            "UPDATE clubs SET status=? WHERE id=? AND guild_id=? AND status='pending'",
            (decision, club_id, guild_id),
        ).rowcount
        if updated != 1:
            raise web.HTTPConflict(text="O cadastro foi alterado por outra pessoa. Atualize a fila.")
        db.audit(
            conn, guild_id, int(user["id"]),
            f"web.club.direct_request_{decision}", "club", club_id, club["name"],
        )
    return web.json_response({
        "id": club_id, "decision": decision,
        "message": f"Clube {club['name']} " + ("aprovado." if decision == "approved" else "rejeitado."),
    })


async def admin_clubs(request: web.Request) -> web.Response:
    await _discord_member(request)
    rows = _rows(
        """SELECT c.id,c.name,c.short_name,c.division,c.sort_order,c.status,
                  (c.status='archived') AS archived,
                  (SELECT COUNT(*) FROM competition_entries e
                   JOIN competitions cp ON cp.id=e.competition_id
                   WHERE e.guild_id=c.guild_id AND e.club_id=c.id
                     AND cp.status IN ('planned','active') AND cp.archived_at IS NULL) AS active_competitions
           FROM clubs c
           WHERE c.guild_id=? AND c.status IN ('approved','archived')
           ORDER BY c.status ASC,c.division COLLATE NOCASE,c.sort_order ASC,c.name COLLATE NOCASE LIMIT 300""",
        (_guild_id(),),
    )
    return web.json_response(rows)


async def admin_update_competition(request: web.Request) -> web.Response:
    user, _ = await _discord_member(request)
    _check_same_origin(request)
    try:
        competition_id = int(request.match_info["competition_id"])
        data = await request.json()
        if not isinstance(data, dict):
            raise ValueError
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Dados da competição inválidos.")
    allowed_categories = {"league", "cup", "friendly", "other"}
    updates = {}
    if "category" in data:
        category = str(data.get("category", "")).strip().casefold()
        if category not in allowed_categories:
            raise web.HTTPBadRequest(text="Tipo de competição inválido.")
        updates["category"] = category
    if "sort_order" in data:
        try:
            order = int(data["sort_order"])
        except (TypeError, ValueError):
            raise web.HTTPBadRequest(text="A ordem precisa ser um número inteiro.")
        if not 0 <= order <= 99999:
            raise web.HTTPBadRequest(text="A ordem precisa ficar entre 0 e 99999.")
        updates["sort_order"] = order
    if "archived" in data:
        if not isinstance(data["archived"], bool):
            raise web.HTTPBadRequest(text="O campo de arquivamento precisa ser verdadeiro ou falso.")
        updates["archived_at"] = time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime()) if data["archived"] else None
    if not updates:
        raise web.HTTPBadRequest(text="Nenhuma alteração informada.")
    guild_id = _guild_id()
    with db.transaction() as conn:
        current = conn.execute(
            "SELECT id,name,season FROM competitions WHERE id=? AND guild_id=?",
            (competition_id, guild_id),
        ).fetchone()
        if not current:
            raise web.HTTPNotFound(text="Competição não encontrada.")
        assignments = ",".join(f"{column}=?" for column in updates)
        conn.execute(
            f"UPDATE competitions SET {assignments} WHERE id=? AND guild_id=?",
            (*updates.values(), competition_id, guild_id),
        )
        db.audit(conn, guild_id, int(user["id"]), "web.competition.organized",
                 "competition", competition_id, ";".join(f"{k}={v}" for k, v in updates.items()))
    return web.json_response({"id": competition_id, "message": "Organização da competição salva."})


async def admin_update_club(request: web.Request) -> web.Response:
    user, _ = await _discord_member(request)
    _check_same_origin(request)
    try:
        club_id = int(request.match_info["club_id"])
        data = await request.json()
        if not isinstance(data, dict):
            raise ValueError
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Dados do clube inválidos.")
    updates = {}
    if "division" in data:
        division = " ".join(str(data.get("division", "")).split())
        if division not in {"Primeira Divisão", "Segunda Divisão"}:
            raise web.HTTPBadRequest(text="Selecione uma divisão válida.")
        updates["division"] = division
    if "sort_order" in data:
        try:
            order = int(data["sort_order"])
        except (TypeError, ValueError):
            raise web.HTTPBadRequest(text="A ordem precisa ser um número inteiro.")
        if not 0 <= order <= 99999:
            raise web.HTTPBadRequest(text="A ordem precisa ficar entre 0 e 99999.")
        updates["sort_order"] = order
    if "archived" in data:
        if not isinstance(data["archived"], bool):
            raise web.HTTPBadRequest(text="O campo de arquivamento precisa ser verdadeiro ou falso.")
        updates["status"] = "archived" if data["archived"] else "approved"
    if not updates:
        raise web.HTTPBadRequest(text="Nenhuma alteração informada.")
    guild_id = _guild_id()
    with db.transaction() as conn:
        current = conn.execute(
            "SELECT id,name,division,status FROM clubs WHERE id=? AND guild_id=? AND status IN ('approved','archived')",
            (club_id, guild_id),
        ).fetchone()
        if not current:
            raise web.HTTPNotFound(text="Clube não encontrado.")
        archiving = updates.get("status") == "archived" and current["status"] != "archived"
        restoring = updates.get("status") == "approved" and current["status"] == "archived"
        if archiving:
            conn.execute(
                """DELETE FROM competition_entries
                   WHERE guild_id=? AND club_id=? AND competition_id IN (
                     SELECT id FROM competitions WHERE guild_id=?
                       AND status IN ('planned','active') AND archived_at IS NULL
                   )""",
                (guild_id, club_id, guild_id),
            )
        if "division" in updates and updates["division"] != current["division"]:
            active_entry = conn.execute(
                """SELECT cp.name FROM competition_entries e JOIN competitions cp ON cp.id=e.competition_id
                   WHERE e.guild_id=? AND e.club_id=? AND cp.status IN ('planned','active')
                     AND cp.archived_at IS NULL LIMIT 1""",
                (guild_id, club_id),
            ).fetchone()
            if active_entry:
                raise web.HTTPConflict(text=f"Retire o clube de '{active_entry['name']}' antes de mudar sua divisão.")
        assignments = ",".join(f"{column}=?" for column in updates)
        conn.execute(f"UPDATE clubs SET {assignments} WHERE id=? AND guild_id=?",
                     (*updates.values(), club_id, guild_id))
        action = "web.club.archived" if archiving else ("web.club.restored" if restoring else "web.club.organized")
        db.audit(conn, guild_id, int(user["id"]), action, "club", club_id,
                 f"name={current['name']};" + ";".join(f"{k}={v}" for k,v in updates.items()))
    return web.json_response({
        "id":club_id,"status":updates.get("status",current["status"]),
        "message":"Time arquivado; elenco e histórico preservados." if archiving
                  else "Time restaurado no portal." if restoring else "Organização do clube salva."
    })


async def admin_delete_club(request: web.Request) -> web.Response:
    """Delete only unused clubs; preserve all player and competition history."""
    user, _ = await _discord_member(request)
    _check_same_origin(request)
    try:
        club_id = int(request.match_info["club_id"])
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Identificação do time inválida.")
    guild_id = _guild_id()
    safe_children = {"club_members", "club_announcements", "club_messages", "club_media"}
    with db.transaction() as conn:
        club = conn.execute("SELECT id,name,status FROM clubs WHERE id=? AND guild_id=?",
                            (club_id,guild_id)).fetchone()
        if not club:
            raise web.HTTPNotFound(text="Time não encontrado.")
        blockers=[]
        tables=[row["name"] for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()]
        for table in tables:
            qt=table.replace('"','""')
            for fk in conn.execute(f'PRAGMA foreign_key_list("{qt}")').fetchall():
                if str(fk["table"]).casefold()!="clubs" or table in safe_children:
                    continue
                col=str(fk["from"]).replace('"','""')
                cols={row["name"] for row in conn.execute(f'PRAGMA table_info("{qt}")').fetchall()}
                where=f'"{col}"=?';params=[club_id]
                if "guild_id" in cols:
                    where+=' AND "guild_id"=?';params.append(guild_id)
                count=int(conn.execute(f'SELECT COUNT(*) FROM "{qt}" WHERE {where}',params).fetchone()[0] or 0)
                if count:blockers.append((table,count))
        if blockers:
            labels={"players":"jogadores","matches":"partidas","competition_entries":"inscrições em campeonatos",
                    "season_movements":"histórico de divisões","player_match_stats":"estatísticas de partidas",
                    "player_contracts":"contratos","player_loans":"empréstimos","player_movements":"movimentações",
                    "transfers":"transferências","friendly_challenges":"amistosos","awards":"premiações",
                    "partner_tournament_teams":"torneios de parceiros e seus registros históricos"}
            details=", ".join(f"{labels.get(t,t)}: {n}" for t,n in blockers)
            raise web.HTTPConflict(text=f"Não é seguro excluir este time: há registros vinculados ({details}). "
                                         "Use Arquivar time para preservar o histórico.")
        for table in safe_children:
            cols={row["name"] for row in conn.execute(f'PRAGMA table_info("{table}")').fetchall()}
            if "club_id" in cols and "guild_id" in cols:
                conn.execute(f'DELETE FROM "{table}" WHERE guild_id=? AND club_id=?',(guild_id,club_id))
            elif "club_id" in cols:
                conn.execute(f'DELETE FROM "{table}" WHERE club_id=?',(club_id,))
        conn.execute("UPDATE club_requests SET approved_club_id=NULL WHERE guild_id=? AND approved_club_id=?",
                     (guild_id,club_id))
        db.audit(conn,guild_id,int(user["id"]),"web.club.deleted","club",club_id,
                 f"name={club['name']};status={club['status']}")
        conn.execute("DELETE FROM clubs WHERE id=? AND guild_id=?",(club_id,guild_id))
    return web.json_response({"id":club_id,"deleted":True,
                              "message":"Time excluído sem apagar histórico esportivo vinculado."})


async def admin_remove_competition_entry(request: web.Request) -> web.Response:
    user, _ = await _discord_member(request)
    _check_same_origin(request)
    try:
        competition_id = int(request.match_info["competition_id"])
        club_id = int(request.match_info["club_id"])
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Competição ou clube inválido.")
    guild_id = _guild_id()
    with db.transaction() as conn:
        comp = conn.execute(
            "SELECT id,name,status FROM competitions WHERE id=? AND guild_id=?",
            (competition_id, guild_id),
        ).fetchone()
        if not comp:
            raise web.HTTPNotFound(text="Competição não encontrada.")
        if comp["status"] != "planned":
            raise web.HTTPConflict(text="Só é possível retirar clubes de competições ainda não iniciadas.")
        played = conn.execute(
            """SELECT 1 FROM matches WHERE guild_id=? AND competition_id=?
               AND (home_club_id=? OR away_club_id=?) LIMIT 1""",
            (guild_id, competition_id, club_id, club_id),
        ).fetchone()
        if played:
            raise web.HTTPConflict(text="Este clube já aparece no calendário. Preserve a inscrição e o histórico da competição.")
        cur = conn.execute(
            "DELETE FROM competition_entries WHERE guild_id=? AND competition_id=? AND club_id=?",
            (guild_id, competition_id, club_id),
        )
        if not cur.rowcount:
            raise web.HTTPNotFound(text="Inscrição do clube não encontrada.")
        db.audit(conn, guild_id, int(user["id"]), "web.competition.club_removed",
                 "competition", competition_id, f"club_id={club_id}")
    return web.json_response({"competition_id": competition_id, "club_id": club_id,
                              "message": "Clube retirado da competição. O cadastro do clube e o elenco foram preservados."})



def _register_competition_clubs(conn, guild_id: int, competition_id: int, club_ids: list[int], actor_id: int) -> dict:
    """Inscreve em lote clubes aprovados da mesma divisão, sem ultrapassar 12 vagas."""
    comp = conn.execute(
        "SELECT id,name,division,status,archived_at FROM competitions WHERE id=? AND guild_id=?",
        (competition_id, guild_id),
    ).fetchone()
    if not comp:
        raise ValueError("Competição não encontrada neste servidor.")
    if comp["status"] != "planned" or comp["archived_at"]:
        raise ValueError("As inscrições só podem ser alteradas em campeonatos planejados e não arquivados.")
    if not club_ids or len(club_ids) > 200 or len(set(club_ids)) != len(club_ids):
        raise ValueError("Selecione pelo menos um clube, sem repetir opções.")
    if any(not isinstance(value, int) or value <= 0 for value in club_ids):
        raise ValueError("Um ou mais clubes selecionados são inválidos.")
    placeholders = ",".join("?" for _ in club_ids)
    clubs = conn.execute(
        f"""SELECT id,name,short_name,division FROM clubs
            WHERE guild_id=? AND status='approved' AND division=? AND id IN ({placeholders})
            ORDER BY sort_order ASC,name COLLATE NOCASE""",
        (guild_id, comp["division"], *club_ids),
    ).fetchall()
    if len(clubs) != len(club_ids):
        raise ValueError("Todos os clubes precisam estar aprovados e pertencer à mesma divisão do campeonato.")
    existing_ids = {
        int(row["club_id"]) for row in conn.execute(
            "SELECT club_id FROM competition_entries WHERE guild_id=? AND competition_id=?",
            (guild_id, competition_id),
        ).fetchall()
    }
    new_clubs = [club for club in clubs if int(club["id"]) not in existing_ids]
    if len(existing_ids) + len(new_clubs) > 12:
        raise ValueError(f"O campeonato aceita no máximo 12 clubes. Já inscritos: {len(existing_ids)}; selecionados novos: {len(new_clubs)}.")
    for club in new_clubs:
        conn.execute(
            "INSERT INTO competition_entries(guild_id,competition_id,club_id) VALUES(?,?,?)",
            (guild_id, competition_id, int(club["id"])),
        )
    if new_clubs:
        db.audit(
            conn, guild_id, actor_id, "web.competition.clubs_enrolled",
            "competition", competition_id,
            "club_ids=" + ",".join(str(int(club["id"])) for club in new_clubs),
        )
    return {
        "competition_id": competition_id,
        "added": [{"id": int(club["id"]), "name": club["name"], "short_name": club["short_name"]} for club in new_clubs],
        "already_enrolled": [int(club["id"]) for club in clubs if int(club["id"]) in existing_ids],
        "total": len(existing_ids) + len(new_clubs),
        "capacity": 12,
    }


async def admin_competition_entries(request: web.Request) -> web.Response:
    await _discord_member(request)
    try:
        competition_id = int(request.match_info["competition_id"])
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Competição inválida.")
    guild_id = _guild_id()
    with db.connect() as conn:
        comp = conn.execute(
            "SELECT id,name,season,division,status,archived_at FROM competitions WHERE id=? AND guild_id=?",
            (competition_id, guild_id),
        ).fetchone()
        if not comp:
            raise web.HTTPNotFound(text="Competição não encontrada.")
        entries = conn.execute(
            """SELECT c.id,c.name,c.short_name,c.division,c.sort_order,
                      COUNT(DISTINCT p.id) AS player_count
               FROM competition_entries e JOIN clubs c ON c.id=e.club_id
               LEFT JOIN players p ON p.guild_id=c.guild_id AND p.club_id=c.id AND p.status='active'
               WHERE e.guild_id=? AND e.competition_id=?
               GROUP BY c.id,c.name,c.short_name,c.division,c.sort_order
               ORDER BY c.sort_order ASC,c.name COLLATE NOCASE""",
            (guild_id, competition_id),
        ).fetchall()
        eligible = conn.execute(
            """SELECT c.id,c.name,c.short_name,c.division,
                      COUNT(DISTINCT p.id) AS player_count
               FROM clubs c
               LEFT JOIN players p ON p.guild_id=c.guild_id AND p.club_id=c.id AND p.status='active'
               WHERE c.guild_id=? AND c.status='approved' AND c.division=?
                 AND NOT EXISTS (
                     SELECT 1 FROM competition_entries e
                     WHERE e.guild_id=c.guild_id AND e.competition_id=? AND e.club_id=c.id
                 )
               GROUP BY c.id,c.name,c.short_name,c.division
               ORDER BY c.sort_order ASC,c.name COLLATE NOCASE""",
            (guild_id, comp["division"], competition_id),
        ).fetchall()
    return web.json_response({
        "competition": dict(comp),
        "entries": [dict(row) for row in entries],
        "eligible_clubs": [dict(row) for row in eligible],
        "capacity": 12,
    })


async def admin_save_competition_entries(request: web.Request) -> web.Response:
    user, _ = await _discord_member(request)
    _check_same_origin(request)
    try:
        competition_id = int(request.match_info["competition_id"])
        data = await request.json()
        all_eligible = data.get("all_eligible") is True
        raw_ids = data.get("club_ids", [])
        if not all_eligible and (not isinstance(raw_ids, list) or not raw_ids):
            raise ValueError
        club_ids = [] if all_eligible else [int(value) for value in raw_ids]
    except (ValueError, TypeError, AttributeError):
        raise web.HTTPBadRequest(text="Selecione os clubes que deseja inscrever.")
    guild_id = _guild_id()
    try:
        with db.transaction() as conn:
            if all_eligible:
                comp = conn.execute(
                    "SELECT division FROM competitions WHERE id=? AND guild_id=?",
                    (competition_id, guild_id),
                ).fetchone()
                if not comp:
                    raise ValueError("Competição não encontrada neste servidor.")
                club_ids = [
                    int(row["id"]) for row in conn.execute(
                        "SELECT id FROM clubs WHERE guild_id=? AND division=? AND status='approved' ORDER BY name COLLATE NOCASE",
                        (guild_id, comp["division"]),
                    ).fetchall()
                ]
                if not club_ids:
                    raise ValueError("Não existem clubes aprovados nesta divisão.")
            result = _register_competition_clubs(
                conn, guild_id, competition_id, club_ids, int(user["id"])
            )
    except ValueError as exc:
        raise web.HTTPConflict(text=str(exc))
    return web.json_response({
        **result,
        "message": f"{len(result['added'])} clube(s) inscrito(s). {result['total']}/12 vagas ocupadas.",
    })


async def admin_club_requests(request: web.Request) -> web.Response:
    await _discord_member(request)
    rows = _rows(
        """SELECT cr.id,cr.requester_id,cr.club_name,cr.division,cr.created_at,
                  CASE WHEN cr.image_data IS NOT NULL THEN 1 ELSE 0 END AS has_image,
                  sa.username AS requester_username,sa.display_name AS requester_name
           FROM club_requests cr
           LEFT JOIN frs_site_accounts sa
             ON sa.id=-cr.requester_id AND cr.requester_id<0 AND sa.guild_id=cr.guild_id
           WHERE cr.guild_id=? AND cr.status='pending'
           ORDER BY cr.created_at ASC LIMIT 100""",
        (_guild_id(),),
    )
    return web.json_response(rows)


async def _notify_club_decision(request: web.Request, club_request: dict,
                                   decision: str, club_id: int | None,
                                   short_name: str | None, actor_id: int) -> dict:
    """Atualiza o ticket e avisa o solicitante pelo próprio bot conectado."""
    bot = request.app.get("discord_bot")
    result = {"ticket_notified": False, "requester_dm_sent": False}
    if int(club_request.get("requester_id") or 0) < 0:
        return result
    if bot is None:
        return result
    import discord

    guild = bot.get_guild(int(club_request["guild_id"]))
    if guild is None:
        try:
            guild = await bot.fetch_guild(int(club_request["guild_id"]))
        except (discord.HTTPException, discord.NotFound):
            log.warning("Não foi possível localizar o servidor para notificar o pedido #%s",
                        club_request["id"])
            return result

    if decision == "approved":
        details = (
            f"**Clube:** {club_request['club_name']}\n"
            f"**ID FRS:** FRS-C{int(club_id):04d}\n"
            f"**Sigla:** {short_name}\n"
            f"**Divisão:** {club_request['division']}"
        )
        title = "✅ Solicitação de clube aprovada"
        channel_suffix = "aprovado"
        dm_text = (
            f"Seu pedido de cadastro do clube **{club_request['club_name']}** foi aprovado pela Diretoria da FRS.\n"
            f"ID: **FRS-C{int(club_id):04d}** · Sigla: **{short_name}** · Divisão: **{club_request['division']}**."
        )
    else:
        details = (
            f"**Clube:** {club_request['club_name']}\n"
            "A Diretoria decidiu não aprovar esta solicitação. Se precisar, entre em contato com a equipe."
        )
        title = "❌ Solicitação de clube rejeitada"
        channel_suffix = "rejeitado"
        dm_text = (
            f"A solicitação de cadastro do clube **{club_request['club_name']}** foi rejeitada pela Diretoria da FRS. "
            "Entre em contato com a equipe caso precise de esclarecimentos."
        )

    channel_id = club_request.get("ticket_channel_id")
    if channel_id:
        try:
            channel = guild.get_channel(int(channel_id))
            if channel is None:
                channel = await guild.fetch_channel(int(channel_id))
            embed = discord.Embed(
                title=title,
                description=details,
                color=(discord.Color.green() if decision == "approved" else discord.Color.red()),
            )
            embed.add_field(name="Analisado por", value=f"<@{actor_id}>", inline=False)
            await channel.send(embed=embed, allowed_mentions=discord.AllowedMentions.none())
            await channel.edit(
                name=f"clube-{channel_suffix}-{int(club_request['id'])}"[:95],
                reason=f"Decisão da Diretoria no Tactical Center · pedido #{club_request['id']}",
            )
            result["ticket_notified"] = True
        except (discord.Forbidden, discord.HTTPException, discord.NotFound):
            log.exception("Falha ao atualizar ticket do pedido de clube #%s", club_request["id"])

    try:
        member = guild.get_member(int(club_request["requester_id"]))
        if member is None:
            member = await guild.fetch_member(int(club_request["requester_id"]))
        await member.send(dm_text, allowed_mentions=discord.AllowedMentions.none())
        result["requester_dm_sent"] = True
    except (discord.Forbidden, discord.HTTPException, discord.NotFound):
        log.info("Não foi possível enviar DM ao solicitante do pedido #%s", club_request["id"])

    return result


async def admin_decide_club_request(request: web.Request) -> web.Response:
    user, _ = await _discord_member(request)
    _check_same_origin(request)
    try:
        request_id = int(request.match_info["request_id"])
        data = await request.json()
        decision = str(data.get("decision", "")).strip().casefold()
    except (ValueError, TypeError, KeyError, AttributeError):
        raise web.HTTPBadRequest(text="Solicitação ou decisão inválida.")
    if decision not in {"approved", "rejected"}:
        raise web.HTTPBadRequest(text="Escolha aprovar ou rejeitar.")
    guild_id = _guild_id()
    try:
        with db.transaction() as conn:
            club_request = conn.execute(
                """SELECT * FROM club_requests
                   WHERE id=? AND guild_id=? AND status='pending'""",
                (request_id, guild_id),
            ).fetchone()
            if not club_request:
                raise web.HTTPConflict(text="Essa solicitação já foi analisada ou não existe.")
            club_request = dict(club_request)
            if decision == "approved":
                total = conn.execute(
                    """SELECT COUNT(*) FROM clubs
                       WHERE guild_id=? AND division=? AND status='approved'""",
                    (guild_id, club_request["division"]),
                ).fetchone()[0]
                if total >= 12:
                    raise web.HTTPConflict(text="Essa divisão já atingiu o limite de 12 clubes.")
                from frs_club_center import _make_short_name
                base = _make_short_name(club_request["club_name"], request_id)
                short_name, suffix = base, 0
                while conn.execute(
                    "SELECT 1 FROM clubs WHERE guild_id=? AND short_name=?",
                    (guild_id, short_name),
                ).fetchone():
                    suffix += 1
                    short_name = f"{base[:5]}{suffix:03d}"[:8]
                image_data = club_request.get("image_data")
                image_mime = club_request.get("image_mime")
                cur = conn.execute(
                    """INSERT INTO clubs(guild_id,name,short_name,division,status,image_data,image_mime,image_url)
                       VALUES(?,?,?,?,'approved',?,?,?)""",
                    (guild_id, club_request["club_name"], short_name, club_request["division"],
                     image_data, image_mime, ""),
                )
                club_id = int(cur.lastrowid)
                if image_data:
                    conn.execute("UPDATE clubs SET image_url=? WHERE id=?",
                                 (f"/api/clubs/{club_id}/image",club_id))
                conn.execute(
                    """INSERT INTO club_members(guild_id,club_id,discord_id,role,status,added_by)
                       VALUES(?,?,?,'president','active',?)""",
                    (guild_id, club_id, int(club_request["requester_id"]), int(user["id"])),
                )
                updated = conn.execute(
                    """UPDATE club_requests SET status='approved',approved_club_id=?,
                       decided_by=?,decided_at=CURRENT_TIMESTAMP
                       WHERE id=? AND guild_id=? AND status='pending'""",
                    (club_id, int(user["id"]), request_id, guild_id),
                ).rowcount
                if not updated:
                    raise web.HTTPConflict(text="A solicitação foi alterada por outra pessoa.")
                db.audit(conn, guild_id, int(user["id"]), "web.club.request_approved",
                         "club", club_id, f"request={request_id};name={club_request['club_name']}")
            else:
                updated = conn.execute(
                    """UPDATE club_requests SET status='rejected',decided_by=?,
                       decided_at=CURRENT_TIMESTAMP
                       WHERE id=? AND guild_id=? AND status='pending'""",
                    (int(user["id"]), request_id, guild_id),
                ).rowcount
                if not updated:
                    raise web.HTTPConflict(text="A solicitação foi alterada por outra pessoa.")
                club_id = None
                short_name = None
                db.audit(conn, guild_id, int(user["id"]), "web.club.request_rejected",
                         "club_request", request_id, club_request["club_name"])
    except web.HTTPException:
        raise
    except Exception as exc:
        if "UNIQUE constraint failed" in str(exc):
            raise web.HTTPConflict(text="Já existe um clube com esse nome.")
        log.exception("Falha ao analisar solicitação de clube pelo Tactical Center")
        raise web.HTTPInternalServerError(text="Não foi possível concluir a análise.")
    notifications = await _notify_club_decision(
        request, club_request, decision, club_id, short_name, int(user["id"])
    )
    return web.json_response({
        "id": request_id, "decision": decision, "club_id": club_id,
        "short_name": short_name, "notifications": notifications,
        "message": "Solicitação analisada.",
    })


async def admin_player_requests(request: web.Request) -> web.Response:
    await _discord_member(request)
    rows = _rows(
        """SELECT p.id,p.player_name,p.position,p.status,p.club_id,p.photo_url,
                  p.roblox_username,p.discord_id,p.created_at,
                  c.name AS club_name,
                  sa.username AS requester_username,sa.display_name AS requester_name
           FROM players p
           LEFT JOIN clubs c ON c.id=p.club_id AND c.guild_id=p.guild_id
           LEFT JOIN frs_site_accounts sa
             ON sa.id=-p.discord_id AND p.discord_id<0 AND sa.guild_id=p.guild_id
           WHERE p.guild_id=? AND p.status='pending'
           ORDER BY p.created_at ASC,p.id ASC LIMIT 100""",
        (_guild_id(),),
    )
    return web.json_response(rows)


async def admin_decide_player_request(request: web.Request) -> web.Response:
    user, _ = await _discord_member(request)
    _check_same_origin(request)
    try:
        player_id = int(request.match_info["player_id"])
        data = await request.json()
        decision = str(data.get("decision", "")).strip().casefold()
    except (ValueError, TypeError, KeyError, AttributeError):
        raise web.HTTPBadRequest(text="Jogador ou decisão inválidos.")
    if decision not in {"approved", "rejected"}:
        raise web.HTTPBadRequest(text="Escolha aprovar ou rejeitar.")
    guild_id = _guild_id()
    status = "active" if decision == "approved" else "rejected"
    with db.transaction() as conn:
        player = conn.execute(
            "SELECT id,player_name,status FROM players WHERE id=? AND guild_id=? AND status='pending'",
            (player_id, guild_id),
        ).fetchone()
        if not player:
            raise web.HTTPConflict(text="Esta solicitação já foi analisada ou não existe.")
        updated = conn.execute(
            "UPDATE players SET status=? WHERE id=? AND guild_id=? AND status='pending'",
            (status, player_id, guild_id),
        ).rowcount
        if updated != 1:
            raise web.HTTPConflict(text="A solicitação foi alterada por outra pessoa. Atualize a fila.")
        db.audit(
            conn, guild_id, int(user["id"]),
            f"web.player.request_{decision}", "player", player_id, player["player_name"],
        )
    return web.json_response({
        "id": player_id, "decision": decision, "status": status,
        "message": f"Jogador {player['player_name']} " + ("aprovado e publicado." if decision == "approved" else "rejeitado."),
    })


async def admin_players(request: web.Request) -> web.Response:
    await _discord_member(request)
    rows = _rows(
        """SELECT p.id,p.player_name,p.position,p.status,p.club_id,p.photo_url,
                  c.name AS club_name,c.short_name AS club_short_name
           FROM players p LEFT JOIN clubs c ON c.id=p.club_id
           WHERE p.guild_id=?
           ORDER BY CASE WHEN p.status='active' THEN 0 ELSE 1 END,
                    p.player_name COLLATE NOCASE LIMIT 500""",
        (_guild_id(),),
    )
    return web.json_response(rows)


def _iso_date(value: object, field: str) -> str:
    from datetime import date
    raw = str(value or "").strip()
    try:
        parsed = date.fromisoformat(raw)
    except ValueError:
        raise web.HTTPBadRequest(text=f"Informe uma data válida para {field} (AAAA-MM-DD).")
    return parsed.isoformat()


async def admin_transfers(request: web.Request) -> web.Response:
    await _discord_member(request)
    guild_id = _guild_id()
    rows = _rows(
        """SELECT t.id,t.player_id,p.player_name,t.from_club_id,t.to_club_id,
                  fc.name AS from_club_name,tc.name AS to_club_name,
                  t.kind,t.fee,t.status,t.created_at
           FROM transfers t JOIN players p ON p.id=t.player_id
           LEFT JOIN clubs fc ON fc.id=t.from_club_id
           LEFT JOIN clubs tc ON tc.id=t.to_club_id
           WHERE t.guild_id=? ORDER BY t.created_at DESC,t.id DESC LIMIT 150""",
        (guild_id,),
    )
    loans = _rows(
        """SELECT l.id,l.player_id,p.player_name,l.original_club_id,l.loan_club_id,
                  oc.name AS original_club_name,lc.name AS loan_club_name,
                  l.start_date,l.end_date,l.status,l.returned_at
           FROM player_loans l JOIN players p ON p.id=l.player_id
           JOIN clubs oc ON oc.id=l.original_club_id
           JOIN clubs lc ON lc.id=l.loan_club_id
           WHERE l.guild_id=? ORDER BY l.id DESC LIMIT 100""",
        (guild_id,),
    )
    contracts = _rows(
        """SELECT c.id,c.player_id,p.player_name,c.club_id,cl.name AS club_name,
                  c.start_date,c.end_date,c.monthly_salary,c.status
           FROM player_contracts c JOIN players p ON p.id=c.player_id
           JOIN clubs cl ON cl.id=c.club_id
           WHERE c.guild_id=? ORDER BY c.created_at DESC,c.id DESC LIMIT 100""",
        (guild_id,),
    )
    movements = _rows(
        """SELECT m.id,m.player_id,p.player_name,m.from_club_id,m.to_club_id,
                  fc.name AS from_club_name,tc.name AS to_club_name,
                  m.movement_type,m.fee,m.notes,m.created_at
           FROM player_movements m JOIN players p ON p.id=m.player_id
           LEFT JOIN clubs fc ON fc.id=m.from_club_id
           LEFT JOIN clubs tc ON tc.id=m.to_club_id
           WHERE m.guild_id=? ORDER BY m.created_at DESC,m.id DESC LIMIT 100""",
        (guild_id,),
    )
    return web.json_response({
        "transfers": rows, "loans": loans, "contracts": contracts, "movements": movements,
    })


async def _notify_player_movement(request: web.Request, player: dict,
                                  message: str) -> bool:
    bot = request.app.get("discord_bot")
    if bot is None or not player.get("discord_id") or int(player.get("discord_id") or 0) < 0:
        return False
    import discord
    guild = bot.get_guild(_guild_id())
    if guild is None:
        return False
    try:
        member = guild.get_member(int(player["discord_id"]))
        if member is None:
            member = await guild.fetch_member(int(player["discord_id"]))
        await member.send(message, allowed_mentions=discord.AllowedMentions.none())
        return True
    except (discord.Forbidden, discord.HTTPException, discord.NotFound):
        log.info("Não foi possível notificar o jogador %s sobre movimentação.", player["id"])
        return False


async def admin_create_transfer(request: web.Request) -> web.Response:
    user, _ = await _discord_member(request)
    _check_same_origin(request)
    try:
        data = await request.json()
        player_id = int(data.get("player_id"))
        kind = str(data.get("kind", "")).strip().casefold()
        raw_destination = data.get("to_club_id")
        to_club_id = None if raw_destination in (None, "") else int(raw_destination)
        fee = int(data.get("fee", 0))
        notes = " ".join(str(data.get("notes", "")).split())[:500]
    except (ValueError, TypeError, AttributeError):
        raise web.HTTPBadRequest(text="Dados da movimentação inválidos.")
    if kind not in {"permanent", "loan", "release"}:
        raise web.HTTPBadRequest(text="Tipo de movimentação inválido.")
    if fee < 0 or fee > 1_000_000_000:
        raise web.HTTPBadRequest(text="A taxa deve ser um valor entre 0 e 1.000.000.000.")
    start_date = end_date = None
    if kind == "loan":
        start_date = _iso_date(data.get("start_date"), "início do empréstimo")
        end_date = _iso_date(data.get("end_date"), "fim do empréstimo")
        if end_date < start_date:
            raise web.HTTPBadRequest(text="O fim do empréstimo não pode anteceder o início.")
    if kind in {"permanent", "loan"} and to_club_id is None:
        raise web.HTTPBadRequest(text="Selecione o clube de destino.")
    if kind == "release" and to_club_id is not None:
        raise web.HTTPBadRequest(text="A saída de um jogador não possui clube de destino.")
    guild_id = _guild_id()
    notification = None
    try:
        with db.transaction() as conn:
            player = conn.execute(
                """SELECT id,discord_id,player_name,club_id,status FROM players
                   WHERE id=? AND guild_id=?""", (player_id, guild_id)
            ).fetchone()
            if not player:
                raise web.HTTPNotFound(text="Jogador não encontrado.")
            player = dict(player)
            if player["status"] != "active":
                raise web.HTTPConflict(text="Só é possível movimentar jogadores com cadastro ativo.")
            from_club_id = player["club_id"]
            active_loan = conn.execute(
                "SELECT id FROM player_loans WHERE player_id=? AND status='active'",
                (player_id,),
            ).fetchone()
            if active_loan:
                raise web.HTTPConflict(text="Encerre o empréstimo ativo antes de registrar outra movimentação.")
            if to_club_id is not None:
                destination = conn.execute(
                    """SELECT id,name FROM clubs WHERE id=? AND guild_id=?
                       AND status='approved'""", (to_club_id, guild_id)
                ).fetchone()
                if not destination:
                    raise web.HTTPBadRequest(text="O clube de destino precisa estar aprovado na FRS.")
                if to_club_id == from_club_id:
                    raise web.HTTPBadRequest(text="O jogador já está vinculado a esse clube.")
            if kind == "loan":
                if from_club_id is None:
                    raise web.HTTPConflict(text="Jogador sem clube não pode ser emprestado.")
            if kind == "release" and from_club_id is None:
                raise web.HTTPConflict(text="Esse jogador já está sem clube.")
            cur = conn.execute(
                """INSERT INTO transfers
                   (guild_id,player_id,from_club_id,to_club_id,kind,fee,status)
                   VALUES(?,?,?,?,?,?,'completed')""",
                (guild_id, player_id, from_club_id, to_club_id, kind, fee),
            )
            transfer_id = int(cur.lastrowid)
            loan_id = None
            if kind == "loan":
                cur = conn.execute(
                    """INSERT INTO player_loans
                       (guild_id,transfer_id,player_id,original_club_id,loan_club_id,
                        start_date,end_date,status,created_by)
                       VALUES(?,?,?,?,?,?,?,'active',?)""",
                    (guild_id, transfer_id, player_id, from_club_id, to_club_id,
                     start_date, end_date, int(user["id"])),
                )
                loan_id = int(cur.lastrowid)
                movement_type = "loan"
            elif kind == "release":
                conn.execute(
                    """UPDATE player_contracts SET status='terminated',
                       updated_at=CURRENT_TIMESTAMP
                       WHERE guild_id=? AND player_id=? AND status='active'""",
                    (guild_id, player_id),
                )
                movement_type = "release"
            else:
                conn.execute(
                    """UPDATE player_contracts SET status='transferred',
                       updated_at=CURRENT_TIMESTAMP
                       WHERE guild_id=? AND player_id=? AND status='active'""",
                    (guild_id, player_id),
                )
                movement_type = "transfer"
            conn.execute(
                "UPDATE players SET club_id=? WHERE id=? AND guild_id=?",
                (to_club_id, player_id, guild_id),
            )
            conn.execute(
                """INSERT INTO player_movements
                   (guild_id,player_id,from_club_id,to_club_id,movement_type,
                    transfer_id,loan_id,fee,actor_id,notes)
                   VALUES(?,?,?,?,?,?,?,?,?,?)""",
                (guild_id, player_id, from_club_id, to_club_id, movement_type,
                 transfer_id, loan_id, fee, int(user["id"]), notes),
            )
            db.audit(conn, guild_id, int(user["id"]), f"web.player.{movement_type}",
                     "transfer", transfer_id,
                     f"player={player_id};from={from_club_id};to={to_club_id};fee={fee};notes={notes}")
            if kind == "loan":
                message = (
                    f"Comunicado oficial da FRS: você foi emprestado para {destination['name']} "
                    f"de {start_date} até {end_date}."
                )
            elif kind == "release":
                message = "Comunicado oficial da FRS: sua saída do clube foi registrada. Você está sem clube."
            else:
                message = (
                    f"Comunicado oficial da FRS: sua transferência foi registrada para "
                    f"{destination['name']}. Taxa registrada: {fee}."
                )
    except web.HTTPException:
        raise
    except Exception:
        log.exception("Falha ao registrar movimentação de jogador no Tactical Center")
        raise web.HTTPInternalServerError(text="Não foi possível registrar a movimentação.")
    notification = await _notify_player_movement(request, player, message)
    return web.json_response({
        "id": transfer_id, "loan_id": loan_id, "notification_sent": notification,
        "message": "Movimentação registrada.",
    }, status=201)


async def admin_return_loan(request: web.Request) -> web.Response:
    user, _ = await _discord_member(request)
    _check_same_origin(request)
    try:
        loan_id = int(request.match_info["loan_id"])
    except ValueError:
        raise web.HTTPBadRequest(text="Empréstimo inválido.")
    guild_id = _guild_id()
    try:
        with db.transaction() as conn:
            loan = conn.execute(
                """SELECT l.*,p.discord_id,p.player_name,p.club_id
                   FROM player_loans l JOIN players p ON p.id=l.player_id
                   WHERE l.id=? AND l.guild_id=? AND l.status='active'""",
                (loan_id, guild_id),
            ).fetchone()
            if not loan:
                raise web.HTTPConflict(text="Empréstimo não encontrado ou já encerrado.")
            loan = dict(loan)
            if loan["club_id"] != loan["loan_club_id"]:
                raise web.HTTPConflict(text="O vínculo atual do jogador mudou. Revise a movimentação manualmente.")
            conn.execute(
                """UPDATE player_loans SET status='returned',returned_at=CURRENT_TIMESTAMP
                   WHERE id=? AND guild_id=? AND status='active'""",
                (loan_id, guild_id),
            )
            conn.execute(
                "UPDATE players SET club_id=? WHERE id=? AND guild_id=?",
                (loan["original_club_id"], loan["player_id"], guild_id),
            )
            conn.execute(
                """INSERT INTO player_movements
                   (guild_id,player_id,from_club_id,to_club_id,movement_type,
                    transfer_id,loan_id,fee,actor_id,notes)
                   VALUES(?,?,?,?,?,?,?,?,?,?)""",
                (guild_id, loan["player_id"], loan["loan_club_id"],
                 loan["original_club_id"], "loan_return", loan["transfer_id"],
                 loan_id, 0, int(user["id"]), "Retorno de empréstimo registrado pela Diretoria."),
            )
            db.audit(conn, guild_id, int(user["id"]), "web.player.loan_returned",
                     "player_loan", loan_id, f"player={loan['player_id']}")
            player = {"id": loan["player_id"], "discord_id": loan["discord_id"]}
            original = conn.execute(
                "SELECT name FROM clubs WHERE id=? AND guild_id=?",
                (loan["original_club_id"], guild_id),
            ).fetchone()
            club_name = original["name"] if original else "clube de origem"
    except web.HTTPException:
        raise
    notification = await _notify_player_movement(
        request, player, f"Comunicado oficial da FRS: seu empréstimo terminou e você retornou para {club_name}."
    )
    return web.json_response({"id": loan_id, "notification_sent": notification,
                              "message": "Retorno registrado."})


async def admin_create_contract(request: web.Request) -> web.Response:
    user, _ = await _discord_member(request)
    _check_same_origin(request)
    try:
        data = await request.json()
        player_id = int(data.get("player_id"))
        club_id = int(data.get("club_id"))
        start_date = _iso_date(data.get("start_date"), "início do contrato")
        end_date = _iso_date(data.get("end_date"), "fim do contrato")
        salary = int(data.get("monthly_salary", 0))
    except (ValueError, TypeError, AttributeError):
        raise web.HTTPBadRequest(text="Dados do contrato inválidos.")
    if end_date < start_date or salary < 0 or salary > 1_000_000_000:
        raise web.HTTPBadRequest(text="Confira as datas e o valor mensal do contrato.")
    guild_id = _guild_id()
    with db.transaction() as conn:
        player = conn.execute(
            "SELECT id,club_id FROM players WHERE id=? AND guild_id=?",
            (player_id, guild_id),
        ).fetchone()
        club = conn.execute(
            "SELECT id FROM clubs WHERE id=? AND guild_id=? AND status='approved'",
            (club_id, guild_id),
        ).fetchone()
        if not player or not club:
            raise web.HTTPBadRequest(text="Jogador ou clube inválido.")
        if player["club_id"] != club_id:
            raise web.HTTPConflict(text="O jogador precisa estar vinculado ao clube selecionado antes do contrato.")
        active = conn.execute(
            "SELECT id FROM player_contracts WHERE player_id=? AND status='active'",
            (player_id,),
        ).fetchone()
        if active:
            raise web.HTTPConflict(text="Esse jogador já possui um contrato ativo.")
        cur = conn.execute(
            """INSERT INTO player_contracts
               (guild_id,player_id,club_id,start_date,end_date,monthly_salary,status,created_by)
               VALUES(?,?,?,?,?,?,'active',?)""",
            (guild_id, player_id, club_id, start_date, end_date, salary, int(user["id"])),
        )
        contract_id = int(cur.lastrowid)
        db.audit(conn, guild_id, int(user["id"]), "web.player.contract_created",
                 "player_contract", contract_id,
                 f"player={player_id};club={club_id};start={start_date};end={end_date};salary={salary}")
    return web.json_response({"id": contract_id, "message": "Contrato registrado."}, status=201)


async def admin_end_contract(request: web.Request) -> web.Response:
    user, _ = await _discord_member(request)
    _check_same_origin(request)
    try:
        contract_id = int(request.match_info["contract_id"])
    except ValueError:
        raise web.HTTPBadRequest(text="Contrato inválido.")
    guild_id = _guild_id()
    with db.transaction() as conn:
        row = conn.execute(
            "SELECT id,player_id FROM player_contracts WHERE id=? AND guild_id=? AND status='active'",
            (contract_id, guild_id),
        ).fetchone()
        if not row:
            raise web.HTTPConflict(text="Contrato não encontrado ou já encerrado.")
        conn.execute(
            "UPDATE player_contracts SET status='terminated',updated_at=CURRENT_TIMESTAMP WHERE id=?",
            (contract_id,),
        )
        db.audit(conn, guild_id, int(user["id"]), "web.player.contract_ended",
                 "player_contract", contract_id, f"player={row['player_id']}")
    return web.json_response({"id": contract_id, "message": "Contrato encerrado."})


async def admin_update_player(request: web.Request) -> web.Response:
    user, _ = await _discord_member(request)
    _check_same_origin(request)
    try:
        player_id = int(request.match_info["player_id"])
        data = await request.json()
        position = " ".join(str(data.get("position", "")).split())
        status = str(data.get("status", "active")).strip().casefold()
        photo_url = str(data.get("photo_url", "")).strip()
        raw_club_id = data.get("club_id")
        club_id = None if raw_club_id in (None, "") else int(raw_club_id)
    except (ValueError, TypeError, KeyError, AttributeError):
        raise web.HTTPBadRequest(text="Dados do jogador inválidos.")
    if not 2 <= len(position) <= 40:
        raise web.HTTPBadRequest(text="A posição deve ter entre 2 e 40 caracteres.")
    if len(photo_url) > 500 or (photo_url and not photo_url.startswith("https://")):
        raise web.HTTPBadRequest(text="A foto do jogador deve usar um endereço HTTPS válido (até 500 caracteres).")
    if status not in {"pending", "active", "inactive", "rejected"}:
        raise web.HTTPBadRequest(text="Situação inválida.")
    guild_id = _guild_id()
    with db.transaction() as conn:
        player = conn.execute(
            "SELECT id,club_id,player_name,photo_url FROM players WHERE id=? AND guild_id=?",
            (player_id, guild_id),
        ).fetchone()
        if not player:
            raise web.HTTPNotFound(text="Jogador não encontrado.")
        if club_id is not None:
            club = conn.execute(
                "SELECT id FROM clubs WHERE id=? AND guild_id=? AND status='approved'",
                (club_id, guild_id),
            ).fetchone()
            if not club:
                raise web.HTTPBadRequest(text="Selecione um clube aprovado da FRS.")
        previous_club_id = player["club_id"]
        conn.execute(
            "UPDATE players SET club_id=?,position=?,status=?,photo_url=? WHERE id=? AND guild_id=?",
            (club_id, position, status, photo_url, player_id, guild_id),
        )
        if previous_club_id != club_id:
            conn.execute(
                """INSERT INTO player_movements
                   (guild_id,player_id,from_club_id,to_club_id,movement_type,
                    actor_id,notes)
                   VALUES(?,?,?,?,?,?,?)""",
                (guild_id, player_id, previous_club_id, club_id, "web_assignment",
                 int(user["id"]), "Vínculo atualizado pelo FRS Tactical Center."),
            )
        db.audit(conn, guild_id, int(user["id"]), "web.player.updated",
                 "player", player_id,
                 f"club={club_id};position={position};status={status}")
    return web.json_response({"id": player_id, "message": "Cadastro do jogador atualizado."})


_PLAYER_CAREER_DELETE_TABLES = (
    ("player_match_stats", "Estatísticas de partidas"),
    ("player_movements", "Movimentações"),
    ("player_loans", "Empréstimos"),
    ("transfers", "Transferências"),
    ("player_contracts", "Contratos"),
    ("player_cards", "Player Cards"),
    ("player_trophies", "Troféus"),
    ("awards", "Premiações individuais"),
    ("hall_of_fame", "Registros no Hall da Fama"),
    ("disciplinary_cases", "Registros disciplinares"),
)


async def admin_player_delete_preview(request: web.Request) -> web.Response:
    await _discord_member(request)
    try:
        player_id = int(request.match_info["player_id"])
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="FRS ID inválido.")
    guild_id = _guild_id()
    with db.connect() as conn:
        player = conn.execute(
            "SELECT id,player_name,position,status,club_id FROM players WHERE id=? AND guild_id=?",
            (player_id, guild_id),
        ).fetchone()
        if not player:
            raise web.HTTPNotFound(text="Esta carreira não existe mais na Federação.")
        counts = {}
        for table, label in _PLAYER_CAREER_DELETE_TABLES:
            count = conn.execute(
                f'SELECT COUNT(*) FROM "{table}" WHERE guild_id=? AND player_id=?',
                (guild_id, player_id),
            ).fetchone()[0]
            counts[label] = int(count or 0)
    return web.json_response({
        "id": player_id,
        "player_name": player["player_name"],
        "position": player["position"],
        "status": player["status"],
        "club_id": player["club_id"],
        "confirmation": f"FRS-{player_id:06d}",
        "counts": counts,
        "total_records": sum(counts.values()),
        "message": "Prévia pronta. Confirme digitando somente o FRS ID exibido.",
    }, headers={"Cache-Control": "no-store"})


async def admin_delete_player(request: web.Request) -> web.Response:
    """Permanently remove a player's career after an exact FRS ID confirmation."""
    user, _ = await _discord_member(request)
    _check_same_origin(request)
    try:
        player_id = int(request.match_info["player_id"])
        data = await request.json()
        if not isinstance(data, dict):
            raise ValueError
        confirmation = str(data.get("confirmation", "")).strip().upper()
    except (ValueError, TypeError, AttributeError):
        raise web.HTTPBadRequest(text="Confirmação inválida. Digite o FRS ID indicado na prévia.")

    expected = f"FRS-{player_id:06d}"
    if not secrets.compare_digest(confirmation, expected):
        raise web.HTTPBadRequest(
            text=f"FRS ID diferente. Digite somente {expected}, exatamente como aparece na prévia."
        )

    guild_id = _guild_id()
    try:
        with db.transaction() as conn:
            player = conn.execute(
                "SELECT id,player_name FROM players WHERE id=? AND guild_id=?",
                (player_id, guild_id),
            ).fetchone()
            if not player:
                raise web.HTTPNotFound(text="Esta carreira já foi excluída ou não pertence a esta Federação.")

            removed = {}
            for table, label in _PLAYER_CAREER_DELETE_TABLES:
                cur = conn.execute(
                    f'DELETE FROM "{table}" WHERE guild_id=? AND player_id=?',
                    (guild_id, player_id),
                )
                removed[label] = max(0, int(cur.rowcount))

            deleted = conn.execute(
                "DELETE FROM players WHERE id=? AND guild_id=?",
                (player_id, guild_id),
            )
            if deleted.rowcount != 1:
                raise web.HTTPConflict(text="A carreira mudou durante a operação. Atualize a lista e tente novamente.")

            # Audit is deliberately retained after the player's own career rows are removed.
            db.audit(
                conn, guild_id, int(user["id"]), "web.player.career_deleted",
                "player", player_id,
                f"name={player['player_name']};removed={removed}",
            )
            still_exists = conn.execute(
                "SELECT 1 FROM players WHERE id=? AND guild_id=? LIMIT 1",
                (player_id, guild_id),
            ).fetchone()
            if still_exists:
                raise web.HTTPConflict(text="A carreira ainda consta no cadastro. Nenhuma confirmação de exclusão foi emitida.")
    except web.HTTPException:
        raise
    except Exception as exc:
        import sqlite3
        if isinstance(exc, sqlite3.IntegrityError):
            log.exception("Exclusão da carreira FRS bloqueada por vínculo histórico inesperado.")
            raise web.HTTPConflict(
                text="Há um vínculo histórico adicional que impede a exclusão. "
                     "Nada foi apagado; a Diretoria precisa revisar esse vínculo."
            )
        raise

    return web.json_response({
        "id": player_id,
        "deleted": True,
        "message": f"Carreira de {player['player_name']} (FRS-{player_id:06d}) excluída permanentemente.",
        "removed": removed,
        "public_profile": "removed",
        "preserved": ["partidas", "placares oficiais", "clubes", "competições", "auditoria da Federação"],
    }, headers={"Cache-Control": "no-store"})


async def admin_create_competition(request: web.Request) -> web.Response:
    user, _ = await _discord_member(request)
    _check_same_origin(request)
    try:
        data = await request.json()
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Envie os dados da competição em JSON.")
    name = " ".join(str(data.get("name", "")).split())
    season = " ".join(str(data.get("season", "")).split())
    division = " ".join(str(data.get("division", "")).split())
    category = str(data.get("category", "league")).strip().casefold()
    if not 3 <= len(name) <= 60 or not 1 <= len(season) <= 30:
        raise web.HTTPBadRequest(text="Nome deve ter 3–60 caracteres e temporada 1–30.")
    if division not in {"Primeira Divisão", "Segunda Divisão"}:
        raise web.HTTPBadRequest(text="Selecione uma divisão válida.")
    if category not in {"league", "cup", "friendly", "other"}:
        raise web.HTTPBadRequest(text="Selecione um tipo de competição válido.")
    guild_id = _guild_id()
    try:
        with db.transaction() as conn:
            order = conn.execute(
                "SELECT COALESCE(MAX(sort_order),-1)+1 FROM competitions WHERE guild_id=? AND season=?",
                (guild_id, season),
            ).fetchone()[0]
            cur = conn.execute(
                """INSERT INTO competitions(guild_id,name,season,division,category,sort_order)
                   VALUES(?,?,?,?,?,?)""",
                (guild_id, name, season, division, category, order),
            )
            competition_id = cur.lastrowid
            db.audit(conn, guild_id, int(user["id"]), "web.competition.created",
                     "competition", competition_id, f"{name} · {season} · {division}")
    except Exception as exc:
        if "UNIQUE constraint failed" in str(exc):
            raise web.HTTPConflict(text="Essa competição já existe nessa temporada.")
        log.exception("Falha ao criar competição pelo Tactical Center")
        raise web.HTTPInternalServerError(text="Não foi possível criar a competição.")
    return web.json_response({"id": competition_id, "message": "Competição criada."}, status=201)


async def admin_create_match(request: web.Request) -> web.Response:
    user, _ = await _discord_member(request)
    _check_same_origin(request)
    try:
        data = await request.json()
        competition_id = int(data.get("competition_id"))
        home_id = int(data.get("home_club_id"))
        away_id = int(data.get("away_club_id"))
    except (ValueError, TypeError, AttributeError):
        raise web.HTTPBadRequest(text="Informe competição e os dois clubes.")
    scheduled_at = " ".join(str(data.get("scheduled_at", "")).split())
    stage = str(data.get("stage", "grupos")).strip().casefold()
    group_code = str(data.get("group_code", "")).strip().upper()
    round_raw = data.get("round_no", 1)
    try:
        round_no = int(round_raw)
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Rodada inválida.")
    if home_id == away_id:
        raise web.HTTPBadRequest(text="Os clubes mandante e visitante precisam ser diferentes.")
    if not 1 <= round_no <= 100:
        raise web.HTTPBadRequest(text="Rodada deve estar entre 1 e 100.")
    if stage not in {"grupos", "quartas", "semifinal", "final"}:
        raise web.HTTPBadRequest(text="Fase inválida.")
    if len(scheduled_at) > 80:
        raise web.HTTPBadRequest(text="Data/horário deve ter até 80 caracteres.")
    if stage == "grupos" and group_code not in {"A", "B", "C"}:
        raise web.HTTPBadRequest(text="Selecione o grupo A, B ou C.")
    guild_id = _guild_id()
    with db.transaction() as conn:
        competition = conn.execute(
            "SELECT id FROM competitions WHERE id=? AND guild_id=?",
            (competition_id, guild_id),
        ).fetchone()
        clubs = conn.execute(
            """SELECT id FROM clubs WHERE guild_id=? AND status='approved'
               AND id IN (?,?)""",
            (guild_id, home_id, away_id),
        ).fetchall()
        if not competition:
            raise web.HTTPBadRequest(text="Competição não encontrada.")
        if len(clubs) != 2:
            raise web.HTTPBadRequest(text="Selecione dois clubes aprovados da FRS.")
        enrolled = conn.execute(
            """SELECT COUNT(DISTINCT club_id) FROM competition_entries
               WHERE guild_id=? AND competition_id=? AND club_id IN (?,?)""",
            (guild_id, competition_id, home_id, away_id),
        ).fetchone()[0]
        if enrolled != 2:
            raise web.HTTPConflict(text="Inscreva os dois clubes no campeonato antes de cadastrar a partida.")
        cur = conn.execute(
            """INSERT INTO matches
               (guild_id,competition_id,home_club_id,away_club_id,
                home_score,away_score,matchday,status,notes,stage,group_code,round_no,scheduled_at)
               VALUES(?,?,?,?,0,0,?,'scheduled','',?,?,?,?)""",
            (guild_id, competition_id, home_id, away_id, round_no,
             stage, group_code if stage == "grupos" else None, round_no,
             scheduled_at or None),
        )
        match_id = cur.lastrowid
        db.audit(conn, guild_id, int(user["id"]), "web.match.created",
                 "match", match_id, f"Competição {competition_id}; clubes {home_id} x {away_id}")
    return web.json_response({"id": match_id, "message": "Partida cadastrada."}, status=201)



async def admin_update_result(request: web.Request) -> web.Response:
    user, _ = await _discord_member(request)
    _check_same_origin(request)
    try:
        match_id = int(request.match_info["match_id"])
        data = await request.json()
        home_score = int(data.get("home_score"))
        away_score = int(data.get("away_score"))
    except (ValueError, TypeError, KeyError, AttributeError):
        raise web.HTTPBadRequest(text="Informe uma partida e dois placares válidos.")
    if not (0 <= home_score <= 99 and 0 <= away_score <= 99):
        raise web.HTTPBadRequest(text="Cada placar deve ficar entre 0 e 99.")
    guild_id = _guild_id()
    with db.transaction() as conn:
        match = conn.execute(
            """SELECT id,home_club_id,away_club_id FROM matches
               WHERE id=? AND guild_id=?""",
            (match_id, guild_id),
        ).fetchone()
        if not match:
            raise web.HTTPNotFound(text="Partida não encontrada.")
        conn.execute(
            """UPDATE matches SET home_score=?,away_score=?,status='official',
               played_at=CURRENT_TIMESTAMP WHERE id=? AND guild_id=?""",
            (home_score, away_score, match_id, guild_id),
        )
        db.audit(conn, guild_id, int(user["id"]), "web.match.result_updated",
                 "match", match_id, f"Placar oficial: {home_score} x {away_score}")
    return web.json_response({"id": match_id, "message": "Resultado oficial atualizado."})


def create_app(discord_bot=None) -> web.Application:
    app = web.Application(client_max_size=14 * 1024 * 1024,
                          middlewares=[_session_cookie_middleware])
    app["discord_bot"] = discord_bot
    import myx_control_plane
    myx_control_plane.ensure_schema()
    import myx_agents
    myx_agents.ensure_schema()
    import myx_integrations
    myx_integrations.ensure_schema()
    import myx_observability
    myx_observability.ensure_schema()
    import myx_workspace
    myx_workspace.ensure_schema()
    import myx_memory
    myx_memory.ensure_schema()
    app["frs_started_at"] = time.time()
    reports_module = __import__("frs_reports")
    reports_module.ensure_schema()
    app.router.add_get("/denunciar", reports_module.report_page)
    app.router.add_get("/comunidade", community.community_page)
    app.router.add_get("/api/community/messages", community.community_messages)
    app.router.add_post("/api/community/messages", community.community_send_message)
    app.router.add_get("/api/community/push/public-key", community.community_push_public_key)
    app.router.add_post("/api/community/push/subscribe", community.community_push_subscribe)
    app.router.add_delete("/api/community/push/subscribe", community.community_push_unsubscribe)
    app.router.add_post("/api/ragdoll-reports", reports_module.submit_report)
    app.router.add_get("/api/ragdoll-reports/mine", reports_module.my_reports)
    app.router.add_get("/api/admin/ragdoll-reports", reports_module.admin_reports)
    app.router.add_get("/api/admin/ragdoll-reports/{report_id}/evidence/{evidence_id}", reports_module.evidence_file)
    app.router.add_patch("/api/admin/ragdoll-reports/{report_id}", reports_module.update_report)
    app.router.add_get("/frs-ui.css", lambda request: web.FileResponse(ROOT / "frs-ui.css"))
    app.router.add_get("/frs-ui.js", lambda request: web.FileResponse(ROOT / "frs-ui.js"))
    app.router.add_get("/sw.js", lambda request: web.FileResponse(
        ROOT / "sw.js",
        headers={"Service-Worker-Allowed": "/", "Cache-Control": "no-cache"},
    ))
    app.router.add_get("/healthz", healthz)
    app.router.add_get("/", index)
    app.router.add_get("/auth/discord", login)
    app.router.add_get("/auth/callback", oauth_callback)
    app.router.add_get("/entrar", lambda request: web.FileResponse(ROOT / "auth.html"))
    app.router.add_get("/conta", lambda request: web.FileResponse(ROOT / "account.html"))
    app.router.add_post("/auth/logout", logout)
    app.router.add_post("/api/auth/register", __import__("frs_site_auth").register)
    app.router.add_post("/api/auth/login", __import__("frs_site_auth").login)
    app.router.add_get("/api/auth/me", __import__("frs_site_auth").me)
    app.router.add_post("/api/auth/password", __import__("frs_site_auth").change_password)
    app.router.add_post("/api/auth/director-account", __import__("frs_site_auth").create_director_account)
    app.router.add_get("/api/admin/site-accounts", __import__("frs_site_auth").admin_accounts)
    app.router.add_get("/api/admin/security/overview", __import__("frs_site_auth").admin_security_overview)
    app.router.add_post("/api/admin/security/sessions/{session_key}/revoke", __import__("frs_site_auth").admin_revoke_session)
    app.router.add_post("/api/admin/security/accounts/{account_id}/revoke-sessions", __import__("frs_site_auth").admin_revoke_account_sessions)
    app.router.add_patch("/api/admin/site-accounts/{account_id}", __import__("frs_site_auth").admin_update_account)
    app.router.add_post("/api/admin/site-accounts/{account_id}/password", __import__("frs_site_auth").admin_reset_password)
    app.router.add_get("/admin", admin_page)
    app.router.add_get("/myx", myx_command_center_page)
    app.router.add_get("/api/myx/dashboard", myx_dashboard)
    app.router.add_post("/api/myx/analyze", myx_analyze_code)
    app.router.add_get("/api/myx/tasks", myx_list_tasks)
    app.router.add_post("/api/myx/tasks", myx_create_task)
    app.router.add_post("/api/myx/tasks/{task_id}/submit", myx_submit_task)
    app.router.add_post("/api/myx/tasks/{task_id}/decision", myx_decide_task)
    app.router.add_post("/api/myx/tasks/{task_id}/cancel", myx_cancel_task)
    app.router.add_get("/api/myx/agents", myx_list_agents)
    app.router.add_get("/api/myx/agents/runs", myx_agent_history)
    app.router.add_post("/api/myx/agents/run", myx_run_agent)
    app.router.add_delete("/api/myx/agents/runs/{run_id}", myx_delete_agent_run)
    app.router.add_get("/api/myx/integrations", myx_integrations_status)
    app.router.add_post("/api/myx/integrations/check", myx_check_integration)
    app.router.add_get("/api/myx/observability", myx_observability_overview)
    app.router.add_get("/api/myx/workspace/preferences", myx_workspace_preferences)
    app.router.add_put("/api/myx/workspace/preferences", myx_save_workspace_preferences)
    app.router.add_get("/api/myx/workspace/memory", myx_workspace_memory)
    app.router.add_put("/api/myx/workspace/memory", myx_workspace_memory_update)
    app.router.add_delete("/api/myx/workspace/memory", myx_workspace_memory_delete)
    app.router.add_post("/api/myx/workspace/chat", myx_workspace_chat)
    app.router.add_get("/jogador/{player_id}", player_page)
    app.router.add_get("/time/{club_id}", public_club_page)
    app.router.add_get("/api/clubs/{club_id}/profile", public_club_profile)
    app.router.add_get("/api/players/{player_id}", public_player_profile)
    app.router.add_get("/minha-carta", lambda request: web.FileResponse(ROOT / "card.html"))
    app.router.add_get("/filiacao", lambda request: web.FileResponse(ROOT / "filiacao.html"))
    app.router.add_get("/clube", community.club_page)
    app.router.add_get("/seu-clube", community.club_workspace_page)
    app.router.add_post("/api/club-requests", community.club_request_submit)
    app.router.add_get("/api/club-requests/mine", community.my_club_requests)
    app.router.add_get("/api/admin/club-requests/{request_id}/image", community.admin_club_request_image)
    app.router.add_get("/api/clubs/{club_id}/image", community.club_image)
    app.router.add_get("/api/club/workspace", community.club_workspace)
    app.router.add_get("/api/club/{club_id}/media", community.club_media_list)
    app.router.add_post("/api/club/{club_id}/media", community.club_media_upload)
    app.router.add_get("/api/club/{club_id}/media/{media_id}/file", community.club_media_file)
    app.router.add_delete("/api/club/{club_id}/media/{media_id}", community.club_media_delete)
    app.router.add_get("/api/club/{club_id}", community.club_detail)
    app.router.add_post("/api/club/{club_id}/messages", community.club_message)
    app.router.add_post("/api/club/{club_id}/announcements", community.club_announcement)
    app.router.add_post("/api/club/{club_id}/members", community.club_add_member)
    app.router.add_delete("/api/club/{club_id}/members/{discord_id}", community.club_remove_member)
    app.router.add_post("/api/admin/clubs/{club_id}/manager", community.admin_set_club_manager)
    app.router.add_post("/api/admin/roblox-links/release", community.admin_roblox_link_release)
    app.router.add_post("/api/roblox/link", community.roblox_start)
    app.router.add_post("/api/roblox/verify", community.roblox_verify)
    app.router.add_get("/api/roblox/status", community.roblox_status)
    app.router.add_get("/api/player/profile", community.player_profile_get)
    app.router.add_post("/api/player/profile", community.player_profile_save)
    app.router.add_get("/api/players/{player_id}/photo", community.player_photo)
    app.router.add_post("/api/player/claim", community.player_claim)
    app.router.add_post("/api/player/card", community.card_submit)
    app.router.add_get("/api/players/{player_id}/card", community.card_public)
    app.router.add_get("/api/players/{player_id}/card/image", community.card_image)
    app.router.add_get("/api/admin/player-cards", community.admin_card_queue)
    app.router.add_get("/api/admin/player-cards/{card_id}/image", community.admin_card_image)
    app.router.add_post("/api/admin/player-cards/{card_id}/decision", community.admin_card_decision)
    app.router.add_get("/api/admin/player-trophies", admin_player_trophies)
    app.router.add_post("/api/admin/player-trophies", admin_save_player_trophy)
    app.router.add_delete("/api/admin/player-trophies/{trophy_id}", admin_delete_player_trophy)
    app.router.add_get("/api/admin/matches/{match_id}/players", admin_match_players)
    app.router.add_post("/api/admin/matches/{match_id}/player-stats", admin_save_player_stats)
    app.router.add_get("/api/admin/me", admin_me)
    app.router.add_get("/api/admin/overview", admin_overview)
    app.router.add_get("/api/admin/competitions", admin_competitions)
    app.router.add_patch("/api/admin/competitions/{competition_id}", admin_update_competition)
    app.router.add_get("/api/admin/competitions/{competition_id}/entries", admin_competition_entries)
    app.router.add_post("/api/admin/competitions/{competition_id}/entries", admin_save_competition_entries)
    app.router.add_delete("/api/admin/competitions/{competition_id}/entries/{club_id}", admin_remove_competition_entry)
    app.router.add_get("/api/admin/clubs", admin_clubs)
    app.router.add_get("/api/admin/pending-clubs", admin_pending_clubs)
    app.router.add_post("/api/admin/pending-clubs/{club_id}/decision", admin_decide_pending_club)
    app.router.add_patch("/api/admin/clubs/{club_id}", admin_update_club)
    app.router.add_delete("/api/admin/clubs/{club_id}", admin_delete_club)
    app.router.add_get("/api/admin/club-requests", admin_club_requests)
    app.router.add_post("/api/admin/club-requests/{request_id}/decision", admin_decide_club_request)
    app.router.add_get("/api/admin/players", admin_players)
    app.router.add_get("/api/admin/player-requests", admin_player_requests)
    app.router.add_post("/api/admin/player-requests/{player_id}/decision", admin_decide_player_request)
    app.router.add_patch("/api/admin/players/{player_id}", admin_update_player)
    app.router.add_get("/api/admin/players/{player_id}/delete-preview", admin_player_delete_preview)
    app.router.add_post("/api/admin/players/{player_id}/delete", admin_delete_player)
    app.router.add_delete("/api/admin/players/{player_id}", admin_delete_player)
    app.router.add_get("/api/admin/transfers", admin_transfers)
    app.router.add_post("/api/admin/transfers", admin_create_transfer)
    app.router.add_post("/api/admin/loans/{loan_id}/return", admin_return_loan)
    app.router.add_post("/api/admin/contracts", admin_create_contract)
    app.router.add_post("/api/admin/contracts/{contract_id}/end", admin_end_contract)
    app.router.add_post("/api/admin/competitions", admin_create_competition)
    app.router.add_post("/api/admin/matches", admin_create_match)
    app.router.add_patch("/api/admin/matches/{match_id}/result", admin_update_result)
    app.router.add_get("/api/overview", overview)
    app.router.add_get("/api/matches", matches)
    app.router.add_get("/api/clubs", clubs)
    app.router.add_get("/api/players", players)
    app.router.add_get("/api/competitions", competitions)
    app.router.add_get("/api/competitions/{competition_id}/standings", public_competition_standings)
    app.router.add_get("/api/leaderboards", public_leaderboards)
    app.router.add_get("/api/admin/operations", admin_operations)
    app.router.add_get("/api/admin/system-health", admin_system_health)
    institution_module = __import__("frs_institution")
    institution_module.ensure_schema()
    app.router.add_get("/institucional", institution_module.institution_page)
    app.router.add_get("/admin/institucional", institution_module.admin_institution_page)
    app.router.add_get("/api/institution/notices", institution_module.public_notices)
    app.router.add_get("/api/institution/regulations", institution_module.public_regulations)
    app.router.add_get("/api/institution/clubs", institution_module.public_club_department)
    app.router.add_get("/api/institution/press", institution_module.public_press)
    app.router.add_get("/api/institution/awards", institution_module.public_awards)
    app.router.add_get("/api/institution/integrity", institution_module.public_integrity_summary)
    app.router.add_get("/api/institution/votes/current", institution_module.public_current_vote)
    app.router.add_post("/api/institution/votes/{vote_id}/ballot", institution_module.cast_vote)
    app.router.add_get("/api/admin/institution", institution_module.admin_institution_summary)
    app.router.add_post("/api/admin/institution/notices", institution_module.admin_create_notice)
    app.router.add_post("/api/admin/institution/regulations", institution_module.admin_create_regulation)
    app.router.add_post("/api/admin/institution/votes", institution_module.admin_create_vote)
    app.router.add_patch("/api/admin/institution/votes/{vote_id}", institution_module.admin_close_vote)
    app.router.add_post("/api/admin/institution/awards", institution_module.admin_create_award)
    partners_module = __import__("frs_partners")
    app.router.add_get("/parcerias", partners_module.partners_page)
    app.router.add_get("/parcerias/painel", partners_module.partner_portal_page)
    app.router.add_get("/api/partners", partners_module.public_partners)
    app.router.add_get("/api/partner/workspace", partners_module.partner_workspace)
    app.router.add_get("/api/partner/tournaments", partners_module.partner_tournaments_mine)
    app.router.add_post("/api/partner/tournaments", partners_module.submit_partner_tournament)
    app.router.add_put("/api/partner/tournaments/{tournament_id}", partners_module.update_partner_tournament)
    app.router.add_get("/api/partner/tournaments/{tournament_id}/image", partners_module.partner_tournament_image)
    app.router.add_get("/api/partner-tournaments", partners_module.public_partner_tournaments)
    app.router.add_get("/api/partner-tournaments/{tournament_id}/image", partners_module.public_partner_tournament_image)
    app.router.add_get("/api/admin/partner-tournaments", partners_module.admin_partner_tournaments)
    app.router.add_get("/api/admin/partner-tournaments/{tournament_id}/image", partners_module.admin_partner_tournament_image)
    app.router.add_patch("/api/admin/partner-tournaments/{tournament_id}", partners_module.admin_update_partner_tournament)
    app.router.add_post("/api/partner-applications", partners_module.submit_application)
    app.router.add_get("/api/admin/partners", partners_module.admin_partners)
    app.router.add_patch("/api/admin/partners/{partner_id}", partners_module.admin_update_partner)
    app.router.add_get("/api/admin/partners/{partner_id}/agreement", partners_module.admin_partner_agreement)
    app.router.add_put("/api/admin/partners/{partner_id}/agreement", partners_module.admin_save_partner_agreement)
    app.router.add_post("/api/admin/partners/{partner_id}/deliverables", partners_module.admin_add_partner_deliverable)
    app.router.add_patch("/api/admin/partner-deliverables/{deliverable_id}", partners_module.admin_update_partner_deliverable)
    app.router.add_get("/api/news", news)
    return app


async def start_web_server(discord_bot=None) -> web.AppRunner | None:
    if os.getenv("FRS_WEB_ENABLED", "true").strip().casefold() in {"0", "false", "no", "off"}:
        log.info("Servidor web FRS desativado por FRS_WEB_ENABLED.")
        return None
    host = os.getenv("FRS_WEB_HOST", "0.0.0.0")
    port = int(os.getenv("PORT", os.getenv("FRS_WEB_PORT", "8080")))
    runner = web.AppRunner(create_app(discord_bot), access_log=log)
    await runner.setup()
    site = web.TCPSite(runner, host, port)
    try:
        await site.start()
    except Exception:
        await runner.cleanup()
        raise
    log.info("FRS Web disponível na porta %s.", port)
    return runner
