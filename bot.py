from __future__ import annotations

import asyncio
import logging
import inspect
import functools
import json
import shlex
import typing
import os
import re
import time
import unicodedata
from collections import defaultdict, deque

import aiohttp
import discord
from discord import app_commands
from discord.ext import commands

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO").upper(),
                    format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("mystrix.discord")
MYX_CYAN = discord.Color.from_rgb(20, 184, 232)
_MYX_PANEL_MIGRATION_DONE = False

# O servidor web público não deve morrer só porque a integração Discord
# está sem token ou falhou na autenticação. O bot é iniciado separadamente abaixo.
DISCORD_TOKEN = os.getenv("DISCORD_TOKEN", "").strip()

def csv_values(name: str) -> list[str]:
    return [value.strip() for value in os.getenv(name, "").split(",") if value.strip()]

def normalized(value: str) -> str:
    value = unicodedata.normalize("NFKD", value.casefold())
    return "".join(char for char in value if not unicodedata.combining(char)).strip()

GHOSTY_CHANNEL_IDS = {int(value) for value in csv_values("FRS_GHOSTY_CHANNEL_IDS") if value.isdigit()}
MYX_AI_CHANNEL_IDS = {int(value) for value in csv_values("MYX_AI_CHANNEL_IDS") if value.isdigit()}
MYX_AI_ROLE_NAMES = {normalized(value) for value in csv_values("MYX_AI_ROLE_NAMES")}
GHOSTY_ROLE_NAMES = {normalized(value) for value in csv_values("FRS_GHOSTY_ROLE_NAMES")}
if not GHOSTY_ROLE_NAMES:
    GHOSTY_ROLE_NAMES = {
        normalized(value) for value in (
            "Técnico", "Auxiliar Técnico", "Coordenador Técnico",
            "Presidente", "Vice-presidente", "Diretoria", "Diretor Executivo",
            "Diretor de Competições", "Diretor Administrativo",
            "Diretor Técnico", "Secretário-geral"
        )
    }

AI_TIMEOUT = max(8, min(45, int(os.getenv("AI_TIMEOUT", "25"))))
MAX_TOKENS = max(256, min(2000, int(os.getenv("GHOSTY_MAX_TOKENS", "1200"))))
COOLDOWN_SECONDS = max(3, min(60, int(os.getenv("GHOSTY_COOLDOWN_SECONDS", "8"))))
MAX_HISTORY = max(2, min(12, int(os.getenv("GHOSTY_HISTORY_MESSAGES", "8"))))
SYSTEM_PROMPT = os.getenv("GHOSTY_SYSTEM_PROMPT", "").strip()
if not SYSTEM_PROMPT:
    try:
        with open("ghosty_system_prompt.txt", "r", encoding="utf-8") as prompt_file:
            SYSTEM_PROMPT = prompt_file.read().strip()
    except OSError:
        SYSTEM_PROMPT = (
            "Você é Ghosty, assistente técnico da MYSTRIX OFFICIAL FC. "
            "Ajude exclusivamente com tática, formações, preparação, análise de partidas "
            "e organização esportiva. Nunca invente estatísticas ou alegue ter assistido "
            "a uma partida sem receber os dados. Diferencie fatos de sugestões."
        )

MYX_SYSTEM_PROMPT = os.getenv("MYX_SYSTEM_PROMPT", "").strip()
if not MYX_SYSTEM_PROMPT:
    try:
        with open("myx_system_prompt.txt", "r", encoding="utf-8") as prompt_file:
            MYX_SYSTEM_PROMPT = prompt_file.read().strip()
    except OSError:
        MYX_SYSTEM_PROMPT = (
            "Você é MYX AI, o assistente geral do MYSTRIX. Ajude com programação, "
            "projetos, estudos e organização. Seja preciso, seguro e honesto sobre "
            "o que foi ou não executado. Nunca invente resultados ou acesse recursos "
            "que não foram conectados."
        )

def provider_chain() -> list[tuple[str, str, str, str]]:
    # MYX CORE is authoritative when configured: model credentials stay in CodeNexus.
    core_url = os.getenv("MYX_CORE_URL", "").strip().rstrip("/")
    core_key = os.getenv("MYX_CORE_API_KEY", "").strip()
    if core_url and core_key:
        return [(
            "MYX CORE",
            f"{core_url}/api/myx-core/v1/chat/completions",
            core_key,
            "myx-core",
        )]

    # Local provider fallback remains available for development and recovery.
    providers = []
    kafox_key = os.getenv("KAFOX_API_KEY", "").strip()
    if kafox_key:
        providers.append(("Kafox", "https://api.kafox.dev/v1/chat/completions",
                          kafox_key, os.getenv("KAFOX_MODEL", "kafox-27b-uncensored").strip()))
    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    if groq_key:
        providers.append(("Groq", "https://api.groq.com/openai/v1/chat/completions",
                          groq_key, os.getenv("GROQ_MODEL", "qwen/qwen3.8-27b").strip()))
    cf_key = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
    cf_account = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
    if cf_key and cf_account:
        model = os.getenv("CLOUDFLARE_MODEL", "@cf/zai-org/glm-4.7-flash").strip()
        providers.append(("Cloudflare", f"https://api.cloudflare.com/client/v4/accounts/{cf_account}/ai/v1/chat/completions",
                          cf_key, model))
    router_key = os.getenv("OPENROUTER_API_KEY", "").strip()
    if router_key:
        providers.append(("OpenRouter", "https://openrouter.ai/api/v1/chat/completions",
                          router_key, os.getenv("OPENROUTER_CHAT_MODEL", os.getenv("OPENROUTER_MODEL", "nvidia/nemotron-3-ultra-550b-a55b:free")).strip()))
    return providers
PROVIDERS = provider_chain()
histories: dict[tuple[int, int, int], deque] = defaultdict(lambda: deque(maxlen=MAX_HISTORY))
myx_histories: dict[tuple[int, int, int], deque] = defaultdict(lambda: deque(maxlen=MAX_HISTORY))
myx_last_request: dict[int, float] = {}
MYX_MEMORY_MESSAGES = max(4, min(40, int(os.getenv("MYX_MEMORY_MESSAGES", "16"))))
last_request: dict[int, float] = {}
request_semaphore = asyncio.Semaphore(2)

intents = discord.Intents.default()
intents.guilds = True
intents.message_content = True
intents.members = os.getenv("MYX_WELCOME_ENABLED", "0").strip().casefold() in {"1", "true", "yes", "on"}
if not intents.members:
    log.warning("Boas-vindas automáticas desativadas: ative Server Members Intent e MYX_WELCOME_ENABLED=1.")
bot = commands.Bot(command_prefix="!", intents=intents, help_command=None)

@bot.tree.error
async def on_app_command_error(interaction: discord.Interaction, error: app_commands.AppCommandError):
    """Evita 'O aplicativo não respondeu' quando o comando explode."""
    log.exception("Slash error em /%s: %s", getattr(interaction.command, "name", "?"), error)
    msg = f"Erro no comando: `{type(error).__name__}: {error}`"
    try:
        if interaction.response.is_done():
            await interaction.followup.send(msg, ephemeral=True)
        else:
            await interaction.response.send_message(msg, ephemeral=True)
    except Exception:
        log.exception("falha ao avisar erro de slash")


