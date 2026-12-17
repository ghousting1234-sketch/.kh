from __future__ import annotations

import asyncio
import io
import json
import logging
import os
import re
import secrets
import time
import unicodedata

import aiohttp
from aiohttp import web

import frs_database as db

ROBLOX_API = "https://users.roblox.com/v1"
ROBLOX_OPEN_CLOUD_API = "https://apis.roblox.com/cloud/v2/users"
_CLUB_CHAT_RATE: dict[tuple[int, int, int], list[float]] = {}


def _normalize_roblox_about(value: object) -> str:
    """Normaliza a bio sem guardar ou registrar o texto recebido."""
    text = unicodedata.normalize("NFKD", str(value or "").casefold())
    text = "".join(char for char in text if not unicodedata.combining(char))
    invisible = {0x200b,0x200c,0x200d,0x200e,0x200f,0x202a,0x202b,0x202c,0x202d,0x202e,0x2060,0xfeff}
    text = "".join(char for char in text if ord(char) not in invisible)
    return re.sub(r"[^a-z0-9]", "", text)


def _roblox_challenge_matches(about: object, challenge: str) -> bool:
    token = _normalize_roblox_about(challenge)
    return bool(token and token in _normalize_roblox_about(about))


def _roblox_link_state(existing, requested_user_id: int) -> str:
    """Retorna verified, pending ou new sem renovar códigos válidos."""
    if existing and int(existing["roblox_user_id"]) == int(requested_user_id):
        if str(existing["verified_at"] or "").strip():
            return "verified"
        if str(existing["challenge"] or "").strip():
            return "pending"
    return "new"


async def _read_roblox_about(user_id: int) -> tuple[str, str, bool]:
    """Lê a bio pela Open Cloud se configurada; usa a API pública legada como fallback."""
    api_key = os.getenv("ROBLOX_OPEN_CLOUD_API_KEY", "").strip()
    timeout = aiohttp.ClientTimeout(total=12, connect=4)
    if api_key:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(
                f"{ROBLOX_OPEN_CLOUD_API}/{int(user_id)}",
                headers={"x-api-key": api_key},
            ) as response:
                payload = await response.json(content_type=None)
                if response.status in (401, 403):
                    raise web.HTTPServiceUnavailable(
                        text="A chave Open Cloud da FRS foi recusada ou não tem a permissão user.advanced:read. Confira ROBLOX_OPEN_CLOUD_API_KEY no Railway."
                    )
                if response.status == 429:
                    raise web.HTTPServiceUnavailable(
                        text="A Roblox limitou temporariamente as consultas. Seu código foi preservado; tente verificar novamente daqui a pouco."
                    )
                if response.status != 200 or not isinstance(payload, dict):
                    raise web.HTTPBadGateway(
                        text=f"Não foi possível ler a bio pela Roblox Open Cloud (HTTP {response.status}). Seu código foi preservado."
                    )
                return str(payload.get("about") or ""), "open_cloud", "about" in payload

    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.get(f"{ROBLOX_API}/users/{int(user_id)}") as response:
            payload = await response.json(content_type=None)
            if response.status == 429:
                raise web.HTTPServiceUnavailable(
                    text="A Roblox limitou temporariamente as consultas. Seu código foi preservado; tente verificar novamente daqui a pouco."
                )
            if response.status != 200 or not isinstance(payload, dict):
                raise web.HTTPBadGateway(
                    text=f"Não foi possível ler a bio Roblox (HTTP {response.status}). Seu código foi preservado."
                )
            return str(payload.get("description") or ""), "legacy", "description" in payload


async def _identity(request: web.Request) -> dict:
    """Autentica a sessão persistida e confirma que o usuário pertence ao servidor FRS."""
    import os
    import frs_web as fw

    from frs_site_auth import site_identity
    site_user = await site_identity(request)
    if site_user:
        return site_user

    session_data = fw._load_discord_session(request)
    if not session_data:
        raise web.HTTPUnauthorized(text="Sua sessão expirou. Entre novamente com a FRS ou Discord.")

    user = session_data.get("user") or {}
    if not user.get("id"):
        raise web.HTTPUnauthorized(text="Sessão Discord inválida. Entre novamente.")

    bot_token = os.getenv("DISCORD_TOKEN", "").strip()
    if not bot_token:
        raise web.HTTPServiceUnavailable(text="Integração Discord indisponível: DISCORD_TOKEN não configurado.")
    guild_id = fw._guild_id()
    timeout = aiohttp.ClientTimeout(total=10, connect=4, sock_read=6)
    headers = {"Authorization": f"Bot {bot_token}"}
    try:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(
                f"{fw.DISCORD_API}/guilds/{guild_id}/members/{int(user['id'])}",
                headers=headers,
            ) as response:
                if response.status == 404:
                    raise web.HTTPForbidden(text="Entre no servidor oficial da FRS com esta mesma conta Discord.")
                if response.status != 200:
                    raise web.HTTPServiceUnavailable(text="O bot não conseguiu confirmar sua participação no servidor FRS.")
    except (aiohttp.ClientError, asyncio.TimeoutError):
        raise web.HTTPServiceUnavailable(text="Não foi possível validar sua conta no Discord agora. Tente novamente.")

    return user

def _member_row(guild_id: int, club_id: int, discord_id: int):
    with db.connect() as conn:
        row = conn.execute(
            """SELECT cm.role,cm.status,c.name,c.short_name,c.id
               FROM club_members cm JOIN clubs c ON c.id=cm.club_id
               WHERE cm.guild_id=? AND cm.club_id=? AND cm.discord_id=?
                 AND cm.status='active' AND c.status='approved'""",
            (guild_id, club_id, discord_id),
        ).fetchone()
    return dict(row) if row else None


async def _club_context(request: web.Request):
    user = await _identity(request)
    guild_id = __import__("frs_web")._guild_id()
    try:
        club_id = int(request.match_info["club_id"])
    except (KeyError, ValueError, TypeError):
        raise web.HTTPBadRequest(text="Clube inválido.")
    membership = _member_row(guild_id, club_id, int(user["id"]))
    if not membership:
        raise web.HTTPForbidden(text="Este espaço é privado. Sua conta FRS não está vinculada a este clube.")
    return user, guild_id, club_id, membership


async def roblox_start(request: web.Request) -> web.Response:
    user = await _identity(request)
    try:
        data = await request.json()
        username = " ".join(str(data.get("username", "")).split()).strip()
    except (ValueError, TypeError, AttributeError):
        raise web.HTTPBadRequest(text="Informe seu usuário Roblox.")
    if not username or len(username) > 32:
        raise web.HTTPBadRequest(text="Nome de usuário Roblox inválido.")
    timeout = aiohttp.ClientTimeout(total=12)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.post(
            f"{ROBLOX_API}/usernames/users",
            json={"usernames": [username], "excludeBannedUsers": True},
        ) as response:
            result = await response.json(content_type=None)
            if response.status != 200 or not isinstance(result, dict):
                raise web.HTTPBadGateway(text="Não foi possível consultar o Roblox agora.")
    users = result.get("data") or []
    if not users:
        raise web.HTTPNotFound(text="Não encontrei esse usuário Roblox. Confira a escrita.")
    roblox_user = users[0]
    roblox_user_id = int(roblox_user["id"])
    roblox_username = str(roblox_user["name"])
    guild_id = __import__("frs_web")._guild_id()
    with db.connect() as conn:
        existing = conn.execute(
            """SELECT roblox_user_id,roblox_username,challenge,verified_at
               FROM roblox_links WHERE guild_id=? AND discord_id=?""",
            (guild_id, int(user["id"])),
        ).fetchone()
        claimed_by_other = conn.execute(
            """SELECT discord_id,roblox_username,verified_at
               FROM roblox_links WHERE guild_id=? AND roblox_user_id=? AND discord_id<>?
               LIMIT 1""",
            (guild_id, roblox_user_id, int(user["id"])),
        ).fetchone()
    if claimed_by_other:
        raise web.HTTPConflict(
            text=("Esta conta Roblox já está vinculada a outro cadastro FRS. "
                  "Por segurança, não transferimos vínculos automaticamente. "
                  "Se esta conta Roblox é sua, solicite à Diretoria a revisão do vínculo antigo.")
        )
    state = _roblox_link_state(existing, roblox_user_id)
    if state == "verified":
        return web.json_response({
            "username": roblox_username, "verified": True, "pending": False,
            "message": "Esta conta Roblox já está conectada à sua carreira FRS."
        })
    if state == "pending":
        # Repetir o clique em Conectar não pode invalidar a frase já colocada na bio.
        challenge = str(existing["challenge"])
    else:
        challenge = secrets.token_urlsafe(5).replace("-", "").replace("_", "").upper()
        try:
            with db.transaction() as conn:
                conn.execute(
                    """INSERT INTO roblox_links(guild_id,discord_id,roblox_user_id,roblox_username,challenge,verified_at)
                       VALUES(?,?,?,?,?,'')
                       ON CONFLICT(guild_id,discord_id) DO UPDATE SET
                         roblox_user_id=excluded.roblox_user_id,roblox_username=excluded.roblox_username,
                         challenge=excluded.challenge,verified_at=''""",
                    (guild_id, int(user["id"]), roblox_user_id, roblox_username, challenge),
                )
        except __import__("sqlite3").IntegrityError:
            # Protege também contra duas solicitações simultâneas que passem pela consulta acima.
            raise web.HTTPConflict(
                text=("Esta conta Roblox já está vinculada a outro cadastro FRS. "
                      "Por segurança, não transferimos vínculos automaticamente. "
                      "Se esta conta Roblox é sua, solicite à Diretoria a revisão do vínculo antigo.")
            )
    phrase = f"FRS-UNIÃO {challenge}"
    return web.json_response({
        "username": roblox_username, "phrase": phrase, "verified": False, "pending": True,
        "reused": state == "pending",
        "instructions": "Coloque esta frase na bio do Roblox visível para Todos e depois toque em Verificar. O código permanece igual se você voltar ou recarregar a página.",
    })


