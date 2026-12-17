from __future__ import annotations

import asyncio
import logging
import inspect
import functools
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

def provider_chain() -> list[tuple[str, str, str, str]]:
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
last_request: dict[int, float] = {}
request_semaphore = asyncio.Semaphore(2)

intents = discord.Intents.default()
intents.guilds = True
intents.message_content = True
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
}

# Lista explícita: comandos de partidas, competições, estatísticas, mercado,
# transferências, premiações e amistosos não são carregados no bot ativo.
# None = manter todos os slash registrados pelos cogs (FRS + plugins).
# Lista explícita só se ENABLE_COMMAND_ALLOWLIST=1.
_ALLOWLIST = os.getenv("ENABLE_COMMAND_ALLOWLIST", "0").strip() in {"1", "true", "yes"}
_DEFAULT_ALLOW = {
    "ghosty",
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
                            return str(content).strip(), name
                        failures.append(f"{name}: resposta vazia")
                except (aiohttp.ClientError, asyncio.TimeoutError, ValueError, KeyError, IndexError) as exc:
                    failures.append(f"{name}: {type(exc).__name__}")
                    log.warning("Falha no provedor %s: %s", name, type(exc).__name__)
    raise RuntimeError("Todos os provedores falharam. " + "; ".join(failures))

async def send_long(interaction: discord.Interaction, text: str, provider: str) -> None:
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
        suffix = f"\n\n— Ghosty · {provider}" if index == len(chunks) - 1 else ""
        await interaction.followup.send(chunk + suffix, allowed_mentions=discord.AllowedMentions.none())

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
        key = (interaction.guild_id or 0, interaction.channel_id, interaction.user.id)
        history = histories[key]
        history.append({"role": "user", "content": pergunta})
        messages = [{"role": "system", "content": SYSTEM_PROMPT}, *list(history)]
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

    @app_commands.command(name="myx-status", description="Verificar a conexão e os módulos do MYSTRIX OFFICIAL FC.")
    async def myx_status(self, interaction: discord.Interaction):
        provider_status = f"🟢 {len(PROVIDERS)} provedor(es) configurado(s)" if PROVIDERS else "🟠 Nenhum provedor configurado"
        embed = discord.Embed(title="🛰️ MYSTRIX OFFICIAL FC · STATUS", description="Diagnóstico do bot e dos serviços conectados. Credenciais configuradas não garantem disponibilidade do provedor.", color=MYX_CYAN)
        embed.add_field(name="Gateway Discord", value="🟢 Online" if self.client.is_ready() else "🔴 Offline", inline=True)
        embed.add_field(name="Latência", value=f"{round(self.client.latency * 1000)} ms" if self.client.is_ready() else "—", inline=True)
        embed.add_field(name="Ghosty / IA", value=provider_status, inline=True)
        embed.add_field(name="Módulos ativos", value=str(len(self.client.cogs)), inline=True)
        embed.add_field(name="Servidores", value=str(len(self.client.guilds)), inline=True)
        embed.add_field(name="Comandos", value=str(len(self.client.commands)), inline=True)
        embed.set_footer(text="MYSTRIX OFFICIAL FC · Status informativo")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="myx-ajuda", description="Abrir o guia de comandos e painéis do MYSTRIX OFFICIAL FC.")
    async def myx_help(self, interaction: discord.Interaction):
        embed = discord.Embed(
            title="📘 MYSTRIX OFFICIAL FC · CENTRAL DE COMANDOS",
            description="Guia rápido dos comandos disponíveis. Os painéis são o caminho recomendado para os integrantes.",
            color=MYX_CYAN,
        )
        embed.add_field(name="👤 CLUBE & JOGADORES", value="!painel · !clubes · !clube-adicionar · !clube-aprovar · !jogador-adicionar · !clube-imagem · !jogador-foto · !elenco · !historico", inline=False)
        embed.add_field(name="🛡️ MODERAÇÃO", value="!myx-modhelp · !myx-painel-mod · !myx-painel-denuncia · !myx-denunciar · !myx-warn · !myx-timeout · !myx-kick · !myx-ban", inline=False)
        embed.add_field(name="🧠 ASSISTENTE", value="Use !ghosty no canal autorizado e com um cargo habilitado.", inline=False)
        embed.add_field(name="🔐 PERMISSÕES", value="Comandos de gestão exigem os cargos autorizados. Ações administrativas e dados sensíveis permanecem restritos.", inline=False)
        embed.set_footer(text="MYSTRIX OFFICIAL FC · BUILT ON DISCIPLINE")
        await interaction.response.send_message(embed=embed, ephemeral=True)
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
        await ctx.send(
            "**MYSTRIX OFFICIAL FC · COMANDOS**\n"
            "`!painel` — publicar a central do jogador (Diretoria).\n"
            "`!elenco` — consultar o elenco, sem informar ID.\n"
            '`!jogador-adicionar "Nick" "Posição" [@membro]` — cadastrar jogador (Diretoria).\n'
            "`!historico` — consultar ações administrativas.\n"
            "`!ghosty pergunta` — consultar o assistente técnico no canal autorizado.\n"
            "`!status` — verificar o bot.\n"
            "`!ajuda` — mostrar esta lista."
        )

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

    # O application_id só está disponível depois que o cliente autentica
    # e conecta ao Gateway. Sincronizar aqui evita MissingApplicationID.
    if not commands_synced:
        try:
            guild_id = os.getenv("FRS_GUILD_ID", "").strip()
            names = sorted({c.name for c in bot.tree.get_commands()})
            log.info("Slash na árvore antes do sync (%s): %s", len(names), ", ".join(names[:40]) + ("..." if len(names) > 40 else ""))
            boost_names = [n for n in names if n.startswith("boost")]
            log.info("Comandos boost na árvore: %s", boost_names or "NENHUM — BoostCog não carregou")
            if guild_id.isdigit():
                target_guild = discord.Object(id=int(guild_id))
                synced = await bot.tree.sync(guild=target_guild)
                log.info("Sync guild %s: %s comandos", guild_id, len(synced))
            # também global (pode demorar a propagar)
            try:
                synced_g = await bot.tree.sync()
                log.info("Sync global: %s comandos", len(synced_g))
            except Exception:
                log.exception("Sync global falhou (guild sync pode bastar)")
            commands_synced = True
        except Exception:
            log.exception("Não foi possível sincronizar os comandos /. O bot continuará online.")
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
            from frs_web import start_web_server
            web_runner = await start_web_server(bot)
        except Exception:
            log.exception("MYX Web/DB startup failed.")

        # BOOST primeiro (garante /boost* na árvore mesmo se FRS falhar depois)
        if os.getenv("ENABLE_BOOST_COMMANDS", "1").strip().lower() not in {"0", "false", "no"}:
            try:
                import sys
                from pathlib import Path as _Path
                integ = str(_Path(__file__).resolve().parent / "plugins" / "codenexus_integration")
                if integ not in sys.path:
                    sys.path.insert(0, integ)
                import boost_cog
                await boost_cog.setup(bot)
                log.info("Plugin carregado: BoostCog (prioridade)")
            except Exception:
                log.exception("Falha ao carregar BoostCog.")

        if os.getenv("ENABLE_EXTRA_PLUGIN_COGS", "1").strip().lower() not in {"0", "false", "no"}:
            try:
                import sys
                from pathlib import Path as _Path
                integ = str(_Path(__file__).resolve().parent / "plugins" / "codenexus_integration")
                if integ not in sys.path:
                    sys.path.insert(0, integ)
                import extra_cogs
                await extra_cogs.setup(bot)
                log.info("Plugins extras carregados: extra_cogs (prioridade)")
            except Exception:
                log.exception("Falha ao carregar extra_cogs.")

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
