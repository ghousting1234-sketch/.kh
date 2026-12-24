from __future__ import annotations

import asyncio
import ipaddress
import base64
import binascii
import hashlib
import io
import json
import zipfile
from pathlib import PurePosixPath
import hmac
import logging
import os
import secrets
import sqlite3
import time
from contextlib import asynccontextmanager, contextmanager
from dataclasses import asdict, replace
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlsplit

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response, status
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, field_validator

from app.neural import (
    ContextBuilder,
    ModelBusyError,
    ModelResponseError,
    ModelTimeoutError,
    ModelUnavailableError,
    NeuralCore,
    OllamaProvider,
    OpenAICompatibleProvider,
    ReasoningEngine,
)
from app.neural.config import NeuralSettings
from app.startup_state import read_model_setup_status, read_vision_setup_status

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
log = logging.getLogger("jarvis.core")

DATA_DIR = Path(os.getenv("JARVIS_DATA_DIR", "/data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA_DIR / "jarvis-core.sqlite3"
MASTER_KEY_PATH = DATA_DIR / "master.key"
PAIRING_CODE_PATH = DATA_DIR / "pairing.code"
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://127.0.0.1:11434").rstrip("/")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")
OLLAMA_VISION_MODEL = os.getenv("OLLAMA_VISION_MODEL", "").strip()
VISION_MODEL_KEEP_ALIVE = os.getenv("JARVIS_VISION_KEEP_ALIVE", "0").strip() or "0"
SCREEN_FRAME_TTL_SECONDS = 12.0
SCREEN_FRAME_MAX_BASE64_CHARS = 500_000
SCREEN_FRAMES: dict[str, tuple[str, float]] = {}
MAX_HISTORY = int(os.getenv("JARVIS_MAX_HISTORY", "40"))
MAX_DEVICES = int(os.getenv("JARVIS_MAX_DEVICES", "4"))
MAX_KEYS_PER_DEVICE = int(os.getenv("JARVIS_MAX_KEYS_PER_DEVICE", "5"))
MAX_DEVICE_REQUESTS_PER_MINUTE = int(os.getenv("JARVIS_MAX_DEVICE_REQUESTS_PER_MINUTE", "120"))


def load_or_create_secret(path: Path, nbytes: int) -> bytes:
    if path.exists():
        raw = path.read_bytes()
        if len(raw) != nbytes:
            raise RuntimeError(f"Invalid secret file: {path.name}")
        return raw
    raw = secrets.token_bytes(nbytes)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return raw


MASTER_KEY = load_or_create_secret(MASTER_KEY_PATH, 32)
if PAIRING_CODE_PATH.exists():
    PAIRING_CODE = PAIRING_CODE_PATH.read_text(encoding="utf-8").strip()
else:
    # Keep the one-time code in a private 0600 file; never print enrollment secrets in logs.
    PAIRING_CODE = os.getenv("JARVIS_PAIRING_CODE", "").strip() or secrets.token_urlsafe(9)
    PAIRING_CODE_PATH.write_text(PAIRING_CODE, encoding="utf-8")
    os.chmod(PAIRING_CODE_PATH, 0o600)

CIPHER = AESGCM(MASTER_KEY)
BEARER = HTTPBearer(auto_error=False)


class PairRequest(BaseModel):
    pairing_code: str = Field(min_length=6, max_length=100)
    device_id: str = Field(min_length=8, max_length=100)


class ChatRequest(BaseModel):
    device_id: str = Field(min_length=8, max_length=100)
    message: str = Field(min_length=1, max_length=12000)
    include_screen: bool = False


class ScreenFrameRequest(BaseModel):
    device_id: str = Field(min_length=8, max_length=100)
    image_base64: str = Field(min_length=32, max_length=SCREEN_FRAME_MAX_BASE64_CHARS)


class ScreenStopRequest(BaseModel):
    device_id: str = Field(min_length=8, max_length=100)


class RememberRequest(BaseModel):
    content: str = Field(min_length=1, max_length=6000)
    tag: str = Field(default="general", max_length=40)


class CreateKeyRequest(BaseModel):
    label: str = Field(default="JARVIS device key", min_length=1, max_length=64)


class ReasoningPlanRequest(BaseModel):
    goal: str = Field(min_length=4, max_length=6000)
    constraints: list[str] = Field(default_factory=list, max_length=8)

    @field_validator("constraints")
    @classmethod
    def validate_constraints(cls, values: list[str]) -> list[str]:
        cleaned = [value.strip() for value in values]
        if any(not value or len(value) > 500 for value in cleaned):
            raise ValueError("Cada restrição deve ter entre 1 e 500 caracteres.")
        if sum(map(len, cleaned)) > 3000:
            raise ValueError("O total das restrições não pode ultrapassar 3.000 caracteres.")
        return cleaned


class ArchiveFile(BaseModel):
    path: str = Field(min_length=1, max_length=160)
    content: str = Field(max_length=262144)


class ArchiveRequest(BaseModel):
    files: list[ArchiveFile] = Field(min_length=1, max_length=20)


class ControlSettingsRequest(BaseModel):
    temperature: float | None = Field(default=None, ge=0.0, le=1.2)
    context_window: int | None = Field(default=None, ge=512, le=8192)
    max_history_messages: int | None = Field(default=None, ge=0, le=32)
    max_history_chars: int | None = Field(default=None, ge=0, le=32000)
    max_memory_chars: int | None = Field(default=None, ge=0, le=8000)
    fast_timeout_seconds: float | None = Field(default=None, ge=5, le=120)
    deep_timeout_seconds: float | None = Field(default=None, ge=30, le=300)
    fast_queue_timeout_seconds: float | None = Field(default=None, ge=1, le=30)
    deep_queue_timeout_seconds: float | None = Field(default=None, ge=1, le=60)
    max_pending_requests: int | None = Field(default=None, ge=0, le=4)
    fast_max_tokens: int | None = Field(default=None, ge=32, le=512)
    deep_max_tokens: int | None = Field(default=None, ge=128, le=2048)
    fast_context_window: int | None = Field(default=None, ge=512, le=4096)
    deep_character_threshold: int | None = Field(default=None, ge=100, le=1000)
    deep_word_threshold: int | None = Field(default=None, ge=10, le=200)


class ControlProviderRequest(BaseModel):
    provider: Literal["ollama", "openai_compatible"] = "ollama"
    base_url: str = Field(default="", max_length=500)
    model: str = Field(min_length=1, max_length=160)
    api_key: str = Field(default="", max_length=4096)
    vision_enabled: bool = False
    vision_model: str = Field(default="", max_length=160)

    @field_validator("model", "vision_model")
    @classmethod
    def clean_model_name(cls, value: str) -> str:
        return value.strip()


class TurboRouterConnectRequest(BaseModel):
    api_key: str = Field(max_length=4096)
    model_family: Literal["fable", "opus"] = "fable"


class TurboRouterModelRequest(BaseModel):
    model_family: Literal["fable", "opus"]


@contextmanager
def db():
    con = sqlite3.connect(DB_PATH, timeout=20)
    con.row_factory = sqlite3.Row
    try:
        yield con
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()


def init_db() -> None:
    with db() as con:
        con.execute("PRAGMA journal_mode=WAL")
        con.execute("""CREATE TABLE IF NOT EXISTS devices (
            device_id TEXT PRIMARY KEY,
            token_hash TEXT NOT NULL,
            created_at INTEGER NOT NULL,
            last_seen INTEGER NOT NULL
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id TEXT NOT NULL,
            role TEXT NOT NULL,
            encrypted_body BLOB NOT NULL,
            created_at INTEGER NOT NULL
        )""")
        con.execute("CREATE INDEX IF NOT EXISTS ix_messages_device_created ON messages(device_id, created_at DESC)")
        con.execute("""CREATE TABLE IF NOT EXISTS memories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id TEXT NOT NULL,
            tag TEXT NOT NULL,
            encrypted_body BLOB NOT NULL,
            created_at INTEGER NOT NULL
        )""")
        con.execute("CREATE INDEX IF NOT EXISTS ix_memories_device_created ON memories(device_id, created_at DESC)")
        con.execute("""CREATE TABLE IF NOT EXISTS device_keys (
            key_id TEXT PRIMARY KEY,
            device_id TEXT NOT NULL,
            token_hash TEXT NOT NULL UNIQUE,
            token_prefix TEXT NOT NULL,
            label TEXT NOT NULL,
            created_at INTEGER NOT NULL,
            last_used INTEGER NOT NULL,
            revoked_at INTEGER
        )""")
        con.execute("CREATE INDEX IF NOT EXISTS ix_device_keys_device ON device_keys(device_id, created_at DESC)")
        con.execute("""CREATE TABLE IF NOT EXISTS rate_limits (
            scope_key TEXT PRIMARY KEY,
            window_started_at INTEGER NOT NULL,
            attempts INTEGER NOT NULL
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS audit_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            device_id TEXT,
            event TEXT NOT NULL,
            created_at INTEGER NOT NULL,
            metadata TEXT NOT NULL DEFAULT '{}'
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS control_config (
            config_key TEXT PRIMARY KEY,
            encrypted_value BLOB NOT NULL,
            updated_at INTEGER NOT NULL
        )""")
        # One-time migration preserves already-paired devices while making their keys revocable.
        legacy_devices = con.execute("SELECT device_id, token_hash, created_at, last_seen FROM devices").fetchall()
        for row in legacy_devices:
            exists = con.execute("SELECT 1 FROM device_keys WHERE token_hash=?", (row["token_hash"],)).fetchone()
            if exists is None:
                key_id = "legacy_" + hashlib.sha256(row["token_hash"].encode("utf-8")).hexdigest()[:16]
                con.execute(
                    "INSERT OR IGNORE INTO device_keys(key_id, device_id, token_hash, token_prefix, label, created_at, last_used, revoked_at) VALUES(?,?,?,?,?,?,?,NULL)",
                    (key_id, row["device_id"], row["token_hash"], "legacy", "Migrated device key", row["created_at"], row["last_seen"]),
                )


def encrypt_text(value: str) -> bytes:
    nonce = secrets.token_bytes(12)
    return nonce + CIPHER.encrypt(nonce, value.encode("utf-8"), b"jarvis-core-v1")


def decrypt_text(value: bytes) -> str:
    return CIPHER.decrypt(value[:12], value[12:], b"jarvis-core-v1").decode("utf-8")


def save_control_config(key: str, value: dict[str, Any]) -> None:
    if key not in {"settings", "provider"}:
        raise ValueError("Unsupported control configuration key")
    encrypted = encrypt_text(json.dumps(value, ensure_ascii=False, separators=(",", ":")))
    with db() as con:
        con.execute(
            "INSERT INTO control_config(config_key, encrypted_value, updated_at) VALUES(?,?,?) "
            "ON CONFLICT(config_key) DO UPDATE SET encrypted_value=excluded.encrypted_value, updated_at=excluded.updated_at",
            (key, encrypted, int(time.time())),
        )


def read_control_config(key: str) -> dict[str, Any] | None:
    if key not in {"settings", "provider"}:
        return None
    with db() as con:
        row = con.execute("SELECT encrypted_value FROM control_config WHERE config_key=?", (key,)).fetchone()
    if row is None:
        return None
    try:
        value = json.loads(decrypt_text(row["encrypted_value"]))
    except (ValueError, TypeError, KeyError):
        log.exception("Could not decrypt control configuration '%s'", key)
        return None
    return value if isinstance(value, dict) else None


def token_digest(token: str) -> str:
    # The server-generated master API key signs device tokens; it never ships inside the APK.
    return hmac.new(MASTER_KEY, token.encode("utf-8"), hashlib.sha256).hexdigest()


def _rate_scope_hash(scope: str) -> str:
    return hmac.new(MASTER_KEY, ("rate:" + scope).encode("utf-8"), hashlib.sha256).hexdigest()


def enforce_rate_limit(scope: str, limit: int, window_seconds: int, message: str) -> None:
    """Persist a fixed-window limiter in SQLite so process restarts do not reset it."""
    now = int(time.time())
    key = _rate_scope_hash(scope)
    with db() as con:
        con.execute("BEGIN IMMEDIATE")
        row = con.execute("SELECT window_started_at, attempts FROM rate_limits WHERE scope_key=?", (key,)).fetchone()
        if row is None or now - row["window_started_at"] >= window_seconds:
            con.execute(
                "INSERT INTO rate_limits(scope_key, window_started_at, attempts) VALUES(?,?,1) "
                "ON CONFLICT(scope_key) DO UPDATE SET window_started_at=excluded.window_started_at, attempts=1",
                (key, now),
            )
            return
        if row["attempts"] >= limit:
            raise HTTPException(status_code=429, detail=message)
        con.execute("UPDATE rate_limits SET attempts=attempts+1 WHERE scope_key=?", (key,))


def issue_device_key(con: sqlite3.Connection, device_id: str, label: str) -> tuple[str, str]:
    token = secrets.token_urlsafe(40)
    key_id = secrets.token_urlsafe(12)
    now = int(time.time())
    con.execute(
        "INSERT INTO device_keys(key_id, device_id, token_hash, token_prefix, label, created_at, last_used, revoked_at) VALUES(?,?,?,?,?,?,?,NULL)",
        (key_id, device_id, token_digest(token), token[:8], label.strip() or "JARVIS device key", now, now),
    )
    return key_id, token


def audit_event(con: sqlite3.Connection, device_id: str | None, event: str, metadata: dict[str, Any] | None = None) -> None:
    import json
    con.execute(
        "INSERT INTO audit_events(device_id, event, created_at, metadata) VALUES(?,?,?,?)",
        (device_id, event, int(time.time()), json.dumps(metadata or {}, ensure_ascii=False, separators=(",", ":"))),
    )


def get_device(
    credentials: HTTPAuthorizationCredentials | None = Depends(BEARER),
    x_device_id: str | None = Header(default=None, alias="X-Device-ID"),
) -> str:
    if credentials is None or not x_device_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Dispositivo não vinculado ao Núcleo JARVIS.")
    candidate = token_digest(credentials.credentials)
    with db() as con:
        row = con.execute(
            "SELECT key_id FROM device_keys WHERE device_id=? AND token_hash=? AND revoked_at IS NULL",
            (x_device_id, candidate),
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token de dispositivo inválido ou revogado.")
        now = int(time.time())
        con.execute("UPDATE devices SET last_seen=? WHERE device_id=?", (now, x_device_id))
        con.execute("UPDATE device_keys SET last_used=? WHERE key_id=?", (now, row["key_id"]))
    enforce_rate_limit(
        "device:" + x_device_id,
        MAX_DEVICE_REQUESTS_PER_MINUTE,
        60,
        "Muitas solicitações deste dispositivo. Aguarde um minuto.",
    )
    return x_device_id


def enforce_pair_rate_limit(ip: str) -> None:
    enforce_rate_limit("pair-ip:" + ip, 6, 600, "Muitas tentativas de pareamento. Tente novamente mais tarde.")


def recent_messages(device_id: str, limit: int = MAX_HISTORY) -> list[dict[str, str]]:
    with db() as con:
        rows = con.execute(
            "SELECT role, encrypted_body FROM messages WHERE device_id=? ORDER BY id DESC LIMIT ?",
            (device_id, max(1, min(limit, 100))),
        ).fetchall()
    result: list[dict[str, str]] = []
    for row in reversed(rows):
        try:
            result.append({"role": row["role"], "content": decrypt_text(row["encrypted_body"])})
        except Exception:
            log.exception("Could not decrypt one stored message")
    return result


def relevant_memories(device_id: str, user_text: str, limit: int = 8) -> list[str]:
    terms = {term.lower().strip(".,!?;:()[]{}\"'") for term in user_text.split() if len(term) >= 4}
    if not terms:
        return []
    with db() as con:
        rows = con.execute(
            "SELECT encrypted_body FROM memories WHERE device_id=? ORDER BY id DESC LIMIT 300",
            (device_id,),
        ).fetchall()
        chat_rows = con.execute(
            "SELECT encrypted_body FROM messages WHERE device_id=? AND role='user' ORDER BY id DESC LIMIT 200",
            (device_id,),
        ).fetchall()
    ranked: list[tuple[int, str]] = []
    for row in list(rows) + list(chat_rows):
        try:
            body = decrypt_text(row["encrypted_body"])
        except Exception:
            continue
        lowered = body.lower()
        score = sum(1 for term in terms if term in lowered)
        if score:
            ranked.append((score, body))
    ranked.sort(key=lambda item: item[0], reverse=True)
    output: list[str] = []
    seen: set[str] = set()
    for _, body in ranked:
        if body not in seen:
            seen.add(body)
            output.append(body[:1200])
        if len(output) >= limit:
            break
    return output


def save_exchange(device_id: str, user_text: str, assistant_text: str) -> None:
    now = int(time.time())
    with db() as con:
        con.execute(
            "INSERT INTO messages(device_id, role, encrypted_body, created_at) VALUES(?,?,?,?)",
            (device_id, "user", encrypt_text(user_text), now),
        )
        con.execute(
            "INSERT INTO messages(device_id, role, encrypted_body, created_at) VALUES(?,?,?,?)",
            (device_id, "assistant", encrypt_text(assistant_text), now + 1),
        )


def save_explicit_memory(device_id: str, memory: str) -> None:
    with db() as con:
        con.execute(
            "INSERT INTO memories(device_id, tag, encrypted_body, created_at) VALUES(?,?,?,?)",
            (device_id, "explicit", encrypt_text(memory), int(time.time())),
        )


NEURAL_SETTINGS = NeuralSettings.from_environment(OLLAMA_MODEL)
OLLAMA_GENERATION_LOCK = asyncio.Lock()
MODEL_PROVIDER = OllamaProvider(
    base_url=OLLAMA_URL,
    model=NEURAL_SETTINGS.model_name,
    request_timeout_seconds=NEURAL_SETTINGS.request_timeout_seconds,
    connect_timeout_seconds=NEURAL_SETTINGS.connect_timeout_seconds,
    generation_lock=OLLAMA_GENERATION_LOCK,
)
VISION_MODEL_PROVIDER = (
    OllamaProvider(
        base_url=OLLAMA_URL,
        model=OLLAMA_VISION_MODEL,
        request_timeout_seconds=NEURAL_SETTINGS.request_timeout_seconds,
        connect_timeout_seconds=NEURAL_SETTINGS.connect_timeout_seconds,
        keep_alive=VISION_MODEL_KEEP_ALIVE,
        generation_lock=OLLAMA_GENERATION_LOCK,
    )
    if OLLAMA_VISION_MODEL else None
)
NEURAL_CORE = NeuralCore(
    provider=MODEL_PROVIDER,
    context_builder=ContextBuilder(
        max_history_messages=NEURAL_SETTINGS.max_history_messages,
        max_history_chars=NEURAL_SETTINGS.max_history_chars,
        max_memory_chars=NEURAL_SETTINGS.max_memory_chars,
    ),
    history_loader=lambda device_id: recent_messages(device_id, MAX_HISTORY),
    memory_loader=lambda device_id, text: relevant_memories(device_id, text),
    exchange_saver=save_exchange,
    explicit_memory_saver=save_explicit_memory,
    settings=NEURAL_SETTINGS,
    vision_provider=VISION_MODEL_PROVIDER,
)
REASONING_ENGINE = ReasoningEngine(
    provider=MODEL_PROVIDER,
    context_builder=ContextBuilder(
        max_history_messages=NEURAL_SETTINGS.max_history_messages,
        max_history_chars=NEURAL_SETTINGS.max_history_chars,
        max_memory_chars=NEURAL_SETTINGS.max_memory_chars,
    ),
    history_loader=lambda device_id: recent_messages(device_id, MAX_HISTORY),
    memory_loader=lambda device_id, text: relevant_memories(device_id, text),
    temperature=min(0.25, NEURAL_SETTINGS.temperature),
    context_window=NEURAL_SETTINGS.context_window,
)


def jpeg_dimensions(data: bytes) -> tuple[int, int] | None:
    """Read JPEG SOF dimensions without decoding arbitrary user-provided pixel data."""
    if not data.startswith(b"\xff\xd8\xff") or not data.endswith(b"\xff\xd9"):
        return None
    sof_markers = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}
    offset = 2
    while offset < len(data) - 4:
        if data[offset] != 0xFF:
            offset += 1
            continue
        while offset < len(data) and data[offset] == 0xFF:
            offset += 1
        if offset >= len(data):
            return None
        marker = data[offset]
        offset += 1
        if marker in {0xD8, 0xD9, 0x01, *range(0xD0, 0xD8)}:
            continue
        if offset + 2 > len(data):
            return None
        segment_length = int.from_bytes(data[offset:offset + 2], "big")
        if segment_length < 2 or offset + segment_length > len(data):
            return None
        if marker in sof_markers and segment_length >= 7:
            height = int.from_bytes(data[offset + 3:offset + 5], "big")
            width = int.from_bytes(data[offset + 5:offset + 7], "big")
            return (width, height) if width > 0 and height > 0 else None
        offset += segment_length
    return None


def latest_screen_frame(device_id: str) -> str:
    frame = SCREEN_FRAMES.get(device_id)
    if frame is None:
        raise HTTPException(status_code=409, detail="Nenhum quadro recente da tela foi recebido. Mantenha o compartilhamento ativo e tente novamente.")
    image_base64, captured_at = frame
    if time.monotonic() - captured_at > SCREEN_FRAME_TTL_SECONDS:
        SCREEN_FRAMES.pop(device_id, None)
        raise HTTPException(status_code=409, detail="A captura da tela expirou. Mantenha o compartilhamento ativo e tente novamente.")
    return image_base64


async def query_model(device_id: str, user_text: str, *, screen_image: str | None = None):
    try:
        if screen_image is None:
            return await NEURAL_CORE.respond_detailed(device_id, user_text)
        return await NEURAL_CORE.respond_detailed(device_id, user_text, screen_image=screen_image)
    except ModelBusyError as exc:
        log.info("Neural Core inference queue is full: %s", exc)
        raise HTTPException(
            status_code=429,
            detail="O núcleo está ocupado com outra geração. Aguarde um instante e tente novamente.",
            headers={"Retry-After": "8"},
        ) from exc
    except ModelTimeoutError as exc:
        log.warning("Neural Core inference timed out: %s", exc)
        raise HTTPException(
            status_code=504,
            detail="A análise ultrapassou o limite de tempo deste perfil. Divida a solicitação em partes menores ou tente novamente.",
        ) from exc
    except ModelUnavailableError as exc:
        log.warning("Neural Core provider unavailable: %s", exc)
        raise HTTPException(
            status_code=503,
            detail="O motor de IA próprio está indisponível no servidor. O serviço de inferência precisa ficar pronto antes de responder.",
        ) from exc
    except ModelResponseError as exc:
        log.warning("Neural Core received an invalid model response: %s", exc)
        raise HTTPException(
            status_code=502,
            detail="O motor local retornou uma resposta inválida. Tente novamente.",
        ) from exc


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    load_runtime_control_config()
    log.info("JARVIS Core API started; model=%s; storage=%s", NEURAL_CORE.model_name, DB_PATH)
    yield


app = FastAPI(title="JARVIS GENESIS Core", version="0.7.0", lifespan=lifespan)


CONTROL_FIELDS = tuple(ControlSettingsRequest.model_fields.keys())


def _control_admin(credentials: HTTPAuthorizationCredentials | None, request: Request) -> str:
    expected = os.getenv("JARVIS_CONTROL_TOKEN", "").strip()
    if len(expected) < 32:
        raise HTTPException(status_code=503, detail="Painel ainda não configurado: defina JARVIS_CONTROL_TOKEN como segredo do serviço.")
    if credentials is None or not hmac.compare_digest(credentials.credentials.encode(), expected.encode()):
        raise HTTPException(status_code=401, detail="Credencial administrativa inválida.")
    client_ip = request.client.host if request.client else "unknown"
    enforce_rate_limit("control-admin:" + client_ip, 90, 60, "Muitas solicitações administrativas. Aguarde um minuto.")
    return "admin"


def _settings_public() -> dict[str, Any]:
    assert NEURAL_CORE.settings is not None
    return {key: getattr(NEURAL_CORE.settings, key) for key in CONTROL_FIELDS}


def _validate_provider_url(value: str) -> str:
    parsed = urlsplit(value.strip())
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise HTTPException(status_code=422, detail="O endpoint externo precisa usar HTTPS e não pode conter credenciais na URL.")
    if parsed.query or parsed.fragment or parsed.path not in {"", "/", "/v1"}:
        raise HTTPException(status_code=422, detail="Use a URL base do provedor (domínio ou domínio/v1), sem parâmetros.")
    host = parsed.hostname.rstrip(".").lower()
    if host in {"localhost", "metadata.google.internal"} or host.endswith((".localhost", ".local", ".internal", ".test")):
        raise HTTPException(status_code=422, detail="Endpoints locais ou internos não são permitidos.")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        address = None
    if address is not None and (not address.is_global):
        raise HTTPException(status_code=422, detail="Endereços IP privados, locais ou reservados não são permitidos.")
    if parsed.port not in (None, 443):
        raise HTTPException(status_code=422, detail="Por segurança, endpoints externos devem usar a porta HTTPS padrão 443.")
    return value.strip().rstrip("/")


def _make_provider(config: dict[str, Any]):
    provider_id = config.get("provider", "ollama")
    model = str(config.get("model", "")).strip()
    if not model or len(model) > 160:
        raise HTTPException(status_code=422, detail="Informe um identificador de modelo válido.")
    if provider_id == "ollama":
        return OllamaProvider(
            base_url=OLLAMA_URL,
            model=model,
            request_timeout_seconds=NEURAL_CORE.settings.request_timeout_seconds if NEURAL_CORE.settings else 300,
            connect_timeout_seconds=NEURAL_CORE.settings.connect_timeout_seconds if NEURAL_CORE.settings else 8,
            generation_lock=OLLAMA_GENERATION_LOCK,
        )
    if provider_id == "openai_compatible":
        base_url = _validate_provider_url(str(config.get("base_url", "")))
        api_key = str(config.get("api_key", "")).strip()
        if not api_key:
            raise HTTPException(status_code=422, detail="A chave de API é obrigatória para o provedor externo.")
        return OpenAICompatibleProvider(
            base_url=base_url,
            model=model,
            api_key=api_key,
            connect_timeout_seconds=NEURAL_CORE.settings.connect_timeout_seconds if NEURAL_CORE.settings else 8,
            generation_lock=OLLAMA_GENERATION_LOCK,
        )
    raise HTTPException(status_code=422, detail="Provedor não suportado.")


def _apply_settings(values: dict[str, Any], *, persist: bool) -> dict[str, Any]:
    global NEURAL_SETTINGS
    assert NEURAL_CORE.settings is not None
    allowed = {key: value for key, value in values.items() if key in CONTROL_FIELDS and value is not None}
    updated = replace(NEURAL_CORE.settings, **allowed)
    # Keep fast/deep inference and planning consumers on the same validated settings snapshot.
    NEURAL_CORE.settings = updated
    NEURAL_SETTINGS = updated
    NEURAL_CORE.context_builder = replace(
        NEURAL_CORE.context_builder,
        max_history_messages=updated.max_history_messages,
        max_history_chars=updated.max_history_chars,
        max_memory_chars=updated.max_memory_chars,
    )
    REASONING_ENGINE.temperature = min(0.25, updated.temperature)
    REASONING_ENGINE.context_window = updated.context_window
    if persist:
        save_control_config("settings", allowed)
    return _settings_public()


def _apply_provider(config: dict[str, Any], *, persist: bool) -> dict[str, Any]:
    provider_id = str(config.get("provider", "ollama"))
    model = str(config.get("model", "")).strip()
    vision_enabled = bool(config.get("vision_enabled", False))
    provider = _make_provider(config)
    vision_provider = None
    if provider_id == "ollama" and vision_enabled:
        vision_model = str(config.get("vision_model", "")).strip()
        if not vision_model:
            raise HTTPException(status_code=422, detail="Informe o modelo visual local antes de ativar a visão.")
        vision_provider = OllamaProvider(
            base_url=OLLAMA_URL,
            model=vision_model,
            request_timeout_seconds=NEURAL_CORE.settings.request_timeout_seconds if NEURAL_CORE.settings else 300,
            connect_timeout_seconds=NEURAL_CORE.settings.connect_timeout_seconds if NEURAL_CORE.settings else 8,
            keep_alive=VISION_MODEL_KEEP_ALIVE,
            generation_lock=OLLAMA_GENERATION_LOCK,
        )
    elif provider_id == "openai_compatible" and vision_enabled:
        # The selected remote model receives image_url content; actual vision capability is provider/model-dependent.
        vision_provider = provider

    NEURAL_CORE.provider = provider
    NEURAL_CORE.vision_provider = vision_provider
    REASONING_ENGINE.provider = provider
    if persist:
        # Secrets are stored only as authenticated ciphertext in the persistent volume.
        save_control_config("provider", {
            "provider": provider_id,
            "base_url": str(config.get("base_url", "")),
            "model": model,
            "api_key": str(config.get("api_key", "")),
            "vision_enabled": vision_enabled,
            "vision_model": str(config.get("vision_model", "")),
            "provider_label": str(config.get("provider_label", "")),
            "model_family": str(config.get("model_family", "")),
        })
    return _provider_public()


def _provider_public() -> dict[str, Any]:
    stored = read_control_config("provider") or {}
    if not stored:
        return {
            "provider": "ollama",
            "base_url": OLLAMA_URL,
            "model": NEURAL_CORE.model_name,
            "vision_enabled": NEURAL_CORE.vision_provider is not None,
            "vision_model": OLLAMA_VISION_MODEL,
            "api_key_configured": False,
            "provider_label": "Ollama local",
            "model_family": "",
        }
    provider_id = stored.get("provider", "ollama")
    return {
        "provider": provider_id,
        "base_url": stored.get("base_url", ""),
        "model": stored.get("model", NEURAL_CORE.model_name),
        "vision_enabled": bool(stored.get("vision_enabled", False)),
        "vision_model": stored.get("vision_model", ""),
        "api_key_configured": bool(stored.get("api_key")),
        "provider_label": stored.get("provider_label") or ("Ollama local" if provider_id == "ollama" else "Provedor externo"),
        "model_family": stored.get("model_family", ""),
    }


def load_runtime_control_config() -> None:
    try:
        saved_settings = read_control_config("settings")
        if saved_settings:
            _apply_settings(saved_settings, persist=False)
        saved_provider = read_control_config("provider")
        if saved_provider:
            _apply_provider(saved_provider, persist=False)
    except Exception:
        # Invalid saved values must never prevent the existing Core from starting.
        log.exception("Saved Control Center configuration was ignored; default Core remains active")


def _provider_candidate(payload: ControlProviderRequest) -> dict[str, Any]:
    existing = read_control_config("provider") or {}
    api_key = "" if payload.provider == "ollama" else (payload.api_key.strip() or str(existing.get("api_key", "")))
    return {
        "provider": payload.provider,
        "base_url": payload.base_url.strip(),
        "model": payload.model,
        "api_key": api_key,
        "vision_enabled": payload.vision_enabled,
        "vision_model": payload.vision_model,
    }


@app.get("/console")
async def control_center_page() -> FileResponse:
    page = Path(__file__).parent / "static" / "control-center.html"
    if not page.is_file():
        raise HTTPException(status_code=503, detail="Control Center indisponível neste build.")
    return FileResponse(page, media_type="text/html", headers={
        "Cache-Control": "no-store",
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "no-referrer",
        "Content-Security-Policy": "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
    })


@app.get("/v1/control/overview")
async def control_overview(request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(BEARER)) -> dict[str, Any]:
    _control_admin(credentials, request)
    neural = await NEURAL_CORE.health_details()
    vision = await NEURAL_CORE.vision_health_details()
    return {
        "core": "JARVIS GENESIS",
        "version": app.version,
        "provider": getattr(NEURAL_CORE.provider, "provider_id", "ollama"),
        "model": NEURAL_CORE.model_name,
        "provider_status": neural.get("provider_status", "unknown"),
        "provider_ready": bool(neural.get("model_ready", False)),
        "vision_enabled": bool(vision.get("vision_model_configured", False)),
        "vision_ready": bool(vision.get("vision_model_ready", False)) and getattr(NEURAL_CORE.provider, "provider_id", "ollama") == "ollama",
        "vision_capability_status": (
            "model_support_unverified"
            if bool(vision.get("vision_model_configured", False)) and getattr(NEURAL_CORE.provider, "provider_id", "ollama") == "openai_compatible"
            else str(vision.get("vision_model_ready", False))
        ),
        "settings": _settings_public(),
        "provider_config": _provider_public(),
        "telemetry": NEURAL_CORE.telemetry_snapshot(),
        "storage": "encrypted_sqlite",
    }


@app.get("/v1/control/settings")
async def control_get_settings(request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(BEARER)) -> dict[str, Any]:
    _control_admin(credentials, request)
    return {"settings": _settings_public()}


@app.put("/v1/control/settings")
async def control_update_settings(payload: ControlSettingsRequest, request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(BEARER)) -> dict[str, Any]:
    _control_admin(credentials, request)
    changes = payload.model_dump(exclude_none=True)
    if not changes:
        raise HTTPException(status_code=422, detail="Nenhum parâmetro foi informado.")
    return {"settings": _apply_settings(changes, persist=True), "applied": True}


@app.post("/v1/control/devices/revoke-all")
async def control_revoke_all_devices(request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(BEARER)) -> dict[str, Any]:
    """Revoke every device credential and free enrollment slots without deleting user data."""
    _control_admin(credentials, request)
    enforce_rate_limit("control-revoke-devices:" + (request.client.host if request.client else "unknown"), 3, 60, "Muitas revogações. Aguarde um minuto.")
    now = int(time.time())
    SCREEN_FRAMES.clear()
    with db() as con:
        device_count = con.execute("SELECT COUNT(*) AS n FROM devices").fetchone()["n"]
        active_keys = con.execute("SELECT COUNT(*) AS n FROM device_keys WHERE revoked_at IS NULL").fetchone()["n"]
        con.execute("UPDATE device_keys SET revoked_at=? WHERE revoked_at IS NULL", (now,))
        # The device registry is the enrollment-slot counter. Remove registry rows only;
        # messages, memories, settings, master key and pairing-code storage remain intact.
        con.execute("DELETE FROM devices")
        audit_event(con, None, "devices.revoked_all", {"devices_removed": device_count, "keys_revoked": active_keys})
    return {
        "success": True,
        "devices_removed": device_count,
        "keys_revoked": active_keys,
        "available_slots": MAX_DEVICES,
        "data_preserved": True,
        "message": "Todos os vínculos foram revogados. Histórico, memórias e configurações foram preservados. Gere um novo código para vincular novamente.",
    }


@app.post("/v1/control/pairing-code")
async def control_generate_pairing_code(request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(BEARER)) -> dict[str, Any]:
    """Rotate the one-time device enrollment code; reveal it only to an authenticated admin."""
    global PAIRING_CODE
    _control_admin(credentials, request)
    enforce_rate_limit("control-pairing-code:" + (request.client.host if request.client else "unknown"), 5, 60, "Muitas gerações de código. Aguarde um minuto.")
    new_code = secrets.token_urlsafe(9)
    temp_path = PAIRING_CODE_PATH.with_suffix(".admin.tmp")
    fd = os.open(temp_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        stream.write(new_code)
        stream.flush()
        os.fsync(stream.fileno())
    os.chmod(temp_path, 0o600)
    os.replace(temp_path, PAIRING_CODE_PATH)
    PAIRING_CODE = new_code
    return {"pairing_code": new_code, "one_time": True, "message": "Código gerado. Ele será invalidado após o primeiro vínculo bem-sucedido ou ao gerar outro código."}


@app.get("/v1/control/provider")
async def control_get_provider(request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(BEARER)) -> dict[str, Any]:
    _control_admin(credentials, request)
    return {"provider": _provider_public()}


@app.post("/v1/control/provider/test")
async def control_test_provider(payload: ControlProviderRequest, request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(BEARER)) -> dict[str, Any]:
    _control_admin(credentials, request)
    enforce_rate_limit("control-provider-test:" + (request.client.host if request.client else "unknown"), 10, 60, "Limite de testes de provedor atingido.")
    candidate = _provider_candidate(payload)
    provider = _make_provider(candidate)
    diagnostics = await provider.diagnostics()
    return {
        "reachable": bool(diagnostics.get("provider_reachable", False)),
        "model_ready": bool(diagnostics.get("model_ready", False)),
        "status": str(diagnostics.get("provider_status", "unknown")),
        "model": provider.model_name,
        "note": "O teste verifica o catálogo do modelo; não executa geração nem consome tokens de inferência.",
    }


@app.put("/v1/control/provider")
async def control_update_provider(payload: ControlProviderRequest, request: Request, credentials: HTTPAuthorizationCredentials | None = Depends(BEARER)) -> dict[str, Any]:
    _control_admin(credentials, request)
    candidate = _provider_candidate(payload)
    provider = _make_provider(candidate)
    diagnostics = await provider.diagnostics()
    if not diagnostics.get("model_ready", False):
        raise HTTPException(status_code=409, detail="O modelo não passou no teste de conectividade. A configuração anterior foi mantida.")
    configured = _apply_provider(candidate, persist=True)
    return {"provider": configured, "applied": True, "status": diagnostics.get("provider_status", "ready")}


def _turborouter_base_url() -> str:
    # TurboRouter's documented OpenAI-compatible API base from the user's supplied curl example.
    return "https://turborouter.net/v1"


TURBOROUTER_MODELS = {
    "fable": "claude-fable-5",
    "opus": "claude-opus-5",
}


def _find_turborouter_model(api_key: str, model_family: str) -> tuple[str, str]:
    """Resolve the selected TurboRouter family locally; never require a catalog endpoint."""
    if not api_key.strip().casefold().startswith("sk"):
        raise HTTPException(status_code=422, detail="A chave TurboRouter precisa começar com 'sk'.")
    model = TURBOROUTER_MODELS.get(model_family.casefold())
    if not model:
        raise HTTPException(status_code=422, detail="Família TurboRouter não suportada.")
    return _turborouter_base_url(), model


def _turborouter_public_status() -> dict[str, Any]:
    provider = _provider_public()
    configured = provider.get("provider_label") == "TurboRouter" and bool(provider.get("api_key_configured"))
    return {
        "configured": configured,
        "provider": provider.get("provider_label", "Ollama local"),
        "model": provider.get("model", NEURAL_CORE.model_name) if configured else NEURAL_CORE.model_name,
        "model_family": provider.get("model_family", "") if configured else "",
        "api_key_configured": configured,
        "fallback_available": True,
    }


@app.get("/v1/device/turborouter")
async def device_turborouter_status(device_id: str = Depends(get_device)) -> dict[str, Any]:
    return _turborouter_public_status()


@app.post("/v1/device/turborouter/connect")
async def device_turborouter_connect(
    payload: TurboRouterConnectRequest,
    device_id: str = Depends(get_device),
) -> dict[str, Any]:
    enforce_rate_limit("turborouter-connect:" + device_id, 4, 60, "Muitas tentativas de conexão TurboRouter. Aguarde um minuto.")
    api_key = payload.api_key.strip()
    if len(api_key) < 8 or not api_key.casefold().startswith("sk"):
        raise HTTPException(status_code=422, detail="A chave precisa ser uma API Key válida iniciada por 'sk'.")

    base_url, model = _find_turborouter_model(api_key, payload.model_family)
    candidate = {
        "provider": "openai_compatible",
        "base_url": base_url,
        "model": model,
        "api_key": api_key,
        "vision_enabled": False,
        "vision_model": "",
        "provider_label": "TurboRouter",
        "model_family": payload.model_family,
    }
    configured = _apply_provider(candidate, persist=True)
    with db() as con:
        audit_event(con, device_id, "provider.turborouter.connected", {"model_family": payload.model_family, "model": model})
    return {
        "status": "connected",
        "provider": "TurboRouter",
        "model_family": payload.model_family,
        "model": model,
        "api_key_configured": True,
        "provider_config": configured,
        "note": "A chave foi guardada criptografada no servidor. A conexão foi configurada sem chamada de inferência.",
    }


@app.post("/v1/device/turborouter/model")
async def device_turborouter_switch_model(
    payload: TurboRouterModelRequest,
    device_id: str = Depends(get_device),
) -> dict[str, Any]:
    enforce_rate_limit("turborouter-model:" + device_id, 8, 60, "Muitas trocas de modelo. Aguarde um minuto.")
    existing = read_control_config("provider") or {}
    if existing.get("provider_label") != "TurboRouter" or not existing.get("api_key"):
        raise HTTPException(status_code=409, detail="TurboRouter ainda não está conectado neste Núcleo.")
    base_url, model = _find_turborouter_model(str(existing["api_key"]), payload.model_family)
    candidate = {
        **existing,
        "provider": "openai_compatible",
        "base_url": base_url,
        "model": model,
        "provider_label": "TurboRouter",
        "model_family": payload.model_family,
        "vision_enabled": False,
        "vision_model": "",
    }
    configured = _apply_provider(candidate, persist=True)
    with db() as con:
        audit_event(con, device_id, "provider.turborouter.model_changed", {"model_family": payload.model_family, "model": model})
    return {"status": "connected", "provider": "TurboRouter", "model_family": payload.model_family, "model": model, "provider_config": configured}


@app.post("/v1/device/turborouter/disconnect")
async def device_turborouter_disconnect(device_id: str = Depends(get_device)) -> dict[str, Any]:
    enforce_rate_limit("turborouter-disconnect:" + device_id, 8, 60, "Muitas alterações de provedor. Aguarde um minuto.")
    fallback = {
        "provider": "ollama",
        "base_url": OLLAMA_URL,
        "model": OLLAMA_MODEL,
        "api_key": "",
        "vision_enabled": bool(OLLAMA_VISION_MODEL),
        "vision_model": OLLAMA_VISION_MODEL,
        "provider_label": "Ollama local",
        "model_family": "",
    }
    configured = _apply_provider(fallback, persist=True)
    with db() as con:
        audit_event(con, device_id, "provider.turborouter.disconnected", {"fallback": "ollama"})
    return {"status": "local_fallback", "provider": "Ollama local", "model": OLLAMA_MODEL, "provider_config": configured}


@app.get("/health")
async def health() -> dict[str, Any]:
    neural = await NEURAL_CORE.health_details()
    model_ready = bool(neural.get("model_ready", False))
    setup = read_model_setup_status()
    active_provider = getattr(NEURAL_CORE.provider, "provider_id", "ollama")
    if model_ready:
        public_status = "online"
    elif active_provider == "ollama" and setup["state"] in {"waiting_ollama", "checking_model", "downloading_model", "verifying_model"}:
        public_status = str(setup["state"])
    else:
        public_status = str(neural.get("provider_status", "model_starting_or_offline"))
    vision = await NEURAL_CORE.vision_health_details()
    return {
        "service": "JARVIS GENESIS Core",
        "status": public_status,
        "model_setup": setup,
        "provider": getattr(NEURAL_CORE.provider, "provider_id", "ollama"),
        "provider_label": _provider_public().get("provider_label", "Ollama local"),
        "model_family": _provider_public().get("model_family", ""),
        "provider_reachable": bool(neural.get("provider_reachable", False)),
        "model": NEURAL_CORE.model_name,
        "model_installed": bool(neural.get("model_installed", False)),
        "model_ready": model_ready,
        "vision_model_configured": bool(vision.get("vision_model_configured", False)),
        "vision_model_ready": bool(vision.get("vision_model_ready", False)),
        "vision_model": vision.get("vision_model"),
        "vision_setup": read_vision_setup_status(),
        "neural_core": app.version,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.post("/v1/auth/pair")
@app.post("/v1/pair", include_in_schema=False)
async def pair(payload: PairRequest, request: Request) -> dict[str, str]:
    global PAIRING_CODE
    ip = request.client.host if request.client else "unknown"
    enforce_pair_rate_limit(ip)
    if not hmac.compare_digest(payload.pairing_code.encode(), PAIRING_CODE.encode()):
        raise HTTPException(status_code=403, detail="Código de pareamento incorreto ou já utilizado.")
    now = int(time.time())
    with db() as con:
        exists = con.execute("SELECT 1 FROM devices WHERE device_id=?", (payload.device_id,)).fetchone()
        total = con.execute("SELECT COUNT(*) AS n FROM devices").fetchone()["n"]
        if exists is None and total >= MAX_DEVICES:
            raise HTTPException(status_code=403, detail="Limite de dispositivos vinculados atingido.")
        con.execute(
            "INSERT INTO devices(device_id, token_hash, created_at, last_seen) VALUES(?,?,?,?) "
            "ON CONFLICT(device_id) DO UPDATE SET token_hash=excluded.token_hash, last_seen=excluded.last_seen",
            (payload.device_id, "pending", now, now),
        )
        con.execute("UPDATE device_keys SET revoked_at=? WHERE device_id=? AND revoked_at IS NULL", (now, payload.device_id))
        key_id, token = issue_device_key(con, payload.device_id, "Initial Android device key")
        con.execute("UPDATE devices SET token_hash=? WHERE device_id=?", (token_digest(token), payload.device_id))
        audit_event(con, payload.device_id, "device.paired", {"key_id": key_id})
    # Rotate the next one-time code without exposing it in logs.
    PAIRING_CODE = secrets.token_urlsafe(9)
    temp_path = PAIRING_CODE_PATH.with_suffix(".tmp")
    temp_path.write_text(PAIRING_CODE, encoding="utf-8")
    os.chmod(temp_path, 0o600)
    os.replace(temp_path, PAIRING_CODE_PATH)
    return {"device_token": token, "key_id": key_id, "device_id": payload.device_id, "message": "Dispositivo vinculado ao Núcleo JARVIS."}


@app.get("/v1/auth/keys")
async def list_device_keys(device_id: str = Depends(get_device)) -> dict[str, Any]:
    with db() as con:
        rows = con.execute(
            "SELECT key_id, token_prefix, label, created_at, last_used, revoked_at FROM device_keys WHERE device_id=? ORDER BY created_at DESC",
            (device_id,),
        ).fetchall()
    return {"items": [dict(row) for row in rows], "count": len(rows)}


@app.post("/v1/auth/keys")
async def create_device_key(payload: CreateKeyRequest, device_id: str = Depends(get_device)) -> dict[str, str]:
    with db() as con:
        active = con.execute("SELECT COUNT(*) AS n FROM device_keys WHERE device_id=? AND revoked_at IS NULL", (device_id,)).fetchone()["n"]
        if active >= MAX_KEYS_PER_DEVICE:
            raise HTTPException(status_code=409, detail="Limite de chaves ativas atingido para este dispositivo.")
        key_id, token = issue_device_key(con, device_id, payload.label)
        audit_event(con, device_id, "device_key.created", {"key_id": key_id, "label": payload.label})
    return {"key_id": key_id, "api_key": token, "label": payload.label, "message": "Guarde esta chave: ela só será exibida nesta resposta."}


@app.post("/v1/auth/keys/rotate")
async def rotate_device_keys(device_id: str = Depends(get_device)) -> dict[str, str]:
    now = int(time.time())
    with db() as con:
        con.execute("UPDATE device_keys SET revoked_at=? WHERE device_id=? AND revoked_at IS NULL", (now, device_id))
        key_id, token = issue_device_key(con, device_id, "Rotated device key")
        con.execute("UPDATE devices SET token_hash=? WHERE device_id=?", (token_digest(token), device_id))
        audit_event(con, device_id, "device_keys.rotated", {"key_id": key_id})
    return {"key_id": key_id, "api_key": token, "message": "As chaves anteriores deste dispositivo foram revogadas. Guarde a nova chave agora."}


@app.delete("/v1/auth/keys/{key_id}")
async def revoke_device_key(key_id: str, device_id: str = Depends(get_device)) -> dict[str, str]:
    now = int(time.time())
    with db() as con:
        key = con.execute("SELECT key_id, revoked_at FROM device_keys WHERE key_id=? AND device_id=?", (key_id, device_id)).fetchone()
        if key is None:
            raise HTTPException(status_code=404, detail="Chave não encontrada neste dispositivo.")
        if key["revoked_at"] is not None:
            return {"status": "already_revoked", "key_id": key_id}
        active = con.execute("SELECT COUNT(*) AS n FROM device_keys WHERE device_id=? AND revoked_at IS NULL", (device_id,)).fetchone()["n"]
        if active <= 1:
            raise HTTPException(status_code=409, detail="Não é possível revogar a última chave ativa. Crie outra ou use a rotação.")
        con.execute("UPDATE device_keys SET revoked_at=? WHERE key_id=?", (now, key_id))
        audit_event(con, device_id, "device_key.revoked", {"key_id": key_id})
    return {"status": "revoked", "key_id": key_id}


@app.post("/v1/vision/frame")
async def receive_screen_frame(payload: ScreenFrameRequest, device_id: str = Depends(get_device)) -> dict[str, Any]:
    if payload.device_id != device_id:
        raise HTTPException(status_code=403, detail="O identificador do dispositivo não corresponde ao token.")
    if VISION_MODEL_PROVIDER is None:
        raise HTTPException(status_code=503, detail="Modelo visual não configurado. Defina OLLAMA_VISION_MODEL com um modelo Ollama multimodal instalado.")
    diagnostics = await VISION_MODEL_PROVIDER.diagnostics()
    if not diagnostics.get("model_ready", False):
        raise HTTPException(status_code=503, detail="O modelo visual ainda não está instalado ou pronto no Ollama.")
    try:
        decoded = base64.b64decode(payload.image_base64, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise HTTPException(status_code=400, detail="A captura recebida não contém Base64 válido.") from exc
    dimensions = jpeg_dimensions(decoded)
    if dimensions is None:
        raise HTTPException(status_code=415, detail="A captura deve ser uma imagem JPEG válida e conter dimensões verificáveis.")
    width, height = dimensions
    if width > 1280 or height > 2400:
        raise HTTPException(status_code=413, detail="A captura excede a resolução visual máxima de 1280 × 2400.")
    enforce_rate_limit("screen-frame:" + device_id, 20, 60, "O compartilhamento está enviando quadros rápido demais.")
    now = time.monotonic()
    # Keep only the most recent frame in process memory; never write screenshots to disk or chat history.
    for stale_id, (_, captured_at) in list(SCREEN_FRAMES.items()):
        if now - captured_at > SCREEN_FRAME_TTL_SECONDS:
            SCREEN_FRAMES.pop(stale_id, None)
    if device_id not in SCREEN_FRAMES and len(SCREEN_FRAMES) >= MAX_DEVICES:
        oldest_id = min(SCREEN_FRAMES, key=lambda key: SCREEN_FRAMES[key][1])
        SCREEN_FRAMES.pop(oldest_id, None)
    SCREEN_FRAMES[device_id] = (payload.image_base64, now)
    return {"status": "received", "expires_in_seconds": int(SCREEN_FRAME_TTL_SECONDS), "vision_model": VISION_MODEL_PROVIDER.model_name}


@app.post("/v1/vision/stop")
async def stop_screen_share(payload: ScreenStopRequest, device_id: str = Depends(get_device)) -> dict[str, Any]:
    if payload.device_id != device_id:
        raise HTTPException(status_code=403, detail="O identificador do dispositivo não corresponde ao token.")
    SCREEN_FRAMES.pop(device_id, None)
    return {"status": "cleared"}


@app.post("/v1/chat")
async def chat(payload: ChatRequest, device_id: str = Depends(get_device)) -> dict[str, Any]:
    if payload.device_id != device_id:
        raise HTTPException(status_code=403, detail="O identificador do dispositivo não corresponde ao token.")
    screen_image = latest_screen_frame(device_id) if payload.include_screen else None
    reply = await query_model(device_id, payload.message, screen_image=screen_image)
    return {
        "response": reply.content,
        "engine": reply.model,
        "processing_mode": reply.mode,
        "elapsed_ms": reply.elapsed_ms,
        "queue_wait_ms": reply.queue_wait_ms,
        "max_tokens": reply.max_tokens,
    }


async def stream_with_heartbeats(source, interval_seconds: float = 12.0):
    """Forward SSE events and emit progress while the model is silent between tokens."""
    if interval_seconds <= 0:
        raise ValueError("Heartbeat interval must be positive")
    iterator = source.__aiter__()
    started = time.monotonic()
    next_event = asyncio.create_task(iterator.__anext__())
    try:
        while True:
            done, _ = await asyncio.wait({next_event}, timeout=interval_seconds)
            if not done:
                yield {
                    "type": "progress",
                    "stage": "generating",
                    "elapsed_ms": int((time.monotonic() - started) * 1000),
                    "message": "O núcleo continua processando a resposta.",
                }
                continue
            try:
                event = next_event.result()
            except StopAsyncIteration:
                break
            yield event
            next_event = asyncio.create_task(iterator.__anext__())
    finally:
        if not next_event.done():
            next_event.cancel()
        await asyncio.gather(next_event, return_exceptions=True)
        close = getattr(iterator, "aclose", None)
        if callable(close):
            await close()


@app.post("/v1/chat/stream")
async def chat_stream(payload: ChatRequest, device_id: str = Depends(get_device)) -> StreamingResponse:
    if payload.device_id != device_id:
        raise HTTPException(status_code=403, detail="O identificador do dispositivo não corresponde ao token.")

    async def events():
        try:
            screen_image = latest_screen_frame(device_id) if payload.include_screen else None
            if screen_image is None:
                source = NEURAL_CORE.stream_detailed(device_id, payload.message)
            else:
                source = NEURAL_CORE.stream_detailed(device_id, payload.message, screen_image=screen_image)
            async for event in stream_with_heartbeats(source):
                yield "data: " + json.dumps(event, ensure_ascii=False, separators=(",", ":")) + "\n\n"
        except ModelBusyError:
            event = {"type": "error", "code": "busy", "retry_after": 8, "message": "O núcleo está ocupado. Tente novamente em instantes."}
            yield "data: " + json.dumps(event, ensure_ascii=False) + "\n\n"
        except ModelTimeoutError:
            event = {"type": "error", "code": "timeout", "message": "O modelo excedeu o limite do perfil selecionado. A resposta parcial não foi salva no histórico."}
            yield "data: " + json.dumps(event, ensure_ascii=False) + "\n\n"
        except ModelUnavailableError:
            event = {"type": "error", "code": "unavailable", "message": "O motor de IA próprio está indisponível no servidor."}
            yield "data: " + json.dumps(event, ensure_ascii=False) + "\n\n"
        except ModelResponseError:
            event = {"type": "error", "code": "invalid_response", "message": "O modelo encerrou a geração com uma resposta inválida."}
            yield "data: " + json.dumps(event, ensure_ascii=False) + "\n\n"
        except Exception:
            log.exception("Unexpected error while streaming JARVIS response")
            event = {"type": "error", "code": "internal", "message": "Ocorreu um erro interno durante a geração."}
            yield "data: " + json.dumps(event, ensure_ascii=False) + "\n\n"

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
    )


@app.get("/v1/memory/search")
async def memory_search(q: str, device_id: str = Depends(get_device)) -> dict[str, Any]:
    results = relevant_memories(device_id, q, limit=20)
    return {"items": results, "count": len(results)}


@app.post("/v1/memory/remember")
async def remember(payload: RememberRequest, device_id: str = Depends(get_device)) -> dict[str, Any]:
    with db() as con:
        cursor = con.execute(
            "INSERT INTO memories(device_id, tag, encrypted_body, created_at) VALUES(?,?,?,?)",
            (device_id, payload.tag, encrypt_text(payload.content), int(time.time())),
        )
        memory_id = cursor.lastrowid
        audit_event(con, device_id, "memory.created", {"memory_id": memory_id, "tag": payload.tag})
    return {"status": "saved", "memory_id": memory_id, "message": "Memória salva no núcleo privado JARVIS."}


@app.delete("/v1/memory/{memory_id}")
async def delete_memory(memory_id: int, device_id: str = Depends(get_device)) -> dict[str, Any]:
    with db() as con:
        cursor = con.execute("DELETE FROM memories WHERE id=? AND device_id=?", (memory_id, device_id))
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Memória não encontrada neste dispositivo.")
        audit_event(con, device_id, "memory.deleted", {"memory_id": memory_id})
    return {"status": "deleted", "memory_id": memory_id}


@app.delete("/v1/memory")
async def clear_memory(device_id: str = Depends(get_device)) -> dict[str, str]:
    with db() as con:
        con.execute("DELETE FROM memories WHERE device_id=?", (device_id,))
        audit_event(con, device_id, "memory.cleared")
    return {"status": "cleared"}


@app.delete("/v1/history")
async def clear_history(device_id: str = Depends(get_device)) -> dict[str, str]:
    with db() as con:
        con.execute("DELETE FROM messages WHERE device_id=?", (device_id,))
        audit_event(con, device_id, "history.cleared")
    return {"status": "cleared"}


@app.post("/v1/reasoning/plan")
async def reasoning_plan(payload: ReasoningPlanRequest, device_id: str = Depends(get_device)) -> dict[str, Any]:
    try:
        plan = await REASONING_ENGINE.plan(device_id, payload.goal, payload.constraints)
    except ModelBusyError as exc:
        raise HTTPException(status_code=429, detail="O motor está ocupado. Tente o plano novamente em instantes.", headers={"Retry-After": "8"}) from exc
    except ModelTimeoutError as exc:
        raise HTTPException(status_code=504, detail="O plano ultrapassou o tempo disponível. Divida o objetivo em etapas menores.") from exc
    except ModelUnavailableError as exc:
        log.warning("Reasoning Engine provider unavailable: %s", exc)
        raise HTTPException(status_code=503, detail="O motor de raciocínio está indisponível. Tente novamente.") from exc
    except ModelResponseError as exc:
        log.warning("Reasoning Engine returned an invalid plan: %s", exc)
        raise HTTPException(status_code=502, detail="O modelo não conseguiu montar um plano válido. Tente reformular o objetivo.") from exc
    return {"engine": "JARVIS GENESIS Reasoning Engine", "version": "0.5.0", **plan.model_dump()}


def _safe_archive_path(raw_path: str) -> str:
    if "\\" in raw_path or "\x00" in raw_path:
        raise HTTPException(status_code=422, detail="O caminho do arquivo contém caracteres não permitidos.")
    path = PurePosixPath(raw_path)
    parts = path.parts
    if path.is_absolute() or not parts or any(part in ("", ".", "..") for part in parts):
        raise HTTPException(status_code=422, detail="O caminho do arquivo precisa ser relativo e não pode conter '..'.")
    if ":" in parts[0] or raw_path.endswith("/"):
        raise HTTPException(status_code=422, detail="O caminho do arquivo não é válido.")
    return path.as_posix()


@app.post("/v1/archives", response_class=Response)
async def create_archive(payload: ArchiveRequest, device_id: str = Depends(get_device)) -> Response:
    entries: list[tuple[str, bytes]] = []
    seen: set[str] = set()
    total_bytes = 0
    for item in payload.files:
        archive_path = _safe_archive_path(item.path)
        if archive_path in seen:
            raise HTTPException(status_code=422, detail=f"Arquivo duplicado no ZIP: {archive_path}")
        seen.add(archive_path)
        raw = item.content.encode("utf-8")
        total_bytes += len(raw)
        if total_bytes > 1_500_000:
            raise HTTPException(status_code=413, detail="O conteúdo total do ZIP não pode ultrapassar 1,5 MB.")
        entries.append((archive_path, raw))

    output = io.BytesIO()
    with zipfile.ZipFile(output, mode="w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for archive_path, raw in entries:
            archive.writestr(archive_path, raw)
    archive_bytes = output.getvalue()
    digest = hashlib.sha256(archive_bytes).hexdigest()
    with db() as con:
        audit_event(con, device_id, "archive.created", {
            "file_count": len(entries), "uncompressed_bytes": total_bytes, "sha256": digest,
        })
    return Response(
        content=archive_bytes,
        media_type="application/zip",
        headers={
            "Content-Disposition": 'attachment; filename="jarvis-export.zip"',
            "X-Archive-SHA256": digest,
            "Cache-Control": "no-store",
        },
    )


@app.get("/v1/neural/status")
async def neural_status(_: str = Depends(get_device)) -> dict[str, Any]:
    neural = await NEURAL_CORE.health_details()
    vision = await NEURAL_CORE.vision_health_details()
    return {
        "core": "JARVIS GENESIS Neural Core",
        "version": app.version,
        "provider": getattr(NEURAL_CORE.provider, "provider_id", "ollama"),
        "model": NEURAL_CORE.model_name,
        "provider_reachable": bool(neural.get("provider_reachable", False)),
        "model_installed": bool(neural.get("model_installed", False)),
        "ready": bool(neural.get("model_ready", False)),
        "vision_model": vision.get("vision_model"),
        "vision_model_configured": bool(vision.get("vision_model_configured", False)),
        "vision_model_ready": bool(vision.get("vision_model_ready", False)),
        "status": str(neural.get("provider_status", "unavailable")),
        "telemetry": NEURAL_CORE.telemetry_snapshot(),
        "model_setup": read_model_setup_status(),
        "capabilities": ["chat", "streaming_chat", "cancellable_streams", "bounded_context", "encrypted_history", "memory_retrieval", "task_planning", "zip_archives", "inference_telemetry", "cold_start_status", "user_consented_screen_share", "ephemeral_visual_context"],
    }


@app.get("/v1/connectors")
async def connectors(_: str = Depends(get_device)) -> dict[str, Any]:
    return {
        "connectors": [
            {"id": "android", "status": "available_on_device", "description": "Ações locais seguras executadas pelo aplicativo Android."},
            {"id": "memory", "status": "enabled", "description": "Histórico e memória privada criptografados no núcleo."},
            {"id": "github", "status": "authorization_required", "description": "Conector GitHub aguardando OAuth explícito."},
            {"id": "railway", "status": "authorization_required", "description": "Conector Railway aguardando OAuth explícito."},
            {"id": "files", "status": "permission_required", "description": "Arquivos locais via seletor e permissões Android."},
            {"id": "roblox_studio", "status": "bridge_required", "description": "Integração com Roblox Studio depende de ponte em um computador com Studio."},
        ]
    }


@app.get("/v1/status")
async def private_status(device_id: str = Depends(get_device)) -> dict[str, Any]:
    with db() as con:
        messages = con.execute("SELECT COUNT(*) AS n FROM messages WHERE device_id=?", (device_id,)).fetchone()["n"]
        memories = con.execute("SELECT COUNT(*) AS n FROM memories WHERE device_id=?", (device_id,)).fetchone()["n"]
    return {"device_id": device_id, "engine": NEURAL_CORE.model_name, "messages_stored": messages, "memories_stored": memories, "api_key": "generated_and_stored_server_side"}