async def _assign_player_role(guild_id: int, discord_id: int) -> tuple[bool, str]:
    """Aplica cargo Discord apenas quando a conta FRS está vinculada a um Discord."""
    if discord_id < 0:
        return False, "Conta FRS verificada. Como ela não está vinculada ao Discord, nenhum cargo Discord é necessário."
    import os
    import frs_web as fw
    bot_token = os.getenv("DISCORD_TOKEN", "").strip()
    if not bot_token:
        return False, "Bot sem DISCORD_TOKEN para aplicar o cargo."
    role_id = os.getenv("FRS_PLAYER_ROLE_ID", "").strip()
    timeout = aiohttp.ClientTimeout(total=12)
    headers = {"Authorization": f"Bot {bot_token}"}
    async with aiohttp.ClientSession(timeout=timeout) as session:
        if not role_id:
            async with session.get(f"{fw.DISCORD_API}/guilds/{guild_id}/roles",
                                   headers=headers) as response:
                roles = await response.json(content_type=None)
                if response.status != 200 or not isinstance(roles, list):
                    return False, "Não foi possível localizar o cargo Jogador no servidor."
            match = next((r for r in roles if str(r.get("name", "")).strip().casefold() == "jogador"), None)
            if not match:
                return False, "Crie no Discord um cargo chamado exatamente Jogador."
            role_id = str(match["id"])
        async with session.put(
            f"{fw.DISCORD_API}/guilds/{guild_id}/members/{discord_id}/roles/{role_id}",
            headers=headers,
        ) as response:
            if response.status in (200, 204):
                return True, "Cargo Jogador entregue."
            detail = await response.text()
            if response.status == 404:
                return False, "Cargo Jogador ou membro não encontrado. Confira FRS_PLAYER_ROLE_ID."
            if response.status == 403:
                return False, "O bot não tem Gerenciar Cargos ou o cargo dele está abaixo de Jogador."
            return False, f"Discord recusou a entrega do cargo (HTTP {response.status})."


async def roblox_verify(request: web.Request) -> web.Response:
    user = await _identity(request)
    guild_id = __import__("frs_web")._guild_id()
    with db.connect() as conn:
        link = conn.execute(
            "SELECT * FROM roblox_links WHERE guild_id=? AND discord_id=?",
            (guild_id, int(user["id"])),
        ).fetchone()
    if not link:
        raise web.HTTPConflict(text="Informe seu usuário Roblox primeiro. A FRS ainda não tem uma conta pendente para verificar.")
    if str(link["verified_at"] or "").strip():
        return web.json_response({
            "verified": True, "username": str(link["roblox_username"]),
            "role_assigned": False, "role_message": "Conta já verificada.",
            "message": "Esta conta Roblox já está verificada na FRS."
        })
    if not str(link["challenge"] or "").strip():
        raise web.HTTPConflict(text="Não há código pendente. Toque em Conectar Roblox para gerar um código.")
    description, source, field_present = await _read_roblox_about(int(link["roblox_user_id"]))
    if not description.strip():
        if source == "open_cloud":
            reason = (
                "A Roblox não liberou o campo About para esta consulta. "
                "Na privacidade do perfil, deixe a opção de quem pode ver a bio como Todos e tente novamente. "
                "O código foi preservado."
            )
        elif not field_present:
            reason = (
                "A Roblox não está entregando a bio pelo endpoint público antigo. "
                "A FRS aceita Open Cloud: configure ROBLOX_OPEN_CLOUD_API_KEY no Railway com a permissão user.advanced:read. "
                "Também confira se a visibilidade da bio permite que Todos a vejam. Seu código foi preservado."
            )
        else:
            reason = (
                "A Roblox retornou a bio vazia. Confira se a frase está salva no campo Sobre/Bio do perfil "
                "e se a visibilidade está definida como Todos. O código foi preservado."
            )
        raise web.HTTPConflict(text=reason)
    if not _roblox_challenge_matches(description, str(link["challenge"])):
        raise web.HTTPConflict(
            text="A bio está visível, mas não contém o código pendente desta conexão. Copie a frase atual mostrada pela FRS; não é necessário gerar outro código. O verificador ignora maiúsculas, acentos, espaços e caracteres invisíveis."
        )
    verified_username = str(link["roblox_username"])
    with db.transaction() as conn:
        conn.execute(
            """UPDATE roblox_links SET roblox_username=?,challenge='',verified_at=CURRENT_TIMESTAMP
               WHERE guild_id=? AND discord_id=?""",
            (verified_username, guild_id, int(user["id"])),
        )
        existing_player = conn.execute(
            """SELECT id FROM players WHERE guild_id=? AND discord_id=? AND status='active'
               ORDER BY id LIMIT 1""",
            (guild_id, int(user["id"])),
        ).fetchone()
        if existing_player:
            player_id = int(existing_player["id"])
            conn.execute(
                """UPDATE players SET player_name=?,roblox_user_id=?,roblox_username=?,
                   photo_url=CASE WHEN photo_data IS NULL AND COALESCE(photo_url,'')=''
                                  THEN ? ELSE photo_url END
                   WHERE id=? AND guild_id=?""",
                (verified_username, int(link["roblox_user_id"]), verified_username,
                 f"/api/players/{player_id}/photo", player_id, guild_id),
            )
    role_assigned, role_message = await _assign_player_role(guild_id, int(user["id"]))
    message = "Perfil Roblox verificado. " + (
        "Cargo Jogador entregue automaticamente." if role_assigned else
        "Perfil verificado, mas o cargo não foi aplicado: " + role_message
    )
    return web.json_response({
        "verified": True, "username": verified_username,
        "role_assigned": role_assigned, "role_message": role_message, "message": message
    })


async def roblox_status(request: web.Request) -> web.Response:
    user = await _identity(request)
    guild_id = __import__("frs_web")._guild_id()
    with db.connect() as conn:
        row = conn.execute(
            """SELECT roblox_username,challenge,verified_at
               FROM roblox_links WHERE guild_id=? AND discord_id=?""",
            (guild_id, int(user["id"])),
        ).fetchone()
    if not row:
        return web.json_response({
            "roblox_username": None, "verified_at": None,
            "verified": False, "pending": False, "phrase": None
        })
    verified = bool(str(row["verified_at"] or "").strip())
    pending = bool(not verified and str(row["challenge"] or "").strip())
    return web.json_response({
        "roblox_username": row["roblox_username"],
        "verified_at": row["verified_at"] or None,
        "verified": verified,
        "pending": pending,
        "phrase": f"FRS-UNIÃO {row['challenge']}" if pending else None
    })