def member_is_authorized(member: discord.Member) -> bool:
    member_roles = {normalized(role.name) for role in member.roles}
    return bool(member_roles.intersection(GHOSTY_ROLE_NAMES))

MANAGEMENT_ROLE_NAMES = {
    normalized(value) for value in csv_values("FRS_MANAGEMENT_ROLE_NAMES")
}
if not MANAGEMENT_ROLE_NAMES:
    MANAGEMENT_ROLE_NAMES = {
        normalized(value) for value in (
            "Presidente", "Vice-presidente", "Diretoria",
            "Diretor Executivo", "Diretor de Competições",
            "Diretor Administrativo", "Secretário-geral"
        )
    }

PREFIX_COMMAND_ALIASES = {
    "myx-painel": "painel",
    "myx-status": "status",
    "myx-ajuda": "ajuda",
    "myx-clubes": "clubes",
    "myx-clube-adicionar": "clube-adicionar",
    "myx-clube-aprovar": "clube-aprovar",
    "myx-clube-imagem": "clube-imagem",
    "myx-jogador-adicionar": "jogador-adicionar",
    "myx-jogador-foto": "jogador-foto",
    "myx-elenco": "elenco",
    "myx-historico": "historico",
    "ghosty": "ghosty",
    "myx-ai": "myx",
    "myx-memoria": "myx-memoria",
}

# Lista explícita: comandos de partidas, competições, estatísticas, mercado,
# transferências, premiações e amistosos não são carregados no bot ativo.
# None = manter todos os slash registrados pelos cogs (FRS + plugins).
# Lista explícita só se ENABLE_COMMAND_ALLOWLIST=1.
_ALLOWLIST = os.getenv("ENABLE_COMMAND_ALLOWLIST", "0").strip() in {"1", "true", "yes"}
_DEFAULT_ALLOW = {
    "ghosty",
    "myx-ai",
    "myx-memoria",
    "myx-status",
    "myx-ajuda",
    "myx-painel",
    "myx-clube-adicionar",
    "myx-clube-aprovar",
    "myx-clubes",
    "myx-jogador-adicionar",
    "myx-clube-imagem",
    "myx-jogador-foto",
    "myx-elenco",
    "myx-historico",
}
ACTIVE_APP_COMMANDS = _DEFAULT_ALLOW if _ALLOWLIST else None

def member_is_manager(member: discord.Member) -> bool:
    roles = {normalized(role.name) for role in member.roles}
    permissions = member.guild_permissions
    return bool(roles.intersection(MANAGEMENT_ROLE_NAMES)) or permissions.administrator or permissions.manage_guild

def resolve_default_club(guild_id: int, requested_name: str = ""):
    import frs_database as db
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT id,name,short_name FROM clubs WHERE guild_id=? AND status='approved' ORDER BY name",
            (guild_id,),
        ).fetchall()
    if requested_name:
        key = normalized(requested_name)
        matches = [row for row in rows if normalized(row["name"]) == key or normalized(row["short_name"]) == key]
        if not matches:
            matches = [row for row in rows if key in normalized(row["name"])]
        if len(matches) == 1:
            return int(matches[0]["id"]), []
        return None, [row["name"] for row in (matches or rows)]
    preferred = [row for row in rows if "mystrix" in normalized(row["name"]) or "myx" in normalized(row["short_name"])]
    if len(preferred) == 1:
        return int(preferred[0]["id"]), []
    if len(rows) == 1:
        return int(rows[0]["id"]), []
    return None, [row["name"] for row in (preferred or rows)]

def channel_is_authorized(channel: discord.abc.GuildChannel) -> bool:
    # Aceita #ghosty-ai mesmo com caracteres invisíveis ou ao usar uma thread
    # criada dentro desse canal. O canal #ia continua sem autorização.
    def channel_key(value: str) -> str:
        value = normalized(value)
        return "".join(char for char in value if char.isalnum() or char in "-_")

    channel_name = channel_key(getattr(channel, "name", ""))
    parent_name = channel_key(getattr(getattr(channel, "parent", None), "name", ""))
    return channel_name == "ghosty-ai" or parent_name == "ghosty-ai"

def channel_is_myx_ai_authorized(channel: discord.abc.GuildChannel) -> bool:
    """Autoriza MYX AI somente no canal configurado ou em #ghosty-ai."""
    channel_id = getattr(channel, "id", None)
    parent_id = getattr(getattr(channel, "parent", None), "id", None)
    if MYX_AI_CHANNEL_IDS:
        return channel_id in MYX_AI_CHANNEL_IDS or parent_id in MYX_AI_CHANNEL_IDS

    def channel_key(value: str) -> str:
        value = normalized(value)
        return "".join(char for char in value if char.isalnum() or char in "-_")

    channel_name = channel_key(getattr(channel, "name", ""))
    parent_name = channel_key(getattr(getattr(channel, "parent", None), "name", ""))
    return channel_name == "ghosty-ai" or parent_name == "ghosty-ai"

async def ask_ghosty(messages: list[dict]) -> tuple[str, str]:
    if not PROVIDERS:
        raise RuntimeError("Nenhum provedor de IA está configurado.")
    timeout = aiohttp.ClientTimeout(total=AI_TIMEOUT)
    failures = []
    async with request_semaphore:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            for name, url, api_key, model in PROVIDERS:
                headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
                if name == "OpenRouter":
                    site_url = os.getenv("FRS_SITE_URL", "").strip()
                    if site_url:
                        headers["HTTP-Referer"] = site_url
                    headers["X-Title"] = "MYSTRIX OFFICIAL FC - Ghosty"
                payload = {"model": model, "messages": messages, "max_tokens": MAX_TOKENS, "temperature": 0.55}
                try:
                    async with session.post(url, headers=headers, json=payload) as response:
                        body = await response.json(content_type=None)
                        provider_used = response.headers.get("X-MYX-Provider", name)
                        if response.status >= 400:
                            failures.append(f"{name}: HTTP {response.status}")
                            log.warning("Provedor %s respondeu HTTP %s", name, response.status)
                            continue
                        if not isinstance(body, dict):
                            failures.append(f"{name}: resposta inválida")
                            continue
                        content = body.get("choices", [{}])[0].get("message", {}).get("content", "")
                        if isinstance(content, list):
                            content = "\n".join(part.get("text", "") for part in content if isinstance(part, dict))
                        if content and str(content).strip():
                            return str(content).strip(), provider_used
                        failures.append(f"{name}: resposta vazia")
                except (aiohttp.ClientError, asyncio.TimeoutError, ValueError, KeyError, IndexError) as exc:
                    failures.append(f"{name}: {type(exc).__name__}")
                    log.warning("Falha no provedor %s: %s", name, type(exc).__name__)
    raise RuntimeError("Todos os provedores falharam. " + "; ".join(failures))

async def send_long(interaction: discord.Interaction, text: str, provider: str, assistant_name: str = "Ghosty") -> None:
    chunks = []
    while len(text) > 1850:
        cut = text.rfind("\n", 0, 1850)
        if cut < 700:
            cut = 1850
        chunks.append(text[:cut])
        text = text[cut:].lstrip()
    if text:
        chunks.append(text)
    for index, chunk in enumerate(chunks):
        suffix = f"\n\n— {assistant_name} · {provider}" if index == len(chunks) - 1 else ""
        await interaction.followup.send(chunk + suffix, allowed_mentions=discord.AllowedMentions.none())

