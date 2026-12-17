from __future__ import annotations

import asyncio
import os
import time
from typing import Any
from urllib.parse import urlparse

import frs_database as db

GITHUB_REPOSITORIES = {
    "ghousting1234-sketch/.kh",
    "ghousting1234-sketch/codenexus-discord-bot",
}
RAILWAY_ALLOWED_HOSTS = {"backboard.railway.app", "backboard.railway.com"}


class IntegrationError(ValueError):
    pass


def ensure_schema() -> None:
    with db.connect() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS myx_integration_checks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER NOT NULL,
                owner_id INTEGER NOT NULL,
                provider TEXT NOT NULL,
                target TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL,
                detail TEXT NOT NULL DEFAULT '',
                duration_ms INTEGER,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            CREATE INDEX IF NOT EXISTS idx_myx_integration_checks_owner
                ON myx_integration_checks(guild_id,owner_id,created_at DESC);
            CREATE INDEX IF NOT EXISTS idx_myx_integration_checks_provider
                ON myx_integration_checks(guild_id,owner_id,provider,created_at DESC);
            """
        )


def _github_token() -> str:
    return os.getenv("MYX_GITHUB_TOKEN", "").strip()


def _railway_token() -> str:
    return os.getenv("MYX_RAILWAY_API_TOKEN", "").strip()


def _railway_url() -> str:
    value = os.getenv("MYX_RAILWAY_API_URL", "").strip()
    if not value:
        return ""
    parsed = urlparse(value)
    if parsed.scheme != "https" or parsed.hostname not in RAILWAY_ALLOWED_HOSTS:
        return ""
    return value


def connector_status() -> list[dict[str, Any]]:
    github_token = _github_token()
    railway_token = _railway_token()
    railway_url = _railway_url()
    return [
        {
            "id": "github",
            "name": "GitHub",
            "description": "Leitura de metadados dos repositórios MYSTRIX autorizados.",
            "credential_configured": bool(github_token),
            "remote_validation": "not_checked",
            "mode": "read_only",
            "capabilities": ["repository_metadata"],
            "write_operations": False,
        },
        {
            "id": "railway",
            "name": "Railway",
            "description": "Validação de identidade da conta por consulta GraphQL somente leitura.",
            "credential_configured": bool(railway_token),
            "endpoint_configured": bool(railway_url),
            "remote_validation": "not_checked",
            "mode": "read_only",
            "capabilities": ["account_identity_check"],
            "write_operations": False,
        },
    ]


def _record(
    guild_id: int,
    owner_id: int,
    provider: str,
    target: str,
    status: str,
    detail: str,
    duration_ms: int,
) -> None:
    with db.transaction() as conn:
        conn.execute(
            """
            INSERT INTO myx_integration_checks(
                guild_id,owner_id,provider,target,status,detail,duration_ms
            ) VALUES(?,?,?,?,?,?,?)
            """,
            (
                int(guild_id), int(owner_id), provider, target[:160], status,
                detail[:240], max(0, int(duration_ms)),
            ),
        )


def list_checks(guild_id: int, owner_id: int, limit: int = 20) -> list[dict[str, Any]]:
    bounded = max(1, min(50, int(limit)))
    with db.connect() as conn:
        rows = conn.execute(
            """
            SELECT id,provider,target,status,detail,duration_ms,created_at
            FROM myx_integration_checks
            WHERE guild_id=? AND owner_id=?
            ORDER BY id DESC LIMIT ?
            """,
            (int(guild_id), int(owner_id), bounded),
        ).fetchall()
    return [dict(row) for row in rows]


def is_allowed_github_repository(repository: str) -> bool:
    return str(repository or "").strip().casefold() in {
        item.casefold() for item in GITHUB_REPOSITORIES
    }


async def check_github(
    guild_id: int,
    owner_id: int,
    repository: str,
) -> dict[str, Any]:
    target = str(repository or "").strip()
    if not is_allowed_github_repository(target):
        raise IntegrationError("Este repositório não está na lista permitida do MYX.")
    import aiohttp

    token = _github_token()
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "MYX-Command-Studio",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    started = time.monotonic()
    try:
        timeout = aiohttp.ClientTimeout(total=12)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(
                f"https://api.github.com/repos/{target}",
                headers=headers,
            ) as response:
                body = await response.json(content_type=None)
                duration = int((time.monotonic() - started) * 1000)
                if response.status == 200 and isinstance(body, dict):
                    result = {
                        "provider": "github",
                        "status": "reachable",
                        "target": target,
                        "repository": str(body.get("full_name") or target)[:120],
                        "private": bool(body.get("private")),
                        "default_branch": str(body.get("default_branch") or "")[:80],
                        "updated_at": str(body.get("updated_at") or "")[:40],
                        "authenticated": bool(token),
                        "mode": "read_only",
                        "write_operations": False,
                        "duration_ms": duration,
                    }
                    _record(guild_id, owner_id, "github", target, "reachable",
                            "Metadados do repositório consultados por GET.", duration)
                    return result
                states = {
                    401: ("authentication_failed", "O GitHub recusou a credencial configurada."),
                    403: ("access_limited", "O GitHub recusou ou limitou a consulta."),
                    404: ("not_found", "Repositório não encontrado ou não visível para esta credencial."),
                }
                status, detail = states.get(
                    response.status,
                    ("remote_error", f"GitHub respondeu HTTP {response.status}."),
                )
    except (aiohttp.ClientError, asyncio.TimeoutError, ValueError, TypeError) as exc:
        duration = int((time.monotonic() - started) * 1000)
        status, detail = "unavailable", f"Falha de conexão ({type(exc).__name__})."
    _record(guild_id, owner_id, "github", target, status, detail, duration)
    return {
        "provider": "github",
        "status": status,
        "target": target,
        "detail": detail,
        "authenticated": bool(token),
        "mode": "read_only",
        "write_operations": False,
        "duration_ms": duration,
    }


async def check_railway(guild_id: int, owner_id: int) -> dict[str, Any]:
    token = _railway_token()
    endpoint = _railway_url()
    if not token:
        return {
            "provider": "railway",
            "status": "credential_missing",
            "detail": "Configure MYX_RAILWAY_API_TOKEN como variável secreta no servidor.",
            "mode": "read_only",
            "write_operations": False,
        }
    if not endpoint:
        return {
            "provider": "railway",
            "status": "endpoint_not_configured",
            "detail": "Configure MYX_RAILWAY_API_URL com um endpoint HTTPS Railway permitido.",
            "mode": "read_only",
            "write_operations": False,
        }
    import aiohttp

    query = "query MyxRailwayIdentity { me { id } }"
    started = time.monotonic()
    try:
        timeout = aiohttp.ClientTimeout(total=12)
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(
                endpoint,
                headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                json={"query": query},
            ) as response:
                body = await response.json(content_type=None)
                duration = int((time.monotonic() - started) * 1000)
                data = body.get("data") if isinstance(body, dict) else None
                me = data.get("me") if isinstance(data, dict) else None
                if response.status == 200 and isinstance(me, dict) and me.get("id"):
                    status = "validated"
                    detail = "Identidade Railway validada por consulta GraphQL somente leitura."
                elif response.status in {401, 403}:
                    status = "authentication_failed"
                    detail = "A Railway recusou a credencial ou o escopo de leitura."
                else:
                    status = "remote_error"
                    detail = f"A validação Railway não foi concluída (HTTP {response.status})."
    except (aiohttp.ClientError, asyncio.TimeoutError, ValueError, TypeError) as exc:
        duration = int((time.monotonic() - started) * 1000)
        status = "unavailable"
        detail = f"Falha de conexão ({type(exc).__name__})."
    _record(guild_id, owner_id, "railway", "account-identity", status, detail, duration)
    return {
        "provider": "railway",
        "status": status,
        "detail": detail,
        "mode": "read_only",
        "write_operations": False,
        "duration_ms": duration,
    }


def check_provider_allowed(provider: str) -> str:
    key = str(provider or "").strip().casefold()
    if key not in {"github", "railway"}:
        raise IntegrationError("Conector não suportado.")
    return key