async def admin_roblox_link_release(request: web.Request) -> web.Response:
    """Diretoria pode liberar somente o vínculo Roblox indicado, preservando a carreira."""
    import frs_web as fw

    user, _ = await fw._discord_member(request)
    fw._check_same_origin(request)
    try:
        data = await request.json()
        username = " ".join(str(data.get("username", "")).split()).strip()
        confirmation = " ".join(str(data.get("confirmation", "")).split()).strip()
    except (ValueError, TypeError, AttributeError):
        raise web.HTTPBadRequest(text="Informe o usuário Roblox e a confirmação.")

    if not username or len(username) > 32:
        raise web.HTTPBadRequest(text="Nome de usuário Roblox inválido.")
    if not confirmation or not secrets.compare_digest(
        confirmation.casefold(), username.casefold()
    ):
        raise web.HTTPBadRequest(
            text="Confirmação diferente. Digite exatamente o usuário Roblox informado."
        )

    timeout = aiohttp.ClientTimeout(total=12, connect=4)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.post(
            f"{ROBLOX_API}/usernames/users",
            json={"usernames": [username], "excludeBannedUsers": False},
        ) as response:
            payload = await response.json(content_type=None)
            if response.status != 200 or not isinstance(payload, dict):
                raise web.HTTPBadGateway(text="Não foi possível confirmar essa conta na Roblox agora.")

    matches = payload.get("data") or []
    if not matches:
        raise web.HTTPNotFound(text="Usuário Roblox não encontrado. Confira o nome.")
    roblox_user = matches[0]
    roblox_user_id = int(roblox_user["id"])
    canonical_username = str(roblox_user.get("name") or username)
    guild_id = fw._guild_id()

    with db.transaction() as conn:
        linked = conn.execute(
            """SELECT discord_id,roblox_username,verified_at
               FROM roblox_links WHERE guild_id=? AND roblox_user_id=?""",
            (guild_id, roblox_user_id),
        ).fetchone()
        if not linked:
            raise web.HTTPNotFound(
                text=f"A conta Roblox {canonical_username} não possui vínculo antigo nesta Federação."
            )
        removed = conn.execute(
            "DELETE FROM roblox_links WHERE guild_id=? AND roblox_user_id=?",
            (guild_id, roblox_user_id),
        )
        if removed.rowcount != 1:
            raise web.HTTPConflict(
                text="O vínculo mudou durante a operação. Atualize o painel e tente novamente."
            )
        db.audit(
            conn, guild_id, int(user["id"]), "web.roblox_link.released",
            "roblox_link", roblox_user_id,
            f"username={canonical_username};previous_discord_id={int(linked['discord_id'])};"
            f"was_verified={bool(str(linked['verified_at'] or '').strip())}",
        )

    return web.json_response({
        "released": True,
        "username": canonical_username,
        "message": f"Vínculo antigo de {canonical_username} liberado. Agora você pode conectar essa conta ao cadastro FRS correto.",
        "preserved": [
            "cadastros e carreiras de jogadores",
            "clubes e elencos",
            "gols, estatísticas e partidas",
            "cartas, troféus e histórico",
        ],
    }, headers={"Cache-Control": "no-store"})


async def player_claim(request: web.Request) -> web.Response:
    user = await _identity(request)
    import frs_web as fw
    fw._check_same_origin(request)
    try:
        data = await request.json()
        player_id = int(data.get("player_id"))
    except (ValueError, TypeError, AttributeError):
        raise web.HTTPBadRequest(text="ID FRS inválido.")
    guild_id = fw._guild_id()
    with db.transaction() as conn:
        linked = conn.execute(
            "SELECT 1 FROM roblox_links WHERE guild_id=? AND discord_id=? AND verified_at<>''",
            (guild_id, int(user["id"])),
        ).fetchone()
        if not linked:
            raise web.HTTPForbidden(text="Vincule seu perfil Roblox antes de solicitar um perfil FRS.")
        player = conn.execute(
            "SELECT id,discord_id FROM players WHERE id=? AND guild_id=? AND status='active'",
            (player_id, guild_id),
        ).fetchone()
        if not player:
            raise web.HTTPNotFound(text="Perfil FRS não encontrado.")
        if player["discord_id"] not in (None, int(user["id"])):
            raise web.HTTPConflict(text="Este perfil já está vinculado a outro Discord. Procure a Diretoria.")
        conn.execute("UPDATE players SET discord_id=? WHERE id=? AND guild_id=?",
                     (int(user["id"]), player_id, guild_id))
    return web.json_response({"claimed": True, "player_id": player_id})


def _preserve_existing_player_club(existing, requested_club_id: int | None) -> int | None:
    """Protect an assigned club from being cleared or changed by the player's form."""
    if not existing or existing["club_id"] is None:
        return requested_club_id
    current_club_id = int(existing["club_id"])
    if requested_club_id not in (None, current_club_id):
        raise web.HTTPForbidden(
            text="Seu clube oficial só pode ser alterado pela Diretoria. O vínculo atual foi protegido."
        )
    return current_club_id


async def player_profile_get(request: web.Request) -> web.Response:
    """Restore the signed-in player's saved profile in the website form."""
    user = await _identity(request)
    import frs_web as fw
    with db.connect() as conn:
        row = conn.execute(
            """SELECT p.id,p.player_name,p.position,p.club_id,p.photo_url,p.roblox_username,p.status,
                      c.name AS club_name
               FROM players p LEFT JOIN clubs c ON c.id=p.club_id
               WHERE p.guild_id=? AND p.discord_id=? AND p.status IN ('active','pending')
               ORDER BY p.id LIMIT 1""",
            (fw._guild_id(), int(user["id"])),
        ).fetchone()
    if not row:
        return web.json_response({"exists": False})
    return web.json_response({
        "exists": True,
        "player_id": int(row["id"]),
        "player_name": row["player_name"],
        "position": row["position"],
        "status": row["status"],
        "club_id": int(row["club_id"]) if row["club_id"] is not None else None,
        "club_name": row["club_name"] or "",
        "club_locked": row["club_id"] is not None,
        "photo_url": row["photo_url"] or "",
        "roblox_username": row["roblox_username"] or "",
        "career_url": f"/jogador/{int(row['id'])}",
    })


async def player_profile_save(request: web.Request) -> web.Response:
    user = await _identity(request)
    import frs_web as fw
    fw._check_same_origin(request)
    reader = await request.multipart()
    fields = {}
    photo_data = b""
    photo_mime = ""
    async for part in reader:
        if part.name == "photo":
            photo_mime = (part.headers.get("Content-Type") or "").lower()
            if photo_mime not in {"image/png", "image/jpeg", "image/webp"}:
                raise web.HTTPBadRequest(text="A foto precisa ser PNG, JPG ou WEBP.")
            photo_data = await part.read(decode=False)
            if not photo_data or len(photo_data) > 2 * 1024 * 1024:
                raise web.HTTPRequestEntityTooLarge(max_size=2 * 1024 * 1024, actual_size=len(photo_data))
        else:
            fields[part.name] = (await part.text()).strip()
    player_name = " ".join(fields.get("player_name", "").split()).strip()
    position = " ".join(fields.get("position", "Não informada").split()).strip() or "Não informada"
    try:
        club_id = int(fields.get("club_id", "")) if fields.get("club_id") else None
    except ValueError:
        raise web.HTTPBadRequest(text="Clube selecionado inválido.")
    guild_id = fw._guild_id()
    linked = None
    with db.connect() as conn:
        linked = conn.execute(
            """SELECT roblox_user_id,roblox_username FROM roblox_links
               WHERE guild_id=? AND discord_id=? AND verified_at<>''""",
            (guild_id, int(user["id"])),
        ).fetchone()
    roblox_user_id = int(linked["roblox_user_id"]) if linked else None
    roblox_username = str(linked["roblox_username"]) if linked else ""
    if linked:
        player_name = roblox_username
    if not player_name or len(player_name) > 40 or len(position) > 40:
        raise web.HTTPBadRequest(text="Informe um nick de 1 a 40 caracteres e uma posição válida.")
    roblox_avatar_url = ""
    if linked and not photo_data:
        try:
            timeout = aiohttp.ClientTimeout(total=8)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(
                    "https://thumbnails.roblox.com/v1/users/avatar-headshot",
                    params={"userIds": str(roblox_user_id), "size": "420x420",
                            "format": "Png", "isCircular": "false"},
                ) as response:
                    thumb = await response.json(content_type=None)
                    rows = thumb.get("data") or [] if isinstance(thumb, dict) else []
                    if response.status == 200 and rows and rows[0].get("state") == "Completed":
                        roblox_avatar_url = str(rows[0].get("imageUrl") or "")
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError):
            roblox_avatar_url = ""
    with db.transaction() as conn:
        existing = conn.execute(
            "SELECT id,club_id,status FROM players WHERE guild_id=? AND discord_id=? AND status IN ('active','pending') ORDER BY id LIMIT 1",
            (guild_id, int(user["id"])),
        ).fetchone()
        club_id = _preserve_existing_player_club(existing, club_id)
        if club_id is not None:
            club = conn.execute(
                "SELECT id,status FROM clubs WHERE id=? AND guild_id=?",
                (club_id, guild_id),
            ).fetchone()
            same_existing_club = bool(existing and existing["club_id"] is not None
                                       and int(existing["club_id"]) == club_id)
            if not club or (club["status"] != "approved" and not same_existing_club):
                raise web.HTTPBadRequest(text="Escolha um clube oficialmente aprovado.")
        if existing:
            player_id = int(existing["id"])
            if photo_data:
                conn.execute(
                    """UPDATE players SET player_name=?,position=?,club_id=?,photo_url=?,
                       photo_data=?,photo_mime=?,roblox_user_id=?,roblox_username=?
                       WHERE id=? AND guild_id=?""",
                    (player_name,position,club_id,f"/api/players/{player_id}/photo",
                     photo_data,photo_mime,roblox_user_id,roblox_username,player_id,guild_id),
                )
            else:
                conn.execute(
                    """UPDATE players SET player_name=?,position=?,club_id=?,
                       photo_url=CASE WHEN ?<>'' THEN ? ELSE photo_url END,
                       roblox_user_id=COALESCE(?,roblox_user_id),
                       roblox_username=CASE WHEN ?<>'' THEN ? ELSE roblox_username END
                       WHERE id=? AND guild_id=?""",
                    (player_name,position,club_id,roblox_avatar_url,roblox_avatar_url,
                     roblox_user_id,roblox_username,roblox_username,player_id,guild_id),
                )
        else:
            cur = conn.execute(
                """INSERT INTO players
                   (guild_id,club_id,discord_id,player_name,position,photo_url,roblox_user_id,roblox_username,status)
                   VALUES(?,?,?,?,?,?,?,?, 'pending')""",
                (guild_id,club_id,int(user["id"]),player_name,position,
                 roblox_avatar_url,roblox_user_id,roblox_username),
            )
            player_id = int(cur.lastrowid)
            if photo_data:
                conn.execute(
                    "UPDATE players SET photo_url=?,photo_data=?,photo_mime=? WHERE id=?",
                    (f"/api/players/{player_id}/photo",photo_data,photo_mime,player_id),
                )
        db.audit(conn,guild_id,int(user["id"]),"web.player_profile.saved","player",player_id)
    player_status = str(existing["status"]) if existing else "pending"
    return web.json_response({"saved":True,"player_id":player_id,"status":player_status,
                              "club_id":club_id,"club_locked":club_id is not None,
                              "roblox_username":roblox_username or None,
                              "career_url":f"/jogador/{player_id}",
                              "message":("Cadastro enviado à Diretoria para aprovação. Seu perfil ficará público depois da aprovação." if player_status == "pending" else ("Perfil salvo e sincronizado com Roblox." if linked else "Perfil salvo. Conecte o Roblox para sincronizar nick e avatar."))},status=201)