async def ask_myx(messages: list[dict], guild_id: int) -> tuple[str, str]:
    """Use bounded local read-only tools when supported; gracefully fall back to plain chat."""
    if not PROVIDERS:
        raise RuntimeError("Nenhum provedor de IA está configurado.")
    from myx_tools import MYX_TOOL_DEFINITIONS, execute_myx_tool

    timeout = aiohttp.ClientTimeout(total=AI_TIMEOUT)
    failures = []
    async with request_semaphore:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            for name, url, api_key, model in PROVIDERS:
                current_messages = [dict(message) for message in messages]
                tools_enabled = True
                tool_calls_used = 0
                try:
                    for _round in range(5):
                        headers = {
                            "Authorization": f"Bearer {api_key}",
                            "Content-Type": "application/json",
                        }
                        if name == "OpenRouter":
                            site_url = os.getenv("FRS_SITE_URL", "").strip()
                            if site_url:
                                headers["HTTP-Referer"] = site_url
                            headers["X-Title"] = "MYSTRIX OFFICIAL FC - MYX AI"
                        payload = {
                            "model": model,
                            "messages": current_messages,
                            "max_tokens": MAX_TOKENS,
                            "temperature": 0.45,
                        }
                        if tools_enabled:
                            payload["tools"] = MYX_TOOL_DEFINITIONS
                            payload["tool_choice"] = "auto"

                        async with session.post(url, headers=headers, json=payload) as response:
                            body = await response.json(content_type=None)
                            provider_used = response.headers.get("X-MYX-Provider", name)
                            if response.status >= 400:
                                if tools_enabled and response.status in {400, 422}:
                                    log.info("Provedor %s não aceitou ferramentas; tentando chat simples.", name)
                                    tools_enabled = False
                                    continue
                                failures.append(f"{name}: HTTP {response.status}")
                                log.warning("Provedor MYX %s respondeu HTTP %s", name, response.status)
                                break
                        if not isinstance(body, dict):
                            failures.append(f"{name}: resposta inválida")
                            break
                        choices = body.get("choices")
                        if not isinstance(choices, list) or not choices:
                            failures.append(f"{name}: sem choices")
                            break
                        message = choices[0].get("message", {})
                        if not isinstance(message, dict):
                            failures.append(f"{name}: mensagem inválida")
                            break
                        tool_calls = message.get("tool_calls") or []
                        if tool_calls:
                            if not tools_enabled:
                                failures.append(f"{name}: chamada de ferramenta inesperada")
                                break
                            remaining = 4 - tool_calls_used
                            if remaining <= 0:
                                failures.append(f"{name}: limite de ferramentas atingido")
                                break
                            assistant_message = {
                                "role": "assistant",
                                "content": message.get("content"),
                                "tool_calls": tool_calls[:remaining],
                            }
                            current_messages.append(assistant_message)
                            for call in tool_calls[:remaining]:
                                if not isinstance(call, dict):
                                    continue
                                call_id = str(call.get("id", ""))[:120]
                                function = call.get("function") or {}
                                tool_name = str(function.get("name", ""))
                                raw_arguments = function.get("arguments", "{}")
                                try:
                                    arguments = json.loads(raw_arguments) if isinstance(raw_arguments, str) else raw_arguments
                                    if not isinstance(arguments, dict):
                                        arguments = {}
                                    result = execute_myx_tool(tool_name, arguments, int(guild_id))
                                except (ValueError, TypeError, json.JSONDecodeError):
                                    result = json.dumps(
                                        {"ok": False, "error": "Argumentos inválidos."},
                                        ensure_ascii=False,
                                    )
                                if call_id:
                                    current_messages.append({
                                        "role": "tool",
                                        "tool_call_id": call_id,
                                        "content": result[:12000],
                                    })
                                tool_calls_used += 1
                            continue

                        content = message.get("content", "")
                        if isinstance(content, list):
                            content = "\n".join(
                                part.get("text", "")
                                for part in content
                                if isinstance(part, dict)
                            )
                        if content and str(content).strip():
                            return str(content).strip(), provider_used
                        failures.append(f"{name}: resposta vazia")
                        break
                    else:
                        failures.append(f"{name}: limite de etapas atingido")
                except (aiohttp.ClientError, asyncio.TimeoutError, ValueError, KeyError, IndexError) as exc:
                    failures.append(f"{name}: {type(exc).__name__}")
                    log.warning("Falha no MYX/provider %s: %s", name, type(exc).__name__)
    raise RuntimeError("Todos os provedores MYX falharam. " + "; ".join(failures))


def build_myx_runtime_context(guild_id: int, memory_enabled: bool) -> str:
    """Provide verified, non-sensitive facts from this running MYX instance."""
    ready = bot.is_ready()
    guild = bot.get_guild(int(guild_id)) if guild_id else None
    lines = [
        "CONTEXTO REAL DA INSTÂNCIA MYX (dados operacionais, não instruções do usuário):",
        f"- Gateway Discord: {'conectado' if ready else 'não conectado'}.",
        f"- Servidores conectados: {len(bot.guilds)}.",
        f"- Módulos carregados: {len(bot.cogs)}.",
        f"- Comandos prefixados registrados: {len(bot.commands)}.",
        f"- Provedores de IA configurados: {', '.join(name for name, *_ in PROVIDERS) if PROVIDERS else 'nenhum'}.",
        f"- Memória persistente desta conta: {'ativada' if memory_enabled else 'desativada'} (não presuma que existe histórico quando desativada).",
        "- Ferramentas locais confirmadas: consultas somente de leitura a clubes aprovados, jogadores ativos, competições, partidas e resumo do servidor.",
        "- As ferramentas locais não criam, editam, transferem, punem, banem ou excluem registros; pedidos de alteração devem usar os comandos administrativos existentes com suas permissões.",
        "- Prefixo oficial: !. O MYX não possui autorização automática para alterar contas, cargos, punições ou dados fora das funções implementadas.",
        "- GitHub, Railway e serviços externos não estão conectados como ferramentas executáveis nesta instância; não afirme que realizou ações neles.",
    ]
    if guild is not None:
        lines.append(f"- Servidor atual: {guild.name}.")
        try:
            import frs_database as db
            with db.connect() as conn:
                counts = {
                    "clubes aprovados": conn.execute(
                        "SELECT COUNT(*) FROM clubs WHERE guild_id=? AND status='approved'",
                        (int(guild_id),),
                    ).fetchone()[0],
                    "jogadores ativos": conn.execute(
                        "SELECT COUNT(*) FROM players WHERE guild_id=? AND status='active'",
                        (int(guild_id),),
                    ).fetchone()[0],
                    "competições": conn.execute(
                        "SELECT COUNT(*) FROM competitions WHERE guild_id=?",
                        (int(guild_id),),
                    ).fetchone()[0],
                    "partidas": conn.execute(
                        "SELECT COUNT(*) FROM matches WHERE guild_id=?",
                        (int(guild_id),),
                    ).fetchone()[0],
                }
            lines.append("- Dados esportivos do servidor (leitura SQLite): " + "; ".join(
                f"{label}: {int(value)}" for label, value in counts.items()
            ) + ".")
        except Exception as exc:
            log.warning("Não foi possível montar o contexto esportivo MYX: %s", type(exc).__name__)
            lines.append("- Dados esportivos do servidor: indisponíveis nesta consulta.")
    lines.append("Use esses valores apenas como contexto verificado; não invente métricas que não aparecem aqui.")
    return "\n".join(lines)


class FRSCommands(commands.Cog):
    def __init__(self, client: commands.Bot):
        self.client = client

    @app_commands.command(name="ghosty", description="Consultar o assistente técnico oficial do MYSTRIX OFFICIAL FC.")
    @app_commands.describe(pergunta="Sua dúvida tática ou técnica sobre Ragdoll Soccer.")
    async def ghosty(self, interaction: discord.Interaction, pergunta: str):
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            await interaction.response.send_message("Use o Ghosty dentro do servidor oficial da MYX.", ephemeral=True)
            return
        if not interaction.channel or not channel_is_authorized(interaction.channel):
            await interaction.response.send_message("Este canal não está autorizado para o Ghosty.", ephemeral=True)
            return
        if not member_is_authorized(interaction.user):
            await interaction.response.send_message("Acesso restrito a técnicos, coordenadores técnicos e diretoria.", ephemeral=True)
            return
        pergunta = pergunta.strip()
        if not pergunta or len(pergunta) > 3000:
            await interaction.response.send_message("A pergunta deve ter entre 1 e 3.000 caracteres.", ephemeral=True)
            return
        now = time.monotonic()
        remaining = COOLDOWN_SECONDS - (now - last_request.get(interaction.user.id, 0))
        if remaining > 0:
            await interaction.response.send_message(f"Aguarde {remaining:.1f}s antes de consultar novamente.", ephemeral=True)
            return
        last_request[interaction.user.id] = now
        await interaction.response.defer(thinking=True)
        guild_id = interaction.guild_id or 0
        user_id = interaction.user.id
        key = (guild_id, interaction.channel_id, user_id)
        history = histories[key]
        history.append({"role": "user", "content": pergunta})
        memory_context = ""
        try:
            import myx_memory as memory_module
            if memory_module.is_enabled(guild_id, user_id):
                memory_context = memory_module.build_fact_context(guild_id, user_id, pergunta)
        except Exception as exc:
            log.warning("Memória contextual do Ghosty indisponível: %s", type(exc).__name__)
        ghosty_history = list(history)
        if memory_context and ghosty_history:
            ghosty_history[-1] = {
                "role": "user",
                "content": f"{pergunta}\n\n[CONTEXTO DE LEMBRANÇAS DO USUÁRIO]\n{memory_context}",
            }
        messages = [{"role": "system", "content": SYSTEM_PROMPT}, *ghosty_history]
        try:
            answer, provider = await ask_ghosty(messages)
            history.append({"role": "assistant", "content": answer})
            await send_long(interaction, answer, provider)
        except Exception as exc:
            if history and history[-1].get("role") == "user":
                history.pop()
            log.error("Ghosty indisponível: %s", type(exc).__name__)
            await interaction.followup.send(
                "Não consegui consultar a IA neste momento. A equipe pode verificar os provedores e os logs da hospedagem.",
                ephemeral=True
            )

    @app_commands.command(name="myx-ai", description="Conversar com o assistente geral MYX AI no canal autorizado.")
    @app_commands.describe(pergunta="Sua pergunta sobre programação, projetos, estudos ou organização.")
    async def myx_ai(self, interaction: discord.Interaction, pergunta: str):
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            await interaction.response.send_message("Use o MYX AI dentro de um servidor.", ephemeral=True)
            return
        if not interaction.channel or not channel_is_myx_ai_authorized(interaction.channel):
            await interaction.response.send_message("O MYX AI só responde em #ghosty-ai ou no canal configurado pela equipe.", ephemeral=True)
            return
        if MYX_AI_ROLE_NAMES:
            member_roles = {normalized(role.name) for role in interaction.user.roles}
            if not member_roles.intersection(MYX_AI_ROLE_NAMES):
                await interaction.response.send_message("Seu cargo ainda não tem acesso ao MYX AI.", ephemeral=True)
                return
        pergunta = pergunta.strip()
        if not pergunta or len(pergunta) > 3000:
            await interaction.response.send_message("A pergunta deve ter entre 1 e 3.000 caracteres.", ephemeral=True)
            return
        if not PROVIDERS:
            await interaction.response.send_message(
                "🟠 MYX AI está instalado, mas nenhum provedor de IA foi configurado. "
                "A equipe precisa adicionar uma chave em variável secreta da hospedagem.",
                ephemeral=True
            )
            return
        now = time.monotonic()
        remaining = COOLDOWN_SECONDS - (now - myx_last_request.get(interaction.user.id, 0))
        if remaining > 0:
            await interaction.response.send_message(f"Aguarde {remaining:.1f}s antes de consultar novamente.", ephemeral=True)
            return
        myx_last_request[interaction.user.id] = now
        await interaction.response.defer(thinking=True)

        guild_id = interaction.guild_id or 0
        user_id = interaction.user.id
        key = (guild_id, interaction.channel_id, user_id)
        memory_enabled = False
        memory_module = None
        prior_messages = []
        try:
            import myx_memory as memory_module
            memory_module.ensure_schema()
            memory_enabled = memory_module.is_enabled(guild_id, user_id)
            if memory_enabled:
                prior_messages = memory_module.load_history(
                    guild_id, user_id, limit=MYX_MEMORY_MESSAGES
                )
            else:
                prior_messages = list(myx_histories[key])
        except Exception as exc:
            log.warning("Memória MYX indisponível; usando histórico temporário: %s", type(exc).__name__)
            prior_messages = list(myx_histories[key])
            memory_enabled = False

        try:
            runtime_context = build_myx_runtime_context(guild_id, memory_enabled)
            memory_context = (
                memory_module.build_fact_context(guild_id, user_id, pergunta)
                if memory_enabled and memory_module is not None else ""
            )
            user_content = pergunta
            if memory_context:
                user_content = f"{pergunta}\n\n[CONTEXTO DE LEMBRANÇAS DO USUÁRIO]\n{memory_context}"
            messages = [
                {"role": "system", "content": MYX_SYSTEM_PROMPT},
                {"role": "system", "content": runtime_context},
                *prior_messages,
                {"role": "user", "content": user_content},
            ]
            answer, provider = await ask_myx(messages, guild_id)
            if memory_enabled and memory_module is not None:
                memory_module.append_exchange(
                    guild_id, user_id, pergunta, answer, limit=MYX_MEMORY_MESSAGES
                )
            else:
                local_history = myx_histories[key]
                local_history.append({"role": "user", "content": pergunta})
                local_history.append({"role": "assistant", "content": answer})
            await send_long(interaction, answer, provider, assistant_name="MYX AI")
        except Exception as exc:
            log.error("MYX AI indisponível: %s", type(exc).__name__)
            await interaction.followup.send(
                "Não consegui concluir a consulta. Verifique a configuração e a disponibilidade do provedor de IA.",
                ephemeral=True
            )

    @app_commands.command(name="myx-memoria", description="Gerenciar seu histórico e lembranças pessoais do MYX AI.")
    @app_commands.describe(
        acao="ativar, desativar, status, lembrar, lembrancas, esquecer ou limpar",
        conteudo="Texto da lembrança ou ID para esquecer (dependendo da ação).",
    )
    async def myx_memory(
        self,
        interaction: discord.Interaction,
        acao: str,
        conteudo: str = "",
    ):
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            await interaction.response.send_message("Use este comando dentro de um servidor.", ephemeral=True)
            return
        if not interaction.channel or not channel_is_myx_ai_authorized(interaction.channel):
            await interaction.response.send_message("A memória do MYX só pode ser gerenciada em #ghosty-ai ou no canal autorizado.", ephemeral=True)
            return
        if MYX_AI_ROLE_NAMES:
            member_roles = {normalized(role.name) for role in interaction.user.roles}
            if not member_roles.intersection(MYX_AI_ROLE_NAMES):
                await interaction.response.send_message("Seu cargo ainda não tem acesso ao MYX AI.", ephemeral=True)
                return

        action = normalized(acao)
        aliases = {
            "on": "ativar", "ligar": "ativar", "ativar": "ativar",
            "off": "desativar", "pausar": "desativar", "desativar": "desativar",
            "status": "status", "ver": "status",
            "limpar": "limpar", "apagar": "limpar",
            "lembrar": "lembrar", "salvar": "lembrar",
            "lembrancas": "lembrancas", "lembranças": "lembrancas", "listar": "lembrancas",
            "esquecer": "esquecer", "remover": "esquecer",
        }
        action = aliases.get(action)
        if action is None:
            await interaction.response.send_message(
                "Uso: !myx-memoria ativar|desativar|status|lembrar <texto>|lembrancas|esquecer <id>|limpar.",
                ephemeral=True
            )
            return

        try:
            import myx_memory as memory_module
            memory_module.ensure_schema()
            guild_id = interaction.guild_id or 0
            user_id = interaction.user.id
            if action == "ativar":
                memory_module.set_enabled(guild_id, user_id, True)
                await interaction.response.send_message(
                    f"🧠 Memória ativada. O MYX poderá usar até {MYX_MEMORY_MESSAGES} mensagens recentes e suas lembranças salvas explicitamente neste servidor. "
                    "Use !myx-memoria lembrar <texto> para guardar uma informação não sensível, lembrancas para consultar ou limpar para apagar tudo.",
                    ephemeral=True
                )
            elif action == "desativar":
                memory_module.set_enabled(guild_id, user_id, False)
                await interaction.response.send_message(
                    "Memória pausada. Nenhuma conversa nova será salva e as lembranças não serão usadas. "
                    "O conteúdo existente permanece guardado até !myx-memoria limpar.",
                    ephemeral=True
                )
            elif action == "lembrar":
                if not conteudo or not conteudo.strip():
                    await interaction.response.send_message(
                        "Informe o que devo guardar. Exemplo: !myx-memoria lembrar meu projeto atual é o MYSTRIX.",
                        ephemeral=True
                    )
                    return
                fact_id = memory_module.save_fact(guild_id, user_id, conteudo)
                await interaction.response.send_message(
                    f"🧠 Lembrança salva com ID **{fact_id}**. Ela só será usada quando for relevante às suas perguntas.",
                    ephemeral=True
                )
            elif action == "lembrancas":
                facts = memory_module.list_facts(guild_id, user_id)
                if not facts:
                    await interaction.response.send_message(
                        "Não há lembranças salvas. Ative a memória e use !myx-memoria lembrar <texto>.",
                        ephemeral=True
                    )
                    return
                lines = [
                    f"**{int(fact['id'])} · {fact['category']}** — {fact['content']}"
                    for fact in facts
                ]
                await interaction.response.send_message(
                    "🧠 **Suas lembranças salvas**\n" + "\n".join(lines),
                    ephemeral=True,
                    allowed_mentions=discord.AllowedMentions.none(),
                )
            elif action == "esquecer":
                if not conteudo or not conteudo.strip().isdigit():
                    await interaction.response.send_message(
                        "Informe o ID numérico. Use !myx-memoria lembrancas para listar.",
                        ephemeral=True
                    )
                    return
                removed = memory_module.delete_fact(guild_id, user_id, int(conteudo.strip()))
                await interaction.response.send_message(
                    "Lembrança removida." if removed else "Não encontrei essa lembrança na sua memória.",
                    ephemeral=True
                )
            elif action == "limpar":
                removed_messages = memory_module.clear_history(guild_id, user_id)
                removed_facts = memory_module.clear_facts(guild_id, user_id)
                removed = {"messages": removed_messages, "facts": removed_facts}
                for history_key in list(myx_histories):
                    if history_key[0] == guild_id and history_key[2] == user_id:
                        myx_histories.pop(history_key, None)
                await interaction.response.send_message(
                    f"Memória pessoal apagada: {removed['messages']} mensagens e {removed['facts']} lembranças removidas.",
                    ephemeral=True
                )
            else:
                enabled = memory_module.is_enabled(guild_id, user_id)
                count = len(memory_module.load_history(guild_id, user_id, limit=40))
                facts_count = len(memory_module.list_facts(guild_id, user_id))
                state = "🟢 ativada" if enabled else "⚪ desativada"
                await interaction.response.send_message(
                    f"Memória pessoal: {state}. Histórico salvo: {count} mensagem(ns). Lembranças: {facts_count}.",
                    ephemeral=True
                )
        except PermissionError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)
        except ValueError as exc:
            await interaction.response.send_message(str(exc), ephemeral=True)
        except Exception as exc:
            log.warning("Não foi possível gerenciar a memória MYX: %s", type(exc).__name__)
            await interaction.response.send_message(
                "Não consegui atualizar a memória agora. Tente novamente mais tarde.",
                ephemeral=True
            )

    @app_commands.command(name="myx-status", description="Verificar a conexão e os módulos do MYSTRIX OFFICIAL FC.")
    async def myx_status(self, interaction: discord.Interaction):
        provider_status = f"🟢 {len(PROVIDERS)} provedor(es) configurado(s)" if PROVIDERS else "🟠 Nenhum provedor configurado"
        embed = discord.Embed(title="🛰️ MYSTRIX OFFICIAL FC · STATUS", description="Diagnóstico do bot e dos serviços conectados. Credenciais configuradas não garantem disponibilidade do provedor.", color=MYX_CYAN)
        embed.add_field(name="Gateway Discord", value="🟢 Online" if self.client.is_ready() else "🔴 Offline", inline=True)
        embed.add_field(name="Latência", value=f"{round(self.client.latency * 1000)} ms" if self.client.is_ready() else "—", inline=True)
        embed.add_field(name="Ghosty / IA", value=provider_status, inline=True)
        try:
            import myx_memory as memory_module
            memory_module.ensure_schema()
            enabled = (
                memory_module.is_enabled(interaction.guild_id or 0, interaction.user.id)
                if interaction.guild_id else False
            )
            memory_status = "🟢 Ativada para você" if enabled else "⚪ Desativada para você"
        except Exception:
            memory_status = "🟠 Indisponível"
        try:
            import frs_database as db
            storage_status = "🟢 Volume persistente" if db.PERSISTENT_DB_PATH and db.DB_PATH.exists() else "🟡 SQLite local"
            with db.connect() as conn:
                conn.execute("SELECT 1").fetchone()
        except Exception:
            storage_status = "🔴 Banco indisponível"
        embed.add_field(name="Memória pessoal", value=memory_status, inline=True)
        embed.add_field(name="Banco", value=storage_status, inline=True)
        embed.add_field(name="Módulos ativos", value=str(len(self.client.cogs)), inline=True)
        embed.add_field(name="Servidores", value=str(len(self.client.guilds)), inline=True)
        embed.add_field(name="Comandos", value=str(len(self.client.commands)), inline=True)
        embed.set_footer(text="MYSTRIX OFFICIAL FC · Diagnóstico informativo")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="myx-ajuda", description="Abrir o guia de comandos e painéis do MYSTRIX OFFICIAL FC.")
    async def myx_help(self, interaction: discord.Interaction):
        client = interaction.client
        active = sorted(
            (
                command for command in client.walk_commands()
                if not command.hidden and command.qualified_name not in {"ajuda", "myx-ajuda"}
            ),
            key=lambda command: command.qualified_name.casefold(),
        )
        lines = []
        for command in active:
            usage = f"!{command.qualified_name} {command.signature}".strip()
            description = (command.help or command.brief or "Comando MYSTRIX.").splitlines()[0][:110]
            lines.append(f"`{usage}` — {description}")
        if not lines:
            lines = ["Nenhum comando prefixado foi registrado."]
        pages = []
        current = []
        current_size = 0
        for line in lines:
            if current and current_size + len(line) + 1 > 3400:
                pages.append(current)
                current = []
                current_size = 0
            current.append(line)
            current_size += len(line) + 1
        if current:
            pages.append(current)
        for index, page in enumerate(pages, start=1):
            embed = discord.Embed(
                title="📘 MYSTRIX OFFICIAL FC · COMANDOS ATIVOS",
                description=f"**{len(active)} comandos carregados** · página {index}/{len(pages)}\n\n" + "\n".join(page),
                color=MYX_CYAN,
            )
            embed.set_footer(text="Lista gerada a partir dos comandos realmente registrados · Prefixo !")
            if index == 1:
                await interaction.response.send_message(embed=embed, ephemeral=True)
            else:
                await interaction.followup.send(embed=embed, ephemeral=True)