async def player_photo(request: web.Request) -> web.Response:
    try:
        player_id = int(request.match_info["player_id"])
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Jogador inválido.")
    with db.connect() as conn:
        row = conn.execute(
            """SELECT photo_data,photo_mime,photo_url,roblox_user_id
               FROM players WHERE id=? AND status='active'""",
            (player_id,),
        ).fetchone()
    if not row:
        raise web.HTTPNotFound(text="Foto de perfil não encontrada.")
    if row["photo_data"]:
        return web.Response(
            body=bytes(row["photo_data"]),
            content_type=row["photo_mime"] or "image/jpeg",
            headers={"Cache-Control":"public, max-age=300","X-Content-Type-Options":"nosniff"},
        )
    # Perfil já vinculado ao Roblox: recupera a miniatura mesmo quando a conta
    # foi conectada depois que o jogador criou seu perfil FRS.
    if row["roblox_user_id"]:
        try:
            timeout = aiohttp.ClientTimeout(total=8, connect=3)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.get(
                    "https://thumbnails.roblox.com/v1/users/avatar-headshot",
                    params={"userIds": str(int(row["roblox_user_id"])), "size": "420x420",
                            "format": "Png", "isCircular": "false"},
                ) as response:
                    data = await response.json(content_type=None)
                    items = data.get("data") or [] if isinstance(data, dict) else []
                    if response.status == 200 and items and items[0].get("state") == "Completed":
                        image_url = str(items[0].get("imageUrl") or "")
                        if image_url.startswith("https://"):
                            raise web.HTTPFound(image_url)
        except web.HTTPFound:
            raise
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError):
            pass
    stored_url = str(row["photo_url"] or "").strip()
    if stored_url.startswith("https://"):
        raise web.HTTPFound(stored_url)
    raise web.HTTPNotFound(text="Este jogador ainda não possui uma foto de perfil.")


async def card_submit(request: web.Request) -> web.Response:
    user = await _identity(request)
    import frs_web as fw
    fw._check_same_origin(request)
    reader = await request.multipart()
    fields = {}
    image_data = b""
    mime = ""
    async for part in reader:
        if part.name == "screenshot":
            mime = (part.headers.get("Content-Type") or "").lower()
            if mime not in {"image/png", "image/jpeg", "image/webp"}:
                raise web.HTTPBadRequest(text="Envie uma imagem PNG, JPG ou WEBP.")
            image_data = await part.read(decode=False)
            if not image_data or len(image_data) > 4 * 1024 * 1024:
                raise web.HTTPRequestEntityTooLarge(max_size=4 * 1024 * 1024, actual_size=len(image_data))
        else:
            fields[part.name] = (await part.text()).strip()
    if not image_data:
        raise web.HTTPBadRequest(text="Anexe a captura original da Player Card.")
    card_type = fields.get("card_type", "Classic")
    allowed_types = {"Classic", "Milestone", "Country", "Frostbite", "Outra / não sei"}
    if card_type not in allowed_types:
        raise web.HTTPBadRequest(text="Categoria de carta inválida.")
    try:
        player_id = int(fields.get("player_id", "")) if fields.get("player_id") else None
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Perfil FRS inválido.")
    guild_id = fw._guild_id()
    with db.transaction() as conn:
        if player_id is None:
            player = conn.execute(
                "SELECT id FROM players WHERE guild_id=? AND discord_id=? AND status='active' ORDER BY id LIMIT 1",
                (guild_id, int(user["id"])),
            ).fetchone()
            player_id = int(player["id"]) if player else None
        else:
            player = conn.execute(
                "SELECT id FROM players WHERE id=? AND guild_id=? AND discord_id=? AND status='active'",
                (player_id, guild_id, int(user["id"])),
            ).fetchone()
        if not player or player_id is None:
            raise web.HTTPForbidden(text="Salve primeiro seu perfil de jogador FRS.")
        conn.execute(
            """INSERT INTO player_cards
               (guild_id,player_id,original_image,mime_type,card_type,status,submitted_by)
               VALUES(?,?,?,?,?,'pending',?)
               ON CONFLICT(player_id) DO UPDATE SET
                 original_image=excluded.original_image,mime_type=excluded.mime_type,
                 card_type=excluded.card_type,status='pending',submitted_by=excluded.submitted_by,
                 reviewed_by=NULL,reviewed_at=NULL,created_at=CURRENT_TIMESTAMP""",
            (guild_id, player_id, image_data, mime, card_type, int(user["id"])),
        )
        db.audit(conn, guild_id, int(user["id"]), "web.player_card.submitted", "player", player_id,
                 "Categoria: " + card_type)
    return web.json_response({"submitted": True, "status": "pending",
                              "message": "Player Card original enviada para conferência da Diretoria."}, status=201)


async def card_public(request: web.Request) -> web.Response:
    try:
        player_id = int(request.match_info["player_id"])
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Jogador inválido.")
    guild_id = __import__("frs_web")._guild_id()
    with db.connect() as conn:
        row = conn.execute(
            """SELECT card_type,status,created_at FROM player_cards
               WHERE guild_id=? AND player_id=? AND status='approved'""",
            (guild_id, player_id),
        ).fetchone()
    return web.json_response(dict(row) if row else {"status": "not_verified"})


async def card_image(request: web.Request) -> web.Response:
    try:
        player_id = int(request.match_info["player_id"])
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Jogador inválido.")
    guild_id = __import__("frs_web")._guild_id()
    with db.connect() as conn:
        row = conn.execute(
            """SELECT original_image,mime_type FROM player_cards
               WHERE guild_id=? AND player_id=? AND status='approved'""",
            (guild_id, player_id),
        ).fetchone()
    if not row:
        raise web.HTTPNotFound(text="Carta original ainda não validada.")
    return web.Response(body=bytes(row["original_image"]), content_type=row["mime_type"],
                        headers={"Cache-Control": "public, max-age=300", "X-Content-Type-Options": "nosniff"})


async def admin_card_queue(request: web.Request) -> web.Response:
    import frs_web as fw
    await fw._discord_member(request)
    guild_id = fw._guild_id()
    with db.connect() as conn:
        rows = conn.execute(
            """SELECT pc.id,pc.player_id,pc.card_type,pc.created_at,p.player_name
               FROM player_cards pc JOIN players p ON p.id=pc.player_id
               WHERE pc.guild_id=? AND pc.status='pending' ORDER BY pc.created_at LIMIT 100""",
            (guild_id,),
        ).fetchall()
    return web.json_response([dict(r) for r in rows])