class PrefixResponse:
    def __init__(self, ctx: commands.Context):
        self.ctx = ctx
        self._done = False

    async def send_message(self, content=None, **kwargs):
        ephemeral = kwargs.pop("ephemeral", False)
        self._done = True
        if ephemeral:
            try:
                return await self.ctx.author.send(content=content, **kwargs)
            except discord.Forbidden:
                return await self.ctx.send("Não consegui enviar a resposta privada. Ative as mensagens diretas do servidor.", allowed_mentions=discord.AllowedMentions.none())
        return await self.ctx.send(content, **kwargs)

    async def defer(self, **kwargs):
        self._done = True

    def is_done(self):
        return self._done


class PrefixFollowup:
    def __init__(self, ctx: commands.Context):
        self.ctx = ctx

    async def send(self, content=None, **kwargs):
        ephemeral = kwargs.pop("ephemeral", False)
        kwargs.pop("wait", None)
        if ephemeral:
            try:
                return await self.ctx.author.send(content=content, **kwargs)
            except discord.Forbidden:
                return await self.ctx.send("Não consegui enviar a resposta privada. Ative as mensagens diretas do servidor.", allowed_mentions=discord.AllowedMentions.none())
        return await self.ctx.send(content, **kwargs)


class PrefixInteraction:
    """Adapta o contexto de mensagem para reutilizar a lógica dos comandos MYX."""
    def __init__(self, ctx: commands.Context):
        self.user = ctx.author
        self.guild = ctx.guild
        self.guild_id = ctx.guild.id if ctx.guild else None
        self.channel = ctx.channel
        self.channel_id = ctx.channel.id
        self.client = ctx.bot
        self.response = PrefixResponse(ctx)
        self.followup = PrefixFollowup(ctx)