async def admin_card_image(request: web.Request) -> web.Response:
    import frs_web as fw
    await fw._discord_member(request)
    try:
        card_id = int(request.match_info["card_id"])
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Carta inválida.")
    with db.connect() as conn:
        row = conn.execute("SELECT original_image,mime_type FROM player_cards WHERE id=? AND guild_id=?",
                           (card_id, fw._guild_id())).fetchone()
    if not row:
        raise web.HTTPNotFound(text="Carta não encontrada.")
    return web.Response(body=bytes(row["original_image"]), content_type=row["mime_type"],
                        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


async def admin_card_decision(request: web.Request) -> web.Response:
    import frs_web as fw
    user, _ = await fw._discord_member(request)
    fw._check_same_origin(request)
    try:
        card_id = int(request.match_info["card_id"])
        data = await request.json()
        decision = str(data.get("decision", "")).lower()
    except (ValueError, TypeError, AttributeError):
        raise web.HTTPBadRequest(text="Decisão inválida.")
    if decision not in {"approved", "rejected"}:
        raise web.HTTPBadRequest(text="Use approved ou rejected.")
    guild_id = fw._guild_id()
    with db.transaction() as conn:
        cur = conn.execute(
            """UPDATE player_cards SET status=?,reviewed_by=?,reviewed_at=CURRENT_TIMESTAMP
               WHERE id=? AND guild_id=? AND status='pending'""",
            (decision, int(user["id"]), card_id, guild_id),
        )
        if cur.rowcount != 1:
            raise web.HTTPNotFound(text="Carta pendente não encontrada.")
        db.audit(conn, guild_id, int(user["id"]), "web.player_card."+decision, "player_card", card_id)
    return web.json_response({"id": card_id, "status": decision})


async def club_request_submit(request: web.Request) -> web.Response:
    user = await _identity(request)
    import frs_web as fw
    fw._check_same_origin(request)
    reader = await request.multipart()
    fields = {}
    image_data = b""
    image_mime = ""
    async for part in reader:
        if part.name == "image":
            image_mime = (part.headers.get("Content-Type") or "").lower()
            if image_mime not in {"image/png", "image/jpeg", "image/webp"}:
                raise web.HTTPBadRequest(text="O escudo precisa ser PNG, JPG ou WEBP.")
            image_data = await part.read(decode=False)
            if not image_data or len(image_data) > 3 * 1024 * 1024:
                raise web.HTTPRequestEntityTooLarge(max_size=3 * 1024 * 1024, actual_size=len(image_data))
        else:
            fields[part.name] = (await part.text()).strip()
    name = " ".join(fields.get("club_name", "").split()).strip()
    division = fields.get("division", "Segunda Divisão").strip()
    if len(name) < 2 or len(name) > 60:
        raise web.HTTPBadRequest(text="O nome do clube deve ter entre 2 e 60 caracteres.")
    if division not in {"Primeira Divisão", "Segunda Divisão"}:
        raise web.HTTPBadRequest(text="Divisão inválida.")
    if not image_data:
        raise web.HTTPBadRequest(text="Anexe o escudo ou imagem do clube.")
    guild_id = fw._guild_id()
    with db.transaction() as conn:
        duplicate = conn.execute(
            """SELECT id FROM club_requests WHERE guild_id=? AND requester_id=?
               AND status='pending' LIMIT 1""",
            (guild_id,int(user["id"])),
        ).fetchone()
        exists = conn.execute(
            """SELECT id FROM clubs WHERE guild_id=? AND name=? COLLATE NOCASE
               AND status IN ('pending','approved') LIMIT 1""",
            (guild_id,name),
        ).fetchone()
        pending = conn.execute(
            """SELECT id FROM club_requests WHERE guild_id=? AND club_name=? COLLATE NOCASE
               AND status='pending' LIMIT 1""",
            (guild_id,name),
        ).fetchone()
        if duplicate:
            raise web.HTTPConflict(text="Você já tem uma solicitação pendente.")
        if exists or pending:
            raise web.HTTPConflict(text="Esse nome já está cadastrado ou em análise.")
        cur = conn.execute(
            """INSERT INTO club_requests
               (guild_id,requester_id,club_name,division,status,image_data,image_mime)
               VALUES(?,?,?,?,'pending',?,?)""",
            (guild_id,int(user["id"]),name,division,image_data,image_mime),
        )
        request_id = int(cur.lastrowid)
        db.audit(conn,guild_id,int(user["id"]),"web.club.requested","club_request",
                 request_id,name)
    return web.json_response({"submitted":True,"request_id":request_id,
                              "message":"Solicitação enviada à fila da Diretoria."},status=201)


async def my_club_requests(request: web.Request) -> web.Response:
    """Show the signed-in site's own club applications without requiring Discord."""
    user = await _identity(request)
    guild_id = __import__("frs_web")._guild_id()
    with db.connect() as conn:
        rows = conn.execute(
            """SELECT cr.id,cr.club_name,cr.division,cr.status,cr.created_at,
                      cr.decided_at,cr.approved_club_id,c.short_name,c.name AS approved_name
               FROM club_requests cr
               LEFT JOIN clubs c ON c.id=cr.approved_club_id AND c.guild_id=cr.guild_id
               WHERE cr.guild_id=? AND cr.requester_id=?
               ORDER BY cr.id DESC LIMIT 20""",
            (guild_id, int(user["id"])),
        ).fetchall()
    return web.json_response([dict(row) for row in rows])


async def admin_club_request_image(request: web.Request) -> web.Response:
    import frs_web as fw
    await fw._discord_member(request)
    try:
        request_id = int(request.match_info["request_id"])
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Solicitação inválida.")
    with db.connect() as conn:
        row = conn.execute(
            "SELECT image_data,image_mime FROM club_requests WHERE id=? AND guild_id=?",
            (request_id,fw._guild_id()),
        ).fetchone()
    if not row or not row["image_data"]:
        raise web.HTTPNotFound(text="Imagem não encontrada.")
    return web.Response(body=bytes(row["image_data"]),content_type=row["image_mime"] or "image/jpeg",
                        headers={"Cache-Control":"no-store","X-Content-Type-Options":"nosniff"})


async def club_image(request: web.Request) -> web.Response:
    try:
        club_id = int(request.match_info["club_id"])
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Clube inválido.")
    guild_id = __import__("frs_web")._guild_id()
    with db.connect() as conn:
        row = conn.execute(
            "SELECT image_data,image_mime FROM clubs WHERE id=? AND guild_id=? AND status='approved'",
            (club_id,guild_id),
        ).fetchone()
    if not row or not row["image_data"]:
        raise web.HTTPNotFound(text="Escudo não encontrado.")
    return web.Response(body=bytes(row["image_data"]),content_type=row["image_mime"] or "image/jpeg",
                        headers={"Cache-Control":"public, max-age=300","X-Content-Type-Options":"nosniff"})


async def club_page(request: web.Request) -> web.StreamResponse:
    import frs_web as fw
    page = fw.ROOT / "club.html"
    if not page.is_file():
        raise web.HTTPNotFound(text="Workspace dos clubes ainda não instalado.")
    return web.FileResponse(page)


async def club_workspace_page(request: web.Request) -> web.StreamResponse:
    """Serve o workspace somente para uma conta que já pertence a pelo menos um clube."""
    try:
        user = await _identity(request)
    except web.HTTPUnauthorized:
        raise web.HTTPFound(location="/entrar?next=%2Fseu-clube")
    guild_id = __import__("frs_web")._guild_id()
    with db.connect() as conn:
        membership = conn.execute(
            """SELECT 1 FROM club_members cm JOIN clubs c ON c.id=cm.club_id
               WHERE cm.guild_id=? AND cm.discord_id=? AND cm.status='active'
                 AND c.status='approved' LIMIT 1""",
            (guild_id, int(user["id"])),
        ).fetchone()
    if not membership:
        raise web.HTTPForbidden(text="A opção Seu clube só está disponível para membros vinculados a um clube aprovado.")
    import frs_web as fw
    page = fw.ROOT / "club_workspace.html"
    if not page.is_file():
        raise web.HTTPNotFound(text="Workspace do clube ainda não instalado.")
    return web.FileResponse(page)


async def club_workspace(request: web.Request) -> web.Response:
    user = await _identity(request)
    guild_id = __import__("frs_web")._guild_id()
    with db.connect() as conn:
        rows = conn.execute(
            """SELECT c.id,c.name,c.short_name,c.image_url,cm.role
               FROM club_members cm JOIN clubs c ON c.id=cm.club_id
               WHERE cm.guild_id=? AND cm.discord_id=? AND cm.status='active'
                 AND c.status='approved' ORDER BY c.name""",
            (guild_id, int(user["id"])),
        ).fetchall()
    return web.json_response({
        "user_id": str(user["id"]),
        "provider": user.get("provider", "discord"),
        "clubs": [dict(r) for r in rows],
    })


async def club_detail(request: web.Request) -> web.Response:
    user, guild_id, club_id, membership = await _club_context(request)
    with db.connect() as conn:
        club = conn.execute(
            "SELECT id,name,short_name,division,image_url FROM clubs WHERE id=? AND guild_id=?",
            (club_id, guild_id),
        ).fetchone()
        members = conn.execute(
            """SELECT cm.discord_id,cm.role,
                      COALESCE(p.player_name,sa.display_name,sa.username,
                               CASE WHEN cm.discord_id<0 THEN 'Conta FRS' ELSE 'Membro Discord' END) AS member_name
               FROM club_members cm
               LEFT JOIN players p ON p.discord_id=cm.discord_id AND p.guild_id=cm.guild_id
               LEFT JOIN frs_site_accounts sa ON sa.id=-cm.discord_id AND cm.discord_id<0 AND sa.guild_id=cm.guild_id
               WHERE cm.guild_id=? AND cm.club_id=? AND cm.status='active'
               ORDER BY CASE cm.role WHEN 'president' THEN 0 WHEN 'manager' THEN 1 ELSE 2 END,
                        member_name COLLATE NOCASE""",
            (guild_id, club_id),
        ).fetchall()
        announcements = conn.execute(
            """SELECT ca.id,ca.author_id,ca.title,ca.body,ca.created_at,
                      COALESCE(sa.display_name,sa.username,'Diretoria do clube') AS author_name
               FROM club_announcements ca
               LEFT JOIN frs_site_accounts sa ON sa.id=-ca.author_id AND ca.author_id<0 AND sa.guild_id=ca.guild_id
               WHERE ca.guild_id=? AND ca.club_id=? ORDER BY ca.id DESC LIMIT 30""",
            (guild_id, club_id),
        ).fetchall()
        messages = conn.execute(
            """SELECT cm.id,cm.discord_id,cm.body,cm.created_at,
                      COALESCE(p.player_name,sa.display_name,sa.username,
                               CASE WHEN cm.discord_id<0 THEN 'Membro FRS' ELSE 'Membro Discord' END) AS author_name
               FROM club_messages cm
               LEFT JOIN players p ON p.discord_id=cm.discord_id AND p.guild_id=cm.guild_id
               LEFT JOIN frs_site_accounts sa ON sa.id=-cm.discord_id AND cm.discord_id<0 AND sa.guild_id=cm.guild_id
               WHERE cm.guild_id=? AND cm.club_id=? ORDER BY cm.id DESC LIMIT 60""",
            (guild_id, club_id),
        ).fetchall()
    return web.json_response({"club": dict(club), "my_role": membership["role"],
                              "members": [dict(r) for r in members],
                              "announcements": list(reversed([dict(r) for r in announcements])),
                              "messages": list(reversed([dict(r) for r in messages]))})


async def club_media_list(request: web.Request) -> web.Response:
    user, guild_id, club_id, membership = await _club_context(request)
    with db.connect() as conn:
        rows = conn.execute(
            """SELECT cm.id,cm.media_type,cm.original_name,cm.caption,cm.mime_type,
                      cm.size_bytes,cm.created_at,cm.uploader_id,
                      COALESCE(sa.display_name,sa.username,p.player_name,
                               CASE WHEN cm.uploader_id<0 THEN 'Membro FRS' ELSE 'Membro do clube' END) AS uploader_name
               FROM club_media cm
               LEFT JOIN frs_site_accounts sa
                 ON sa.id=-cm.uploader_id AND cm.uploader_id<0 AND sa.guild_id=cm.guild_id
               LEFT JOIN players p
                 ON p.discord_id=cm.uploader_id AND cm.uploader_id>0 AND p.guild_id=cm.guild_id
               WHERE cm.guild_id=? AND cm.club_id=?
               ORDER BY cm.id DESC LIMIT 60""",
            (guild_id, club_id),
        ).fetchall()
    return web.json_response([
        {
            **dict(row),
            "url": f"/api/club/{club_id}/media/{int(row['id'])}/file",
            "can_delete": int(row["uploader_id"]) == int(user["id"]) or membership["role"] in {"president", "manager"},
        }
        for row in rows
    ])


async def club_media_upload(request: web.Request) -> web.Response:
    user, guild_id, club_id, _ = await _club_context(request)
    import frs_web as fw
    fw._check_same_origin(request)
    reader = await request.multipart()
    caption = ""
    filename = "media"
    mime = ""
    file_data = b""
    async for part in reader:
        if part.name == "caption":
            caption = " ".join((await part.text()).split())[:240]
        elif part.name == "file":
            filename = (part.filename or "media").replace("\\", "/").split("/")[-1][:120]
            mime = (part.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
            file_data = await part.read(decode=False)
    max_size = 12 * 1024 * 1024
    if not file_data:
        raise web.HTTPBadRequest(text="Escolha uma imagem ou vídeo para publicar.")
    if len(file_data) > max_size:
        raise web.HTTPRequestEntityTooLarge(max_size=max_size, actual_size=len(file_data))
    signatures = {
        "image/png": file_data.startswith(b"\x89PNG\r\n\x1a\n"),
        "image/jpeg": file_data.startswith(b"\xff\xd8\xff"),
        "image/webp": len(file_data) >= 12 and file_data[:4] == b"RIFF" and file_data[8:12] == b"WEBP",
        "video/mp4": len(file_data) >= 12 and file_data[4:8] == b"ftyp",
        "video/webm": file_data.startswith(b"\x1aE\xdf\xa3"),
    }
    if mime not in signatures or not signatures[mime]:
        raise web.HTTPBadRequest(text="Formato não aceito. Use PNG, JPG, WEBP, MP4 ou WEBM.")
    media_type = "image" if mime.startswith("image/") else "video"
    with db.transaction() as conn:
        cur = conn.execute(
            """INSERT INTO club_media
               (guild_id,club_id,uploader_id,media_type,original_name,mime_type,caption,file_data,size_bytes)
               VALUES(?,?,?,?,?,?,?,?,?)""",
            (guild_id, club_id, int(user["id"]), media_type, filename or "media", mime,
             caption, file_data, len(file_data)),
        )
        media_id = int(cur.lastrowid)
        db.audit(conn, guild_id, int(user["id"]), "web.club.media_uploaded",
                 "club_media", media_id, f"club={club_id};type={media_type};bytes={len(file_data)}")
    return web.json_response({"uploaded": True, "id": media_id, "media_type": media_type,
                              "message": "Mídia publicada no espaço privado do clube."}, status=201)


async def club_media_file(request: web.Request) -> web.Response:
    _, guild_id, club_id, _ = await _club_context(request)
    try:
        media_id = int(request.match_info["media_id"])
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Mídia inválida.")
    with db.connect() as conn:
        row = conn.execute(
            """SELECT mime_type,original_name,file_data FROM club_media
               WHERE id=? AND guild_id=? AND club_id=?""",
            (media_id, guild_id, club_id),
        ).fetchone()
    if not row:
        raise web.HTTPNotFound(text="Mídia não encontrada neste clube.")
    safe_name = re.sub(r"[^A-Za-z0-9._-]", "_", str(row["original_name"] or "media"))[:100] or "media"
    return web.Response(
        body=bytes(row["file_data"]),
        content_type=str(row["mime_type"]),
        headers={
            "Content-Disposition": f'inline; filename="{safe_name}"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )


async def club_media_delete(request: web.Request) -> web.Response:
    user, guild_id, club_id, membership = await _club_context(request)
    import frs_web as fw
    fw._check_same_origin(request)
    try:
        media_id = int(request.match_info["media_id"])
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Mídia inválida.")
    with db.transaction() as conn:
        row = conn.execute(
            "SELECT uploader_id FROM club_media WHERE id=? AND guild_id=? AND club_id=?",
            (media_id, guild_id, club_id),
        ).fetchone()
        if not row:
            raise web.HTTPNotFound(text="Mídia não encontrada.")
        if int(row["uploader_id"]) != int(user["id"]) and membership["role"] not in {"president", "manager"}:
            raise web.HTTPForbidden(text="Você só pode remover suas próprias mídias. Gestores podem moderar toda a galeria.")
        conn.execute("DELETE FROM club_media WHERE id=? AND guild_id=? AND club_id=?",
                     (media_id, guild_id, club_id))
        db.audit(conn, guild_id, int(user["id"]), "web.club.media_deleted",
                 "club_media", media_id, f"club={club_id}")
    return web.json_response({"deleted": True, "id": media_id})


async def club_message(request: web.Request) -> web.Response:
    user, guild_id, club_id, _ = await _club_context(request)
    import frs_web as fw
    fw._check_same_origin(request)
    try:
        data = await request.json()
        body = " ".join(str(data.get("body", "")).split())
    except (ValueError, TypeError, AttributeError):
        raise web.HTTPBadRequest(text="Mensagem inválida.")
    if not body or len(body) > 1200:
        raise web.HTTPBadRequest(text="A mensagem deve ter entre 1 e 1200 caracteres.")
    now = time.time()
    rate_key = (guild_id, club_id, int(user["id"]))
    recent = [stamp for stamp in _CLUB_CHAT_RATE.get(rate_key, []) if now - stamp < 60]
    if len(recent) >= 20:
        raise web.HTTPTooManyRequests(text="Você enviou muitas mensagens. Aguarde um pouco.")
    recent.append(now)
    _CLUB_CHAT_RATE[rate_key] = recent
    with db.transaction() as conn:
        cur = conn.execute(
            "INSERT INTO club_messages(guild_id,club_id,discord_id,body) VALUES(?,?,?,?)",
            (guild_id, club_id, int(user["id"]), body),
        )
    return web.json_response({"id": cur.lastrowid}, status=201)




async def community_page(request: web.Request) -> web.StreamResponse:
    """Serve the public community chat only to authenticated FRS accounts."""
    try:
        await _identity(request)
    except web.HTTPUnauthorized:
        raise web.HTTPFound(location="/entrar?next=%2Fcomunidade")
    import frs_web as fw
    page = fw.ROOT / "community.html"
    if not page.is_file():
        raise web.HTTPNotFound(text="Chat geral ainda não instalado.")
    return web.FileResponse(page)


async def community_messages(request: web.Request) -> web.Response:
    user = await _identity(request)
    guild_id = __import__("frs_web")._guild_id()
    with db.connect() as conn:
        rows = conn.execute(
            """SELECT id,sender_id,author_name,body,created_at
               FROM community_messages
               WHERE guild_id=?
               ORDER BY id DESC LIMIT 80""",
            (guild_id,),
        ).fetchall()
    actor_id = int(user["id"])
    messages = [
        {
            "id": int(row["id"]),
            "sender_id": int(row["sender_id"]),
            "author_name": str(row["author_name"]),
            "body": str(row["body"]),
            "created_at": str(row["created_at"]),
            "mine": int(row["sender_id"]) == actor_id,
        }
        for row in reversed(rows)
    ]
    display_name = (
        user.get("display_name") or user.get("global_name")
        or user.get("username") or "Membro FRS"
    )
    return web.json_response(
        {"me": {"id": actor_id, "display_name": str(display_name), "provider": user.get("provider", "discord")},
         "messages": messages},
        headers={"Cache-Control": "no-store, private"},
    )




def _ensure_community_push_schema() -> None:
    with db.connect() as conn:
        conn.execute(
            """CREATE TABLE IF NOT EXISTS community_push_subscriptions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER NOT NULL,
                account_id INTEGER NOT NULL,
                endpoint TEXT NOT NULL,
                p256dh TEXT NOT NULL,
                auth TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(guild_id, account_id, endpoint)
            )"""
        )
        conn.execute(
            """CREATE INDEX IF NOT EXISTS idx_community_push_account
               ON community_push_subscriptions(guild_id, account_id)"""
        )


async def community_push_public_key(request: web.Request) -> web.Response:
    await _identity(request)
    public_key = os.getenv("FRS_VAPID_PUBLIC_KEY", "").strip()
    if not public_key:
        raise web.HTTPServiceUnavailable(text="As notificações da FRS ainda não estão configuradas.")
    return web.json_response({"public_key": public_key}, headers={"Cache-Control": "no-store, private"})


async def community_push_subscribe(request: web.Request) -> web.Response:
    user = await _identity(request)
    import frs_web as fw
    fw._check_same_origin(request)
    try:
        data = await request.json()
        subscription = data.get("subscription") if isinstance(data, dict) else None
        if not isinstance(subscription, dict):
            subscription = data
        endpoint = str(subscription.get("endpoint") or "").strip()
        keys = subscription.get("keys") if isinstance(subscription, dict) else None
        p256dh = str((keys or {}).get("p256dh") or "").strip()
        auth = str((keys or {}).get("auth") or "").strip()
    except (ValueError, TypeError, AttributeError):
        raise web.HTTPBadRequest(text="Inscrição de notificações inválida.")
    if (not endpoint.startswith("https://") or len(endpoint) > 2048
            or not p256dh or len(p256dh) > 256
            or not auth or len(auth) > 256):
        raise web.HTTPBadRequest(text="Dados da inscrição de notificações inválidos.")
    guild_id = fw._guild_id()
    account_id = int(user.get("id") or 0)
    if not account_id:
        raise web.HTTPUnauthorized(text="Entre novamente na sua conta FRS.")
    _ensure_community_push_schema()
    with db.transaction() as conn:
        conn.execute(
            """INSERT INTO community_push_subscriptions
               (guild_id,account_id,endpoint,p256dh,auth) VALUES(?,?,?,?,?)
               ON CONFLICT(guild_id,account_id,endpoint) DO UPDATE SET
               p256dh=excluded.p256dh,auth=excluded.auth,updated_at=CURRENT_TIMESTAMP""",
            (guild_id, account_id, endpoint, p256dh, auth),
        )
    return web.json_response({"saved": True}, status=201, headers={"Cache-Control": "no-store"})


async def community_push_unsubscribe(request: web.Request) -> web.Response:
    user = await _identity(request)
    import frs_web as fw
    fw._check_same_origin(request)
    try:
        data = await request.json()
        endpoint = str(data.get("endpoint") or "").strip()
    except (ValueError, TypeError, AttributeError):
        raise web.HTTPBadRequest(text="Inscrição de notificações inválida.")
    if not endpoint or len(endpoint) > 2048:
        raise web.HTTPBadRequest(text="Inscrição de notificações inválida.")
    _ensure_community_push_schema()
    with db.transaction() as conn:
        conn.execute(
            "DELETE FROM community_push_subscriptions WHERE guild_id=? AND account_id=? AND endpoint=?",
            (fw._guild_id(), int(user.get("id") or 0), endpoint),
        )
    return web.json_response({"removed": True}, headers={"Cache-Control": "no-store"})


async def _notify_community_subscribers(
    guild_id: int, sender_id: int, author_name: str, body: str, message_id: int,
) -> None:
    public_key = os.getenv("FRS_VAPID_PUBLIC_KEY", "").strip()
    private_key = os.getenv("FRS_VAPID_PRIVATE_KEY", "").strip()
    if not public_key or not private_key:
        return
    _ensure_community_push_schema()
    with db.connect() as conn:
        rows = conn.execute(
            """SELECT id,endpoint,p256dh,auth FROM community_push_subscriptions
               WHERE guild_id=? AND account_id<>? ORDER BY id DESC LIMIT 500""",
            (guild_id, sender_id),
        ).fetchall()
    if not rows:
        return
    from pywebpush import WebPushException, webpush
    preview = " ".join(str(body).split())
    if len(preview) > 110:
        preview = preview[:107].rstrip() + "..."
    payload = json.dumps({
        "title": "Nova mensagem em #geral",
        "body": f"{author_name}: {preview}",
        "message_id": int(message_id),
        "url": "/comunidade",
    }, ensure_ascii=False)
    subject = os.getenv("FRS_VAPID_SUBJECT", "https://frs-official.up.railway.app/").strip()

    async def send_one(row) -> None:
        try:
            await asyncio.to_thread(
                webpush,
                subscription_info={
                    "endpoint": str(row["endpoint"]),
                    "keys": {"p256dh": str(row["p256dh"]), "auth": str(row["auth"])},
                },
                data=payload,
                vapid_private_key=private_key,
                vapid_claims={"sub": subject},
                ttl=120,
                timeout=8,
            )
        except WebPushException as exc:
            status = getattr(getattr(exc, "response", None), "status_code", None)
            if status in {404, 410}:
                with db.transaction() as conn:
                    conn.execute("DELETE FROM community_push_subscriptions WHERE id=?", (int(row["id"]),))
            else:
                logging.getLogger("frs.community").debug("Push FRS não entregue (status=%s).", status)
        except Exception:
            logging.getLogger("frs.community").debug("Push FRS não entregue por falha do provedor.", exc_info=True)

    await asyncio.gather(*(send_one(row) for row in rows), return_exceptions=True)


async def community_send_message(request: web.Request) -> web.Response:
    user = await _identity(request)
    import frs_web as fw
    fw._check_same_origin(request)
    try:
        data = await request.json()
        raw = str(data.get("body", ""))
        body = "\n".join(" ".join(line.split()) for line in raw.splitlines()).strip()
    except (ValueError, TypeError, AttributeError):
        raise web.HTTPBadRequest(text="Mensagem inválida.")
    if not body or len(body) > 1000:
        raise web.HTTPBadRequest(text="A mensagem deve ter entre 1 e 1000 caracteres.")
    actor_id = int(user.get("id") or 0)
    if actor_id == 0:
        raise web.HTTPUnauthorized(text="Entre novamente na sua conta FRS.")
    author_name = " ".join(str(
        user.get("display_name") or user.get("global_name") or user.get("username") or "Membro FRS"
    ).split())[:48] or "Membro FRS"
    guild_id = fw._guild_id()
    with db.transaction() as conn:
        recent = int(conn.execute(
            """SELECT COUNT(*) FROM community_messages
               WHERE guild_id=? AND sender_id=?
                 AND created_at >= datetime('now','-60 seconds')""",
            (guild_id, actor_id),
        ).fetchone()[0])
        if recent >= 8:
            raise web.HTTPTooManyRequests(text="Limite de mensagens atingido. Aguarde um minuto.")
        cur = conn.execute(
            """INSERT INTO community_messages(guild_id,sender_id,author_name,body)
               VALUES(?,?,?,?)""",
            (guild_id, actor_id, author_name, body),
        )
        message_id = int(cur.lastrowid)
        created_at = conn.execute(
            "SELECT created_at FROM community_messages WHERE id=?",
            (message_id,),
        ).fetchone()["created_at"]
    await _notify_community_subscribers(guild_id, actor_id, author_name, body, message_id)
    return web.json_response(
        {"id": message_id, "author_name": author_name, "body": body, "created_at": created_at},
        status=201,
        headers={"Cache-Control": "no-store"},
    )


async def club_announcement(request: web.Request) -> web.Response:
    user, guild_id, club_id, membership = await _club_context(request)
    import frs_web as fw
    fw._check_same_origin(request)
    if membership["role"] not in {"president", "manager"}:
        raise web.HTTPForbidden(text="Somente a presidência e os gestores podem publicar avisos.")
    try:
        data = await request.json()
        title = " ".join(str(data.get("title", "")).split())
        body = str(data.get("body", "")).strip()
    except (ValueError, TypeError, AttributeError):
        raise web.HTTPBadRequest(text="Aviso inválido.")
    if not title or len(title) > 100 or not body or len(body) > 3000:
        raise web.HTTPBadRequest(text="Título (até 100) e conteúdo (até 3000) são obrigatórios.")
    with db.transaction() as conn:
        cur = conn.execute(
            "INSERT INTO club_announcements(guild_id,club_id,author_id,title,body) VALUES(?,?,?,?,?)",
            (guild_id, club_id, int(user["id"]), title, body),
        )
    return web.json_response({"id": cur.lastrowid}, status=201)


async def club_add_member(request: web.Request) -> web.Response:
    user, guild_id, club_id, membership = await _club_context(request)
    import frs_web as fw
    fw._check_same_origin(request)
    if membership["role"] not in {"president", "manager"}:
        raise web.HTTPForbidden(text="Somente a presidência e os gestores podem adicionar jogadores.")
    try:
        data = await request.json()
        account_id = int(data.get("account_id")) if data.get("account_id") not in (None, "") else None
        username = str(data.get("username", "")).strip()
        discord_id = int(data.get("discord_id")) if data.get("discord_id") not in (None, "") else None
    except (ValueError, TypeError, AttributeError):
        raise web.HTTPBadRequest(text="Informe o usuário FRS ou um ID Discord.")
    choices = sum([account_id is not None, bool(username), discord_id is not None])
    if choices != 1:
        raise web.HTTPBadRequest(text="Selecione somente um usuário FRS, conta FRS ou Discord.")
    if username:
        with db.connect() as conn:
            account = conn.execute(
                "SELECT id FROM frs_site_accounts WHERE guild_id=? AND username_key=? AND status='active'",
                (guild_id, username.casefold()),
            ).fetchone()
        if not account:
            raise web.HTTPNotFound(text="Usuário FRS ativo não encontrado.")
        account_id = int(account["id"])
    if account_id is not None:
        with db.connect() as conn:
            account = conn.execute(
                "SELECT id FROM frs_site_accounts WHERE id=? AND guild_id=? AND status='active'",
                (account_id, guild_id),
            ).fetchone()
        if not account:
            raise web.HTTPNotFound(text="Conta FRS ativa não encontrada.")
        discord_id = -account_id
    else:
        bot_token = __import__("os").getenv("DISCORD_TOKEN", "").strip()
        if not bot_token:
            raise web.HTTPServiceUnavailable(text="Integração Discord indisponível para validar este membro.")
        timeout = aiohttp.ClientTimeout(total=10)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(
                f"https://discord.com/api/v10/guilds/{guild_id}/members/{discord_id}",
                headers={"Authorization": f"Bot {bot_token}"},
            ) as response:
                if response.status != 200:
                    raise web.HTTPBadRequest(text="Esse usuário não foi encontrado no servidor oficial da FRS.")
    with db.transaction() as conn:
        conn.execute(
            """INSERT INTO club_members(guild_id,club_id,discord_id,role,status,added_by)
               VALUES(?,?,?,'player','active',?)
               ON CONFLICT(guild_id,club_id,discord_id) DO UPDATE SET status='active',role='player'""",
            (guild_id, club_id, discord_id, int(user["id"])),
        )
    return web.json_response({"added": True, "discord_id": str(discord_id)}, status=201)


async def club_remove_member(request: web.Request) -> web.Response:
    user, guild_id, club_id, membership = await _club_context(request)
    import frs_web as fw
    fw._check_same_origin(request)
    if membership["role"] not in {"president", "manager"}:
        raise web.HTTPForbidden(text="Somente a presidência e os gestores podem remover jogadores.")
    try:
        discord_id = int(request.match_info["discord_id"])
    except (ValueError, TypeError):
        raise web.HTTPBadRequest(text="Discord ID inválido.")
    if discord_id == int(user["id"]):
        raise web.HTTPConflict(text="Use a transferência de presidência para sair como responsável.")
    with db.transaction() as conn:
        cur = conn.execute(
            """UPDATE club_members SET status='removed'
               WHERE guild_id=? AND club_id=? AND discord_id=? AND role='player'""",
            (guild_id, club_id, discord_id),
        )
        if cur.rowcount != 1:
            raise web.HTTPNotFound(text="Jogador não encontrado ou é responsável do clube.")
    return web.json_response({"removed": True})


async def admin_set_club_manager(request: web.Request) -> web.Response:
    import frs_web as fw
    user, _ = await fw._discord_member(request)
    fw._check_same_origin(request)
    try:
        club_id = int(request.match_info["club_id"])
        data = await request.json()
        account_id = int(data.get("account_id")) if data.get("account_id") not in (None, "") else None
        username = str(data.get("username", "")).strip()
        discord_id = int(data.get("discord_id")) if data.get("discord_id") not in (None, "") else None
        role = str(data.get("role", "manager")).lower()
    except (ValueError, TypeError, AttributeError):
        raise web.HTTPBadRequest(text="Informe um usuário FRS ou Discord válido.")
    if role not in {"president", "manager"}:
        raise web.HTTPBadRequest(text="Cargo deve ser president ou manager.")
    if sum([account_id is not None, bool(username), discord_id is not None]) != 1:
        raise web.HTTPBadRequest(text="Selecione somente um usuário FRS, conta FRS ou Discord.")
    guild_id = fw._guild_id()
    with db.connect() as conn:
        exists = conn.execute("SELECT id FROM clubs WHERE id=? AND guild_id=? AND status='approved'",
                              (club_id, guild_id)).fetchone()
        if username:
            account = conn.execute(
                "SELECT id FROM frs_site_accounts WHERE guild_id=? AND username_key=? AND status='active'",
                (guild_id, username.casefold()),
            ).fetchone()
            account_id = int(account["id"]) if account else None
        else:
            account = None
        if account_id is not None and not account_id:
            account = None
        if account_id is not None and account is None:
            account = conn.execute(
                "SELECT id FROM frs_site_accounts WHERE id=? AND guild_id=? AND status='active'",
                (account_id, guild_id),
            ).fetchone()
    if not exists:
        raise web.HTTPNotFound(text="Clube aprovado não encontrado.")
    if username or account_id is not None:
        if not account:
            raise web.HTTPNotFound(text="Conta FRS ativa não encontrada.")
        identity_id = -int(account_id)
        identity_label = f"site_account={account_id}"
    else:
        bot_token = __import__("os").getenv("DISCORD_TOKEN", "").strip()
        if not bot_token:
            raise web.HTTPServiceUnavailable(text="Integração Discord indisponível para validar este membro.")
        timeout = aiohttp.ClientTimeout(total=10)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(
                f"https://discord.com/api/v10/guilds/{guild_id}/members/{discord_id}",
                headers={"Authorization": f"Bot {bot_token}"},
            ) as response:
                if response.status != 200:
                    raise web.HTTPBadRequest(text="Esse Discord não está no servidor oficial.")
        identity_id = discord_id
        identity_label = f"discord={discord_id}"
    with db.transaction() as conn:
        conn.execute(
            """INSERT INTO club_members(guild_id,club_id,discord_id,role,status,added_by)
               VALUES(?,?,?,?, 'active',?)
               ON CONFLICT(guild_id,club_id,discord_id) DO UPDATE SET role=excluded.role,status='active'""",
            (guild_id, club_id, identity_id, role, int(user["id"])),
        )
        db.audit(conn, guild_id, int(user["id"]), "web.club.manager_assigned",
                 "club", club_id, f"{identity_label};role={role}")
    return web.json_response({"assigned": True, "club_id": club_id,
                              "account_id": account_id,
                              "username": username or None,
                              "discord_id": str(discord_id) if discord_id is not None else None,
                              "role": role})