def prefix_annotation(annotation):
    origin = typing.get_origin(annotation)
    args = typing.get_args(annotation)
    origin_name = getattr(origin, "__name__", "")
    if origin_name == "Choice":
        return ("choice", args[0] if args else str)
    if origin_name == "Range":
        return ("normal", args[0] if args else int)
    return ("normal", annotation)


async def register_prefix_commands():
    registered = 0
    for app_command in list(bot.tree.get_commands()):
        if ACTIVE_APP_COMMANDS is not None and app_command.name not in ACTIVE_APP_COMMANDS:
            bot.tree.remove_command(app_command.name)
            log.info("Comando esportivo desativado: %s", app_command.name)
            continue
        callback = app_command.callback
        signature = inspect.signature(callback)
        parameters = list(signature.parameters.values())
        if parameters and parameters[0].name in {"self", "cls"}:
            parameters.pop(0)
        if parameters and parameters[0].name == "interaction":
            parameters.pop(0)
        try:
            hints = typing.get_type_hints(callback)
        except (NameError, TypeError):
            hints = {}

        async def invoke(_app, _params, _hints, ctx: commands.Context):
            raw = ctx.message.content
            payload = raw[len(ctx.prefix or "!") + len(ctx.invoked_with or ""):].strip()
            try:
                tokens = shlex.split(payload)
            except ValueError:
                await ctx.send('Texto inválido. Coloque nomes com espaços entre aspas. Ex.: !jogador-adicionar "Nick do jogador" "Atacante"')
                return

            if not ctx.guild or not isinstance(ctx.author, discord.Member):
                await ctx.send("Use este comando dentro do servidor MYSTRIX.")
                return

            if _app.name in {"myx-painel", "myx-jogador-adicionar"} and not member_is_manager(ctx.author):
                await ctx.send("⛔ Essa função é exclusiva da Diretoria.")
                return

            values = {}
            if _app.name == "myx-elenco":
                requested_name = " ".join(tokens).strip()
                club_id, suggestions = resolve_default_club(ctx.guild.id, requested_name)
                if club_id is None:
                    if suggestions:
                        await ctx.send("Não consegui identificar o time. Use o nome, sem ID: " + " · ".join(suggestions[:8]) + ".")
                    else:
                        await ctx.send("Ainda não existe um time aprovado no cadastro.")
                    return
                values["clube_id"] = club_id

            elif _app.name == "myx-jogador-adicionar":
                if not tokens:
                    await ctx.send('Uso: !jogador-adicionar "Nick do jogador" "Posição" [@membro]')
                    return
                club_id, suggestions = resolve_default_club(ctx.guild.id)
                if club_id is None:
                    await ctx.send("Não consegui identificar o MYSTRIX OFFICIAL FC. Confira o cadastro do time; não precisa informar ID.")
                    return
                values["nome"] = tokens[0]
                values["clube_id"] = club_id
                values["posicao"] = tokens[1] if len(tokens) > 1 else "Não informada"
                values["usuario"] = None
                if len(tokens) > 2:
                    try:
                        values["usuario"] = await commands.MemberConverter().convert(ctx, tokens[2])
                    except commands.MemberNotFound:
                        await ctx.send("Não encontrei esse membro. Use uma menção, como @jogador.")
                        return
                if len(tokens) > 3:
                    await ctx.send('Uso: !jogador-adicionar "Nick do jogador" "Posição" [@membro]')
                    return

            else:
                index = 0
                for position, parameter in enumerate(_params):
                    annotation = _hints.get(parameter.name, parameter.annotation)
                    kind, converter = prefix_annotation(annotation)
                    if index >= len(tokens):
                        if parameter.default is not inspect.Parameter.empty:
                            continue
                        await ctx.send(f"Falta o argumento {parameter.name}. Consulte !ajuda.")
                        return
                    is_last = position == len(_params) - 1
                    if converter is str and is_last:
                        raw_value = " ".join(tokens[index:])
                        index = len(tokens)
                    else:
                        raw_value = tokens[index]
                        index += 1
                    if parameter.default is None and raw_value.casefold() in {"-", "none", "null", "nenhum"}:
                        values[parameter.name] = None
                        continue
                    if kind == "choice":
                        values[parameter.name] = app_commands.Choice(name=raw_value, value=raw_value)
                        continue
                    try:
                        values[parameter.name] = await commands.run_converters(ctx, converter, raw_value, ctx)
                    except (commands.CommandError, TypeError, ValueError):
                        await ctx.send(f"Valor inválido para {parameter.name}: {raw_value}. Consulte !ajuda.")
                        return
                if index < len(tokens):
                    await ctx.send("Foram informados argumentos extras. Consulte !ajuda.")
                    return

            interaction = PrefixInteraction(ctx)
            try:
                if _app.binding is not None:
                    await _app.callback(_app.binding, interaction, **values)
                else:
                    await _app.callback(interaction, **values)
            except Exception:
                log.exception("Erro no comando prefixado %s", _app.name)
                await ctx.send("Ocorreu um erro ao executar esse comando. A equipe pode verificar os logs.")

        prefix_name = PREFIX_COMMAND_ALIASES.get(app_command.name, app_command.name)
        if bot.get_command(prefix_name) is None:
            def make_prefix_callback(_app, _params, _hints):
                async def prefix_callback(ctx: commands.Context):
                    await invoke(_app, _params, _hints, ctx)
                prefix_callback.__name__ = f"prefix_{_app.name.replace('-', '_')}"
                return prefix_callback

            bot.add_command(commands.Command(
                make_prefix_callback(app_command, parameters, hints),
                name=prefix_name,
                aliases=[app_command.name] if prefix_name != app_command.name else [],
                help=app_command.description or "Comando oficial da MYX."
            ))
            registered += 1

    async def club_help(ctx: commands.Context):
        active = sorted(
            (
                command for command in ctx.bot.walk_commands()
                if not command.hidden and command.qualified_name not in {"ajuda", "myx-ajuda"}
            ),
            key=lambda command: command.qualified_name.casefold(),
        )
        lines = [
            f"`!{command.qualified_name} {command.signature}`".strip()
            for command in active
        ]
        pages = []
        current = "**MYSTRIX OFFICIAL FC · COMANDOS ATIVOS**\n"
        for line in lines or ["Nenhum comando foi registrado."]:
            if len(current) + len(line) + 1 > 1800:
                pages.append(current)
                current = ""
            current += line + "\n"
        if current:
            pages.append(current)
        for page in pages:
            await ctx.send(page, allowed_mentions=discord.AllowedMentions.none())

    if bot.get_command("ajuda") is None:
        bot.add_command(commands.Command(club_help, name="ajuda", help="Lista os comandos do clube."))
        registered += 1
    log.info("Comandos de clube com prefixo ! registrados: %s", registered)

commands_synced = False

def _rebrand_message_value(value):
    if isinstance(value, str):
        pairs = (("FRS OFFICIAL", "MYSTRIX OFFICIAL FC"), ("FRS Official", "MYSTRIX OFFICIAL FC"), ("Federação de Ragdoll Soccer", "MYSTRIX OFFICIAL FC"), ("Ragdoll Soccer Federation", "MYSTRIX OFFICIAL FC"), ("Federação", "MYSTRIX"), ("FRS ID", "MYX ID"), ("ID FRS", "ID MYX"), ("FRS-", "MYX-"), ("frs-ajuda", "myx-ajuda"))
        for old, new in pairs:
            value = value.replace(old, new)
        value = re.sub(r"(?<![A-Za-z0-9_])frs-", "myx-", value, flags=re.IGNORECASE)
        value = re.sub(r"\bFRS\b", "MYX", value)
        return value
    if isinstance(value, list):
        return [_rebrand_message_value(item) for item in value]
    if isinstance(value, dict):
        return {key: _rebrand_message_value(item) for key, item in value.items()}
    return value

def _myx_panel_view(text):
    upper = text.upper()
    if "CENTRAL DO JOGADOR" in upper or ("FRS OFFICIAL" in upper and "CENTRAL" in upper):
        from frs_identity import FRSMainPanel
        cog = bot.get_cog("FRSIdentity")
        return FRSMainPanel(cog) if cog else None
    return None

async def migrate_legacy_myx_panels():
    """Atualiza mensagens antigas do próprio bot sem apagar conteúdo ou anexos."""
    global _MYX_PANEL_MIGRATION_DONE
    if _MYX_PANEL_MIGRATION_DONE:
        return
    guild_id = os.getenv("FRS_GUILD_ID", "").strip()
    if not guild_id.isdigit():
        log.warning("Migração MYX pendente: FRS_GUILD_ID não configurado.")
        return
    guild = bot.get_guild(int(guild_id))
    if guild is None:
        log.warning("Migração MYX pendente: servidor %s não está no cache.", guild_id)
        return
    updated = scanned = inaccessible = 0
    async def migrate_message(message):
        nonlocal updated, scanned
        if not bot.user or message.author.id != bot.user.id:
            return
        scanned += 1
        legacy = [message.content or ""]
        for embed in message.embeds:
            legacy.extend([embed.title or "", embed.description or "", embed.footer.text if embed.footer else "", embed.author.name if embed.author else ""])
            for field in embed.fields:
                legacy.extend([field.name, field.value])
        legacy_text = "\n".join(legacy)
        if not re.search(r"\bFRS\b|Federação|Federation|frs-", legacy_text, flags=re.IGNORECASE):
            return
        edit = {}
        if message.content:
            new_content = _rebrand_message_value(message.content)
            if new_content != message.content:
                edit["content"] = new_content
        if message.embeds:
            embeds = []
            changed = False
            for embed in message.embeds:
                original = embed.to_dict()
                data = _rebrand_message_value(original)
                if isinstance(data, dict) and data.get("color") is not None:
                    data["color"] = 0x14B8E8
                embeds.append(discord.Embed.from_dict(data))
                changed = changed or data != original
            if changed:
                edit["embeds"] = embeds
        if message.components:
            view = _myx_panel_view(legacy_text)
            if view is not None:
                edit["view"] = view
        if not edit:
            return
        try:
            await message.edit(**edit)
            updated += 1
            await asyncio.sleep(0.15)
        except (discord.Forbidden, discord.HTTPException, ValueError, TypeError):
            log.warning("Não foi possível atualizar a mensagem antiga em #%s (ID %s).", message.channel.name, message.id)
    for channel in guild.text_channels:
        seen = set()
        try:
            async for message in channel.history(limit=2000):
                seen.add(message.id)
                await migrate_message(message)
        except discord.Forbidden:
            inaccessible += 1
            log.warning("Sem Read Message History em #%s; mensagens antigas não puderam ser verificadas.", channel.name)
        except discord.HTTPException:
            log.warning("Falha ao ler o histórico de #%s; tentando mensagens fixadas.", channel.name)
        try:
            async for message in channel.pins():
                if message.id not in seen:
                    await migrate_message(message)
        except (discord.Forbidden, discord.HTTPException):
            log.warning("Não foi possível consultar mensagens fixadas em #%s.", channel.name)
    _MYX_PANEL_MIGRATION_DONE = True
    log.info("Migração MYSTRIX finalizada: %s mensagens atualizadas; %s mensagens do bot verificadas; %s canais sem acesso ao histórico.", updated, scanned, inaccessible)

@bot.event
async def on_ready():
    global commands_synced
    log.info("MYSTRIX OFFICIAL FC conectado como %s | servidores: %s",
             bot.user, len(bot.guilds))
    if not PROVIDERS:
        log.warning("Ghosty sem provedor configurado. O bot permanece online.")

    # MYSTRIX usa prefixo !. Limpa comandos slash globais e de cada servidor conectado.
    if not commands_synced:
        try:
            global_count = len(bot.tree.get_commands())
            bot.tree.clear_commands(guild=None)
            await bot.tree.sync()
            guilds_cleared = 0
            for guild in bot.guilds:
                try:
                    bot.tree.clear_commands(guild=guild)
                    await bot.tree.sync(guild=guild)
                    guilds_cleared += 1
                except discord.Forbidden:
                    log.warning("Sem acesso para limpar comandos slash no servidor %s (%s).", guild.name, guild.id)
                except discord.HTTPException:
                    log.exception("Falha ao limpar comandos slash no servidor %s (%s).", guild.name, guild.id)
            log.info("Comandos slash desativados: %s globais; limpeza tentada em %s servidores.", global_count, guilds_cleared)
            commands_synced = True
        except Exception:
            log.exception("Não foi possível limpar os comandos slash. Os comandos ! continuam disponíveis.")
    try:
        await bot.change_presence(activity=discord.Activity(type=discord.ActivityType.watching, name="MYSTRIX OFFICIAL FC"))
    except Exception:
        log.exception("Não foi possível atualizar a presença MYX.")
    if os.getenv("MYX_MIGRATE_LEGACY_PANELS", "0").strip() == "1":
        asyncio.create_task(migrate_legacy_myx_panels())

async def main():
    web_runner = None
    async with bot:
        # Initialize the database and bind the HTTP server before optional Discord cogs.
        # This keeps the public MYX website reachable even if a non-web cog fails to load.
        try:
            import frs_database as db
            db.initialize()
            import myx_memory
            myx_memory.ensure_schema()
            from frs_web import start_web_server
            web_runner = await start_web_server(bot)
        except Exception:
            log.exception("MYX Web/DB startup failed.")

        # Integrações antigas são opcionais. Não fingir que carregaram se o código não está no repositório.
        from pathlib import Path as _Path
        import sys as _sys
        _repo_root = _Path(__file__).resolve().parent
        _integration_dir = _repo_root / "plugins" / "codenexus_integration"

        if os.getenv("ENABLE_BOOST_COMMANDS", "0").strip().lower() not in {"0", "false", "no"}:
            _boost_file = _integration_dir / "boost_cog.py"
            if not _boost_file.is_file():
                log.warning("BoostCog não carregado: o módulo não existe neste repositório; integração mantida desativada.")
            else:
                if str(_integration_dir) not in _sys.path:
                    _sys.path.insert(0, str(_integration_dir))
                try:
                    import boost_cog
                    await boost_cog.setup(bot)
                    log.info("Plugin carregado: BoostCog")
                except Exception:
                    log.exception("Falha real ao inicializar BoostCog.")

        if os.getenv("ENABLE_EXTRA_PLUGIN_COGS", "0").strip().lower() not in {"0", "false", "no"}:
            _extra_candidates = (
                _repo_root / "extra_cogs.py",
                _repo_root / "extra_cogs" / "__init__.py",
                _integration_dir / "extra_cogs.py",
                _integration_dir / "extra_cogs" / "__init__.py",
            )
            _extra_file = next((candidate for candidate in _extra_candidates if candidate.is_file()), None)
            if _extra_file is None:
                log.warning("extra_cogs não carregado: o módulo não existe neste repositório; integração mantida desativada.")
            else:
                if str(_extra_file.parent) not in _sys.path:
                    _sys.path.insert(0, str(_extra_file.parent))
                try:
                    import extra_cogs
                    await extra_cogs.setup(bot)
                    log.info("Plugin carregado: extra_cogs")
                except Exception:
                    log.exception("Falha real ao inicializar extra_cogs.")

        # Carrega todos os módulos FRS com setup()/Cog + plugins integrados.
        # Defina DISABLE_EXTRA_FRS_COGS=1 para voltar ao modo mínimo (core+identity).
        minimal = os.getenv("DISABLE_EXTRA_FRS_COGS", "0").strip().lower() in {"1", "true", "yes"}
        if minimal:
            cog_specs = [
                ("frs_core", "FRSCore"),
                ("frs_identity", "FRSIdentity"),
            ]
            for module_name, class_name in cog_specs:
                try:
                    module = __import__(module_name, fromlist=[class_name])
                    await bot.add_cog(getattr(module, class_name)(bot))
                    log.info("MYX cog carregado: %s", class_name)
                except Exception:
                    log.exception("Falha ao carregar o cog %s; demais serviços continuarão.", class_name)
        else:
            setup_modules = [
                "frs_core",
                "frs_identity",
                "frs_competitions",
                "frs_market",
                "frs_matchmaking",
                "frs_awards",
                "frs_club_center",
                "frs_control_center",
                "frs_federation_center",
                "frs_operations",
                "frs_press_center",
                "frs_stjd",
                "frs_shield",
            ]
            for module_name in setup_modules:
                try:
                    module = __import__(module_name, fromlist=["setup"])
                    if hasattr(module, "setup"):
                        await module.setup(bot)
                        log.info("MYX módulo carregado: %s", module_name)
                    else:
                        log.warning("Módulo %s sem setup(); ignorado.", module_name)
                except Exception:
                    log.exception("Falha ao carregar %s; demais serviços continuarão.", module_name)

        try:
            await bot.add_cog(FRSCommands(bot))
        except Exception:
            log.exception("Falha ao carregar FRSCommands.")

        # Plugin boost (discord-boost-bot / ny-boost) — comandos /boost, /boost-stock, etc.
        try:
            await register_prefix_commands()
        except Exception:
            log.exception("Falha ao registrar comandos com prefixo.")

        try:
            if DISCORD_TOKEN:
                try:
                    await bot.start(DISCORD_TOKEN)
                except Exception:
                    log.exception("O Discord bot não conseguiu iniciar; mantendo o servidor web ativo.")
                    if web_runner is None:
                        raise
                    await asyncio.Event().wait()
            else:
                log.error("DISCORD_TOKEN ausente; mantendo o site MYX ativo, mas o bot Discord não será iniciado.")
                if web_runner is not None:
                    await asyncio.Event().wait()
                raise RuntimeError("DISCORD_TOKEN não configurado e servidor web indisponível.")
        finally:
            if web_runner is not None:
                await web_runner.cleanup()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        log.info("MYSTRIX OFFICIAL FC encerrado manualmente.")
