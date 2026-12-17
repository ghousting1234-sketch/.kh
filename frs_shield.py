from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import time
import unicodedata
from collections import defaultdict, deque
from datetime import timedelta
from pathlib import Path

import discord
from discord.ext import commands

log = logging.getLogger("mystrix.shield")

MODERATION_ACTIONS = (
    "WARN", "TIMEOUT", "UNTIMEOUT", "KICK", "BAN", "AUTO_MODERATION"
)


def normalize(value: str) -> str:
    value = unicodedata.normalize("NFKD", value.casefold())
    return "".join(c for c in value if not unicodedata.combining(c)).strip()



class MYXResolveReportModal(discord.ui.Modal):
    def __init__(self, cog):
        super().__init__(title="Encerrar denúncia", custom_id="myx:report:resolve")
        self.cog = cog
        self.case_id = discord.ui.TextInput(
            label="Protocolo da denúncia",
            placeholder="Ex.: 125",
            max_length=12,
            required=True
        )
        self.outcome = discord.ui.TextInput(
            label="Resultado da análise",
            placeholder="Descreva a decisão da equipe",
            style=discord.TextStyle.paragraph,
            min_length=3,
            max_length=500,
            required=True
        )
        self.add_item(self.case_id)
        self.add_item(self.outcome)

    async def on_submit(self, interaction: discord.Interaction) -> None:
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            return await interaction.response.send_message(
                "Use esta ação dentro do servidor.", ephemeral=True
            )
        if not interaction.user.guild_permissions.manage_messages:
            return await interaction.response.send_message(
                "Você precisa da permissão Gerenciar mensagens.", ephemeral=True
            )
        try:
            case_id = int(str(self.case_id.value).strip().lstrip("#"))
        except ValueError:
            return await interaction.response.send_message(
                "Informe um número de protocolo válido.", ephemeral=True
            )
        ok, message = await self.cog.resolve_report_from_panel(
            interaction.guild, interaction.user, case_id, str(self.outcome.value).strip()
        )
        await interaction.response.send_message(message, ephemeral=True)


class MYXReportModal(discord.ui.Modal):
    def __init__(self, cog):
        super().__init__(title="Registrar denúncia", custom_id="myx:report:submit")
        self.cog = cog
        self.target = discord.ui.TextInput(
            label="Membro denunciado (menção ou ID)",
            placeholder="@membro ou ID do Discord",
            max_length=30,
            required=True
        )
        self.category = discord.ui.TextInput(
            label="Categoria",
            placeholder="Assédio, spam, comportamento inadequado...",
            max_length=60,
            required=True
        )
        self.details = discord.ui.TextInput(
            label="O que aconteceu?",
            placeholder="Conte o ocorrido com clareza. A equipe verá este relato.",
            style=discord.TextStyle.paragraph,
            min_length=10,
            max_length=700,
            required=True
        )
        self.add_item(self.target)
        self.add_item(self.category)
        self.add_item(self.details)

    async def on_submit(self, interaction: discord.Interaction) -> None:
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            return await interaction.response.send_message(
                "Use este formulário dentro do servidor.", ephemeral=True
            )
        raw_target = str(self.target.value).strip()
        target_id = raw_target.replace("<@", "").replace("!", "").replace(">", "").strip()
        if not target_id.isdigit():
            return await interaction.response.send_message(
                "Não consegui identificar o membro. Informe uma menção válida ou o ID numérico.",
                ephemeral=True
            )
        if int(target_id) == interaction.user.id:
            return await interaction.response.send_message(
                "Não é possível registrar uma denúncia contra sua própria conta.",
                ephemeral=True
            )
        try:
            member = interaction.guild.get_member(int(target_id))
            if member is None:
                member = await interaction.guild.fetch_member(int(target_id))
        except (discord.NotFound, discord.HTTPException):
            return await interaction.response.send_message(
                "Esse membro não foi encontrado neste servidor.", ephemeral=True
            )
        if member.bot:
            return await interaction.response.send_message(
                "Não é possível registrar uma denúncia por este formulário contra bots.",
                ephemeral=True
            )
        _, message = await self.cog.create_report(
            interaction.guild, interaction.user, member,
            str(self.category.value).strip(), str(self.details.value).strip()
        )
        await interaction.response.send_message(message, ephemeral=True)


class MYXReportPanel(discord.ui.View):
    """Painel público de abertura de denúncias; o relato é enviado por modal privado."""

    def __init__(self, cog):
        super().__init__(timeout=None)
        self.cog = cog

    @discord.ui.button(
        label="Registrar denúncia", emoji="📨",
        style=discord.ButtonStyle.danger, custom_id="myx:reportpanel:open"
    )
    async def open_report(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not interaction.guild:
            return await interaction.response.send_message(
                "Este painel só funciona dentro do servidor.", ephemeral=True
            )
        await interaction.response.send_modal(MYXReportModal(self.cog))


class MYXModerationPanel(discord.ui.View):
    """Painel persistente de moderação; callbacks sempre validam permissões."""

    def __init__(self, cog):
        super().__init__(timeout=None)
        self.cog = cog

    async def _staff(self, interaction: discord.Interaction) -> bool:
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            await interaction.response.send_message(
                "Use este painel dentro do servidor.", ephemeral=True
            )
            return False
        if not interaction.user.guild_permissions.manage_messages:
            await interaction.response.send_message(
                "Acesso restrito à equipe com permissão Gerenciar mensagens.",
                ephemeral=True
            )
            return False
        return True

    @discord.ui.button(
        label="Denúncias abertas", emoji="📨",
        style=discord.ButtonStyle.primary, custom_id="myx:modpanel:reports"
    )
    async def reports(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._staff(interaction):
            return
        rows = await self.cog._read_rows(
            """
            SELECT r.id, r.actor_id, r.entity_id, r.details, r.created_at
            FROM audit_log AS r
            WHERE r.guild_id=? AND r.action='REPORT' AND r.entity='report'
              AND NOT EXISTS (
                SELECT 1 FROM audit_log AS x
                WHERE x.guild_id=r.guild_id AND x.action='REPORT_RESOLVED'
                  AND x.entity='report' AND x.entity_id=r.id
              )
            ORDER BY r.id DESC LIMIT 10
            """,
            (interaction.guild.id,)
        )
        embed = discord.Embed(
            title="📨 Fila de denúncias",
            color=discord.Color.orange()
        )
        if not rows:
            embed.description = "Nenhuma denúncia aberta no momento."
        for row in rows:
            embed.add_field(
                name=f"Protocolo #{row['id']} · {row['created_at']}",
                value=(
                    f"**Denunciante:** <@{row['actor_id']}>\n"
                    f"**ID denunciado:** {row['entity_id']}\n"
                    f"**Relato:** {(row['details'] or '')[:550]}"
                ),
                inline=False
            )
        await interaction.response.send_message(
            embed=embed, ephemeral=True,
            allowed_mentions=discord.AllowedMentions.none()
        )

    @discord.ui.button(
        label="Últimas ações", emoji="📋",
        style=discord.ButtonStyle.secondary, custom_id="myx:modpanel:history"
    )
    async def history(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._staff(interaction):
            return
        actions = ", ".join("?" for _ in MODERATION_ACTIONS)
        rows = await self.cog._read_rows(
            f"SELECT id, actor_id, action, entity_id, details, created_at "
            f"FROM audit_log WHERE guild_id=? AND action IN ({actions}) "
            "ORDER BY id DESC LIMIT 8",
            (interaction.guild.id, *MODERATION_ACTIONS)
        )
        embed = discord.Embed(
            title="📋 Histórico recente da equipe",
            color=discord.Color.blurple()
        )
        if not rows:
            embed.description = "Ainda não há ações de moderação registradas."
        for row in rows:
            detail = (row["details"] or "Sem detalhes")[:350]
            embed.add_field(
                name=f"#{row['id']} · {row['action']} · {row['created_at']}",
                value=f"**Responsável:** <@{row['actor_id']}>\n"
                      f"**Membro/ID:** {row['entity_id'] or '—'}\n{detail}",
                inline=False
            )
        await interaction.response.send_message(
            embed=embed, ephemeral=True,
            allowed_mentions=discord.AllowedMentions.none()
        )

    @discord.ui.button(
        label="Diagnóstico", emoji="🛡️",
        style=discord.ButtonStyle.success, custom_id="myx:modpanel:status"
    )
    async def status(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._staff(interaction):
            return
        config = self.cog.config(interaction.guild.id)
        channel_id = config.get("log_channel_id")
        channel = interaction.guild.get_channel(channel_id) if isinstance(channel_id, int) else None
        enabled = config.get("enabled", True)
        embed = discord.Embed(
            title="🛡️ MYX Shield · Diagnóstico",
            color=discord.Color.green() if enabled else discord.Color.orange()
        )
        embed.add_field(
            name="Proteção automática",
            value="🟢 Ativa" if enabled else "🟠 Pausada",
            inline=True
        )
        embed.add_field(
            name="Canal de registros",
            value=channel.mention if isinstance(channel, discord.TextChannel) else "Não configurado",
            inline=True
        )
        embed.add_field(
            name="Recursos",
            value="Anti-spam · Denúncias · Advertências · Histórico · Moderação",
            inline=False
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(
        label="Encerrar denúncia", emoji="✅",
        style=discord.ButtonStyle.danger, custom_id="myx:modpanel:resolve"
    )
    async def resolve(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not await self._staff(interaction):
            return
        await interaction.response.send_modal(MYXResolveReportModal(self.cog))


class FRSShield(commands.Cog):
    """Proteção anti-spam, denúncias, histórico e moderação do MYSTRIX."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.bot.add_view(MYXReportPanel(self))
        self.windows = defaultdict(lambda: deque(maxlen=10))
        self.strikes = defaultdict(lambda: deque(maxlen=5))
        self.lock = asyncio.Lock()
        self.settings_path = Path(os.getenv(
            "FRS_SHIELD_SETTINGS_PATH",
            "/mnt/frs-data/myx-shield/settings.json"
        ))
        self.settings = {}
        try:
            if self.settings_path.is_file():
                data = json.loads(self.settings_path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    self.settings = data
        except (OSError, ValueError, TypeError):
            log.exception("MYX Shield: falha ao carregar configurações.")

    def config(self, guild_id: int) -> dict:
        return self.settings.setdefault(
            str(guild_id),
            {"enabled": True, "log_channel_id": None}
        )

    def _save(self) -> None:
        self.settings_path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.settings_path.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(self.settings, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )
        temporary.replace(self.settings_path)

    async def persist(self) -> None:
        async with self.lock:
            try:
                await asyncio.to_thread(self._save)
            except OSError:
                self.settings_path = Path("data/myx-shield/settings.json")
                try:
                    await asyncio.to_thread(self._save)
                except OSError:
                    log.exception("MYX Shield: não foi possível salvar as configurações.")

    async def audit(
        self,
        guild_id: int,
        actor_id: int,
        action: str,
        target_id: int | None,
        details: str,
        entity: str = "member"
    ) -> int | None:
        def write() -> int:
            import frs_database as db
            conn = db.connect()
            try:
                db.audit(
                    conn, guild_id, actor_id, action, entity,
                    target_id, details[:1000]
                )
                row = conn.execute("SELECT last_insert_rowid()").fetchone()
                conn.commit()
                return int(row[0]) if row else 0
            finally:
                conn.close()

        try:
            return await asyncio.to_thread(write)
        except Exception:
            log.exception("MYX Shield: falha na auditoria %s.", action)
            return None

    async def _read_rows(self, query: str, params: tuple = ()) -> list:
        def read():
            import frs_database as db
            conn = db.connect()
            try:
                return conn.execute(query, params).fetchall()
            finally:
                conn.close()
        return await asyncio.to_thread(read)

    async def send_log(
        self,
        guild: discord.Guild,
        title: str,
        description: str,
        color: discord.Color | None = None
    ) -> None:
        channel_id = self.config(guild.id).get("log_channel_id")
        channel = guild.get_channel(channel_id) if isinstance(channel_id, int) else None
        if not isinstance(channel, discord.TextChannel):
            return

        embed = discord.Embed(
            title=f"🛡️ {title}",
            description=description[:4000],
            color=color or discord.Color.blurple(),
            timestamp=discord.utils.utcnow()
        )
        embed.set_footer(text="MYSTRIX OFFICIAL FC · MYX Shield")
        try:
            await channel.send(
                embed=embed,
                allowed_mentions=discord.AllowedMentions.none()
            )
        except (discord.Forbidden, discord.HTTPException):
            log.exception("MYX Shield: falha ao publicar registro.")

    def _can_target(
        self,
        ctx: commands.Context,
        member: discord.Member
    ) -> tuple[bool, str]:
        guild = ctx.guild
        actor = ctx.author
        if guild is None or not isinstance(actor, discord.Member):
            return False, "Use este comando dentro do servidor."
        if member.id in {actor.id, guild.owner_id}:
            return False, "Essa conta é protegida contra essa ação."
        if member.bot and member.id == self.bot.user.id:
            return False, "Não posso aplicar essa ação em mim."
        if actor.id != guild.owner_id and member.top_role >= actor.top_role:
            return False, "O cargo do membro é igual ou superior ao seu."
        bot_member = guild.me
        if bot_member is None or member.top_role >= bot_member.top_role:
            return False, "Meu cargo precisa estar acima do cargo desse membro."
        return True, ""

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message) -> None:
        if not message.guild or not isinstance(message.author, discord.Member):
            return

        member = message.author
        permissions = member.guild_permissions
        if (
            member.bot or message.webhook_id
            or permissions.administrator
            or permissions.manage_guild
            or permissions.manage_messages
        ):
            return

        if not self.config(message.guild.id).get("enabled", True):
            return

        now = time.monotonic()
        key = (message.guild.id, member.id)
        window = self.windows[key]
        content = normalize(message.content)
        digest = hashlib.sha256(content.encode("utf-8")).hexdigest() if content else ""
        window.append((now, digest))

        while window and now - window[0][0] > 20:
            window.popleft()

        mentions = (
            len(message.mentions)
            + len(message.role_mentions)
            + (6 if message.mention_everyone else 0)
        )
        flood = sum(1 for sent_at, _ in window if now - sent_at <= 8)
        repeats = sum(1 for _, item_digest in window if digest and item_digest == digest)

        reason = None
        minutes = 5
        if mentions >= 6:
            reason = f"Excesso de menções ({mentions})."
            minutes = 10
        elif flood >= 7:
            reason = f"Envio acelerado ({flood} mensagens em 8 segundos)."
        elif repeats >= 3:
            reason = "Repetição excessiva da mesma mensagem."
            minutes = 3

        if not reason:
            return

        window.clear()
        strikes = self.strikes[key]
        while strikes and now - strikes[0] > 3600:
            strikes.popleft()
        strikes.append(now)
        if len(strikes) >= 2:
            minutes = max(minutes, 15)

        try:
            await message.delete()
        except (discord.Forbidden, discord.NotFound, discord.HTTPException):
            log.warning("MYX Shield detectou spam, mas não removeu a mensagem.")

        timed_out = False
        try:
            bot_member = message.guild.me
            if bot_member and member.top_role < bot_member.top_role:
                await member.timeout(
                    timedelta(minutes=minutes),
                    reason=f"MYX Shield: {reason}"
                )
                timed_out = True
        except (discord.Forbidden, discord.HTTPException):
            log.warning("MYX Shield: timeout não aplicado em %s.", member.id)

        outcome = (
            f"{reason} Timeout: {minutes} min."
            if timed_out
            else f"{reason} Timeout não aplicado; verifique permissões e hierarquia."
        )
        actor_id = self.bot.user.id if self.bot.user else 0
        await self.audit(
            message.guild.id, actor_id, "AUTO_MODERATION",
            member.id, outcome
        )
        details = (
            f"**Membro:** {member.mention} ({member.id})\n"
            f"**Motivo:** {reason}\n"
            f"**Timeout:** {minutes} min" if timed_out
            else f"**Membro:** {member.mention} ({member.id})\n"
                 f"**Motivo:** {reason}\n**Timeout:** não aplicado; verifique permissões."
        )
        details += f"\n**Ocorrências na última hora:** {len(strikes)}"
        await self.send_log(
            message.guild, "Proteção automática acionada",
            details, discord.Color.orange()
        )

    async def send_welcome(self, member: discord.Member) -> None:
        guild = member.guild
        channel = None
        raw_channel_id = os.getenv("MYX_WELCOME_CHANNEL_ID", "").strip()

        if raw_channel_id.isdigit():
            candidate = guild.get_channel(int(raw_channel_id))
            if isinstance(candidate, discord.TextChannel):
                channel = candidate
            else:
                try:
                    fetched = await self.bot.fetch_channel(int(raw_channel_id))
                    if isinstance(fetched, discord.TextChannel) and fetched.guild.id == guild.id:
                        channel = fetched
                except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                    log.warning("MYX Welcome: não foi possível acessar MYX_WELCOME_CHANNEL_ID no servidor %s.", guild.id)

        if channel is None:
            welcome_names = {"boas vindas", "welcome", "bem vindos"}
            for candidate in guild.text_channels:
                key = normalize(candidate.name).replace("_", " ").replace("-", " ")
                if key in welcome_names:
                    channel = candidate
                    break

        if not isinstance(channel, discord.TextChannel):
            log.warning("MYX Welcome: canal não encontrado no servidor %s. Configure MYX_WELCOME_CHANNEL_ID ou crie #boas-vindas.", guild.id)
            return

        rules_channel = None
        rules_names = {"regras", "regras do servidor", "rules"}
        for candidate in guild.text_channels:
            key = normalize(candidate.name).replace("_", " ").replace("-", " ")
            if key in rules_names:
                rules_channel = candidate
                break

        site_url = os.getenv("MYX_SITE_URL", os.getenv("FRS_SITE_URL", "")).strip()
        banner_url = os.getenv("MYX_WELCOME_BANNER_URL", "").strip()
        if not banner_url and guild.banner:
            banner_url = guild.banner.url

        logo_url = os.getenv("MYX_WELCOME_ICON_URL", "").strip()
        if not logo_url:
            logo_url = guild.icon.url if guild.icon else (
                self.bot.user.display_avatar.url if self.bot.user else ""
            )

        description = (
            "Você acaba de chegar ao **MYSTRIX OFFICIAL FC** — uma comunidade de futebol "
            "virtual que vive o competitivo, valoriza o trabalho em equipe e constrói sua "
            "própria história no **Ragdoll Soccer**.\n\n"
            "Chegue junto, conheça a estrutura do clube e faça parte dessa jornada."
        )
        embed = discord.Embed(
            title="Bem-vindo(a) ao MYSTRIX, Fearless!",
            description=description,
            color=discord.Color.from_rgb(20, 184, 232),
        )
        embed.set_author(name="MYSTRIX OFFICIAL FC", icon_url=logo_url or None)
        if logo_url:
            embed.set_thumbnail(url=logo_url)

        rules_text = (
            f"Passe em {rules_channel.mention} para conhecer as regras e entender como nossa comunidade funciona."
            if rules_channel else
            "Passe no canal de regras do servidor para conhecer as regras e entender como nossa comunidade funciona."
        )
        embed.add_field(name="📜 PRIMEIRO PASSO", value=rules_text, inline=False)

        if site_url.startswith("https://"):
            club_text = f"[Acesse o site oficial do MYSTRIX]({site_url})"
        else:
            club_text = "Acesse o site oficial do MYSTRIX pelo link fixado nos canais do servidor."
        embed.add_field(name="🌐 CONHEÇA O CLUBE", value=club_text, inline=False)

        if banner_url.startswith(("https://", "http://")):
            embed.set_image(url=banner_url)
        embed.set_footer(text="MYSTRIX OFFICIAL FC • Ragdoll Soccer")

        await channel.send(
            content=f"🎉 {member.mention}, seja bem-vindo(a)!",
            embed=embed,
            allowed_mentions=discord.AllowedMentions(users=[member]),
        )
        log.info("MYX Welcome: saudação enviada para membro %s no canal %s do servidor %s.", member.id, channel.id, guild.id)

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member) -> None:
        await self.send_log(
            member.guild,
            "Novo membro",
            f"{member.mention} ({member.id}) entrou. "
            f"Conta criada: <t:{int(member.created_at.timestamp())}:F>",
            discord.Color.green()
        )
        try:
            await self.send_welcome(member)
        except (discord.Forbidden, discord.HTTPException):
            log.exception("MYX Welcome: Discord recusou o envio no servidor %s.", member.guild.id)

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member) -> None:
        name = discord.utils.escape_markdown(member.display_name)
        await self.send_log(
            member.guild, "Membro saiu",
            f"**Membro:** {name} ({member.id})",
            discord.Color.dark_grey()
        )

    @commands.command(name="myx-modhelp")
    @commands.guild_only()
    async def modhelp(self, ctx: commands.Context) -> None:
        embed = discord.Embed(
            title="🛡️ MYX Shield · Central de moderação",
            description="Ferramentas de proteção, denúncias e histórico do MYSTRIX.",
            color=discord.Color.blurple()
        )
        embed.add_field(
            name="Proteção",
            value="!myx-modstatus · diagnóstico\n"
                  "!myx-shield on/off · ativar ou pausar\n"
                  "!myx-modlog #canal · canal de registros\\n"
                  "!myx-painel-mod · publicar painel interativo",
            inline=False
        )
        embed.add_field(
            name="Comunidade",
            value="!myx-denunciar @membro motivo · enviar denúncia\n"
                  "!myx-painel-denuncia · publicar formulário para a comunidade",
            inline=False
        )
        embed.add_field(
            name="Equipe",
            value="!myx-denuncias · denúncias abertas\n"
                  "!myx-denuncia-fechar ID resultado · resolver denúncia\n"
                  "!myx-warn @membro motivo · advertir\n"
                  "!myx-warnings @membro · consultar advertências\n"
                  "!myx-punicoes @membro · histórico completo\n"
                  "!myx-purge 1-100 [@membro] · limpar mensagens",
            inline=False
        )
        embed.add_field(
            name="Ações moderativas",
            value="!myx-timeout @membro minutos motivo\n"
                  "!myx-untimeout @membro motivo\n"
                  "!myx-kick @membro motivo\n"
                  "!myx-ban @membro motivo",
            inline=False
        )
        embed.set_footer(text="As ações respeitam permissões e hierarquia de cargos.")
        await ctx.send(embed=embed, allowed_mentions=discord.AllowedMentions.none())


    async def resolve_report_from_panel(
        self, guild: discord.Guild, actor: discord.Member,
        case_id: int, outcome: str
    ) -> tuple[bool, str]:
        if case_id < 1 or len(outcome) < 3 or len(outcome) > 500:
            return False, "Informe um protocolo válido e um resultado de 3 a 500 caracteres."
        rows = await self._read_rows(
            "SELECT id, entity_id FROM audit_log "
            "WHERE guild_id=? AND id=? AND action='REPORT' AND entity='report' LIMIT 1",
            (guild.id, case_id)
        )
        if not rows:
            return False, "Esse protocolo não existe neste servidor."
        already = await self._read_rows(
            "SELECT id FROM audit_log WHERE guild_id=? AND action='REPORT_RESOLVED' "
            "AND entity='report' AND entity_id=? LIMIT 1",
            (guild.id, case_id)
        )
        if already:
            return False, "Essa denúncia já foi encerrada."
        await self.audit(
            guild.id, actor.id, "REPORT_RESOLVED",
            case_id, f"Resultado: {outcome}", entity="report"
        )
        await self.send_log(
            guild, f"Denúncia #{case_id} encerrada",
            f"**Responsável:** {actor.mention}\n"
            f"**Membro denunciado:** {rows[0]['entity_id']}\n"
            f"**Resultado:** {outcome}",
            discord.Color.green()
        )
        return True, f"✅ Denúncia #{case_id} encerrada e registrada."

    @commands.command(name="myx-painel-mod")
    @commands.guild_only()
    @commands.has_guild_permissions(manage_guild=True)
    async def moderation_panel(self, ctx: commands.Context) -> None:
        embed = discord.Embed(
            title="🛡️ MYSTRIX · Central de Moderação",
            description=(
                "Painel interativo do MYX Shield. Use os botões para consultar "
                "a fila de denúncias, acompanhar ações recentes, verificar a proteção "
                "e encerrar protocolos. As respostas são privadas para quem clicou."
            ),
            color=discord.Color.from_rgb(20, 184, 232)
        )
        embed.add_field(
            name="Acesso protegido",
            value="Somente membros com **Gerenciar mensagens** podem usar os controles.",
            inline=False
        )
        embed.set_footer(text="MYSTRIX OFFICIAL FC · MYX Shield 2.1")
        await ctx.send(
            embed=embed,
            view=MYXModerationPanel(self),
            allowed_mentions=discord.AllowedMentions.none()
        )

    @commands.command(name="myx-modstatus")
    @commands.guild_only()
    @commands.has_guild_permissions(manage_guild=True)
    async def modstatus(self, ctx: commands.Context) -> None:
        config = self.config(ctx.guild.id)
        channel_id = config.get("log_channel_id")
        channel = ctx.guild.get_channel(channel_id) if isinstance(channel_id, int) else None
        enabled = config.get("enabled", True)
        embed = discord.Embed(
            title="🛡️ MYX Shield · Diagnóstico",
            color=discord.Color.green() if enabled else discord.Color.orange()
        )
        embed.add_field(name="Proteção", value="Ativa" if enabled else "Pausada", inline=True)
        embed.add_field(
            name="Canal de registros",
            value=channel.mention if isinstance(channel, discord.TextChannel) else "Não configurado",
            inline=True
        )
        embed.add_field(
            name="Recursos",
            value="Anti-spam · Denúncias · Advertências · Histórico · Moderação",
            inline=False
        )
        await ctx.send(embed=embed)

    @commands.command(name="myx-shield")
    @commands.guild_only()
    @commands.has_guild_permissions(manage_guild=True)
    async def shield_toggle(self, ctx: commands.Context, state: str) -> None:
        value = normalize(state)
        if value not in {"on", "off", "ativar", "desativar"}:
            return await ctx.send("Use !myx-shield on ou !myx-shield off.")
        enabled = value in {"on", "ativar"}
        self.config(ctx.guild.id)["enabled"] = enabled
        await self.persist()
        await self.audit(
            ctx.guild.id, ctx.author.id, "SHIELD_TOGGLE", None,
            f"Proteção {'ativada' if enabled else 'pausada'}."
        )
        await ctx.send(
            f"🛡️ Proteção automática **{'ativada' if enabled else 'pausada'}**."
        )

    @commands.command(name="myx-modlog")
    @commands.guild_only()
    @commands.has_guild_permissions(manage_guild=True)
    async def set_modlog(
        self, ctx: commands.Context, channel: discord.TextChannel
    ) -> None:
        self.config(ctx.guild.id)["log_channel_id"] = channel.id
        await self.persist()
        await self.audit(
            ctx.guild.id, ctx.author.id, "MODLOG_CHANNEL",
            channel.id, f"Canal #{channel.name}"
        )
        await ctx.send(
            f"Canal de registros definido: {channel.mention}.",
            allowed_mentions=discord.AllowedMentions.none()
        )
        await self.send_log(
            ctx.guild, "MYX Shield configurado",
            f"Canal definido por {ctx.author.mention}."
        )

    async def create_report(
        self, guild: discord.Guild, reporter: discord.Member,
        member: discord.Member, category: str, reason: str
    ) -> tuple[int | None, str]:
        category = category.strip()
        reason = reason.strip()
        if len(category) < 3 or len(category) > 60:
            return None, "A categoria deve ter entre 3 e 60 caracteres."
        if len(reason) < 10 or len(reason) > 700:
            return None, "O relato deve ter entre 10 e 700 caracteres."
        details = (
            f"Denunciado: {discord.utils.escape_markdown(member.display_name)} "
            f"({member.id}) · Categoria: {category} · Relato: {reason}"
        )
        case_id = await self.audit(
            guild.id, reporter.id, "REPORT", member.id, details, entity="report"
        )
        if case_id is None:
            return None, "Não consegui salvar a denúncia. Tente novamente mais tarde."
        await self.send_log(
            guild, f"Nova denúncia · #{case_id}",
            f"**Protocolo:** #{case_id}\n"
            f"**Denunciante:** {discord.utils.escape_markdown(reporter.display_name)} ({reporter.id})\n"
            f"**Membro denunciado:** {discord.utils.escape_markdown(member.display_name)} ({member.id})\n"
            f"**Categoria:** {discord.utils.escape_markdown(category)}\n"
            f"**Relato:** {discord.utils.escape_mentions(reason)}",
            discord.Color.orange()
        )
        return case_id, (
            f"📨 Sua denúncia foi registrada com o protocolo **#{case_id}**. "
            "O relato foi enviado de forma privada à equipe responsável."
        )

    @commands.command(name="myx-painel-denuncia")
    @commands.guild_only()
    @commands.has_guild_permissions(manage_guild=True)
    async def report_panel(self, ctx: commands.Context) -> None:
        embed = discord.Embed(
            title="📨 MYSTRIX · Central de denúncias",
            description=(
                "Viu algo que precisa da atenção da equipe? Use o botão abaixo "
                "para registrar uma denúncia de forma privada.\n\n"
                "**Como funciona**\n"
                "1. Clique em **Registrar denúncia**.\n"
                "2. Informe o membro, a categoria e o que aconteceu.\n"
                "3. Receba seu número de protocolo no privado.\n\n"
                "Seu relato não será publicado neste canal."
            ),
            color=discord.Color.from_rgb(20, 184, 232)
        )
        embed.add_field(
            name="Importante",
            value=(
                "Use este espaço com responsabilidade. Envie informações verdadeiras "
                "e evite denúncias repetidas ou feitas para prejudicar alguém."
            ),
            inline=False
        )
        embed.set_image(url="https://cdn.discordapp.com/attachments/1582162179434479777/1582195058591928431/file_000000003498820e98d6153364fb0873.png?ex=6b21dd79&is=6b208bf9&hm=bd653cb8be9df6b8af3297f3b8997682db69b2022de2a2851b58bd6d29137c9f")
        embed.set_footer(text="MYSTRIX OFFICIAL FC · MYX Shield")
        await ctx.send(
            embed=embed, view=MYXReportPanel(self),
            allowed_mentions=discord.AllowedMentions.none()
        )

    @commands.command(name="myx-denunciar")
    @commands.guild_only()
    async def report_member(
        self, ctx: commands.Context, member: discord.Member, *, reason: str
    ) -> None:
        reason = reason.strip()
        if member.id == ctx.author.id:
            return await ctx.send("Não é possível enviar uma denúncia contra sua própria conta.")
        if len(reason) < 5 or len(reason) > 700:
            return await ctx.send("Explique o ocorrido em 5 a 700 caracteres.")
        case_id = await self.audit(
            ctx.guild.id, ctx.author.id, "REPORT", member.id,
            f"Denunciado: {member.display_name} ({member.id}) · Motivo: {reason}",
            entity="report"
        )
        if case_id is None:
            return await ctx.send("Não consegui registrar a denúncia. Tente novamente.")
        await self.send_log(
            ctx.guild, f"Nova denúncia · #{case_id}",
            f"**Denunciante:** {ctx.author.mention} ({ctx.author.id})\n"
            f"**Membro denunciado:** {discord.utils.escape_markdown(member.display_name)} ({member.id})\n"
            f"**Relato:** {reason}",
            discord.Color.orange()
        )
        await ctx.send(
            f"📨 Denúncia registrada com o protocolo **#{case_id}**. "
            "A equipe responsável poderá analisá-la.",
            allowed_mentions=discord.AllowedMentions.none()
        )

    @commands.command(name="myx-denuncias")
    @commands.guild_only()
    @commands.has_guild_permissions(manage_messages=True)
    async def list_reports(self, ctx: commands.Context) -> None:
        rows = await self._read_rows(
            """
            SELECT r.id, r.actor_id, r.entity_id, r.details, r.created_at
            FROM audit_log AS r
            WHERE r.guild_id=? AND r.action='REPORT' AND r.entity='report'
              AND NOT EXISTS (
                SELECT 1 FROM audit_log AS x
                WHERE x.guild_id=r.guild_id
                  AND x.action='REPORT_RESOLVED'
                  AND x.entity='report'
                  AND x.entity_id=r.id
              )
            ORDER BY r.id DESC LIMIT 15
            """,
            (ctx.guild.id,)
        )
        embed = discord.Embed(
            title="📨 MYX Shield · Denúncias abertas",
            color=discord.Color.orange()
        )
        if not rows:
            embed.description = "Não há denúncias abertas."
        for row in rows:
            embed.add_field(
                name=f"Protocolo #{row['id']} · {row['created_at']}",
                value=f"**Denunciante:** <@{row['actor_id']}>\n"
                      f"**ID denunciado:** {row['entity_id']}\n"
                      f"**Relato:** {(row['details'] or '')[:650]}",
                inline=False
            )
        await ctx.send(embed=embed, allowed_mentions=discord.AllowedMentions.none())

    @commands.command(name="myx-denuncia-fechar")
    @commands.guild_only()
    @commands.has_guild_permissions(manage_messages=True)
    async def resolve_report(
        self, ctx: commands.Context, case_id: int, *, outcome: str
    ) -> None:
        outcome = outcome.strip()
        if case_id < 1 or len(outcome) < 3 or len(outcome) > 500:
            return await ctx.send("Informe um protocolo válido e um resultado de 3 a 500 caracteres.")
        rows = await self._read_rows(
            "SELECT id, entity_id, details FROM audit_log "
            "WHERE guild_id=? AND id=? AND action='REPORT' AND entity='report' LIMIT 1",
            (ctx.guild.id, case_id)
        )
        if not rows:
            return await ctx.send("Esse protocolo não existe neste servidor.")
        already = await self._read_rows(
            "SELECT id FROM audit_log WHERE guild_id=? AND action='REPORT_RESOLVED' "
            "AND entity='report' AND entity_id=? LIMIT 1",
            (ctx.guild.id, case_id)
        )
        if already:
            return await ctx.send("Essa denúncia já foi encerrada.")
        row = rows[0]
        await self.audit(
            ctx.guild.id, ctx.author.id, "REPORT_RESOLVED",
            case_id, f"Resultado: {outcome}", entity="report"
        )
        await self.send_log(
            ctx.guild, f"Denúncia #{case_id} encerrada",
            f"**Responsável:** {ctx.author.mention}\n"
            f"**Membro denunciado:** {row['entity_id']}\n"
            f"**Resultado:** {outcome}",
            discord.Color.green()
        )
        await ctx.send(f"✅ Denúncia #{case_id} encerrada e registrada.")

    @commands.command(name="myx-warn")
    @commands.guild_only()
    @commands.has_guild_permissions(manage_messages=True)
    async def warn(
        self, ctx: commands.Context, member: discord.Member, *, reason="Sem motivo informado"
    ) -> None:
        allowed, error = self._can_target(ctx, member)
        if not allowed:
            return await ctx.send(error)
        reason = reason.strip()
        if len(reason) < 3 or len(reason) > 700:
            return await ctx.send("O motivo deve ter entre 3 e 700 caracteres.")
        case_id = await self.audit(
            ctx.guild.id, ctx.author.id, "WARN", member.id, reason
        )
        await self.send_log(
            ctx.guild, f"Advertência registrada · #{case_id or '—'}",
            f"**Membro:** {member.mention} ({member.id})\n"
            f"**Responsável:** {ctx.author.mention}\n**Motivo:** {reason}",
            discord.Color.orange()
        )
        await ctx.send(
            f"⚠️ Advertência registrada para {member.mention}.",
            allowed_mentions=discord.AllowedMentions.none()
        )

    @commands.command(name="myx-warnings")
    @commands.guild_only()
    @commands.has_guild_permissions(manage_messages=True)
    async def warnings(self, ctx: commands.Context, member: discord.Member) -> None:
        rows = await self._read_rows(
            "SELECT id, actor_id, details, created_at FROM audit_log "
            "WHERE guild_id=? AND action='WARN' AND entity='member' AND entity_id=? "
            "ORDER BY id DESC LIMIT 10",
            (ctx.guild.id, member.id)
        )
        embed = discord.Embed(
            title=f"📋 Advertências · {discord.utils.escape_markdown(member.display_name)}",
            color=discord.Color.orange()
        )
        if not rows:
            embed.description = "Nenhuma advertência registrada."
        for index, row in enumerate(rows, 1):
            embed.add_field(
                name=f"#{row['id']} · {row['created_at']}",
                value=f"**Motivo:** {(row['details'] or 'Sem motivo')[:600]}\n"
                      f"**Responsável:** <@{row['actor_id']}>",
                inline=False
            )
        await ctx.send(embed=embed, allowed_mentions=discord.AllowedMentions.none())

    @commands.command(name="myx-punicoes")
    @commands.guild_only()
    @commands.has_guild_permissions(manage_messages=True)
    async def punishment_history(
        self, ctx: commands.Context, member: discord.Member
    ) -> None:
        placeholders = ",".join("?" for _ in MODERATION_ACTIONS)
        rows = await self._read_rows(
            f"SELECT id, actor_id, action, details, created_at FROM audit_log "
            f"WHERE guild_id=? AND entity='member' AND entity_id=? "
            f"AND action IN ({placeholders}) ORDER BY id DESC LIMIT 15",
            (ctx.guild.id, member.id, *MODERATION_ACTIONS)
        )
        embed = discord.Embed(
            title=f"🧾 Histórico · {discord.utils.escape_markdown(member.display_name)}",
            color=discord.Color.blurple()
        )
        if not rows:
            embed.description = "Nenhuma ação moderativa registrada."
        for row in rows:
            embed.add_field(
                name=f"#{row['id']} · {row['action']} · {row['created_at']}",
                value=f"**Detalhes:** {(row['details'] or 'Sem detalhes')[:650]}\n"
                      f"**Responsável:** <@{row['actor_id']}>",
                inline=False
            )
        await ctx.send(embed=embed, allowed_mentions=discord.AllowedMentions.none())

    @commands.command(name="myx-purge")
    @commands.guild_only()
    @commands.has_guild_permissions(manage_messages=True)
    @commands.bot_has_guild_permissions(manage_messages=True, read_message_history=True)
    async def purge(
        self, ctx: commands.Context, amount: int, member: discord.Member | None = None
    ) -> None:
        if not 1 <= amount <= 100:
            return await ctx.send("A quantidade deve ficar entre 1 e 100.")
        if member and member.id == ctx.guild.owner_id:
            return await ctx.send("Não é possível usar esse filtro na conta proprietária.")
        remaining = amount

        def check(message: discord.Message) -> bool:
            nonlocal remaining
            if message.id == ctx.message.id or (member and message.author.id != member.id):
                return False
            if remaining <= 0:
                return False
            remaining -= 1
            return True

        try:
            deleted = await ctx.channel.purge(
                limit=1000,
                check=check,
                reason=f"MYX Shield: limpeza solicitada por {ctx.author} ({ctx.author.id})"
            )
        except (discord.Forbidden, discord.HTTPException):
            return await ctx.send("Não consegui limpar. Verifique minhas permissões.")
        await self.audit(
            ctx.guild.id, ctx.author.id, "PURGE",
            member.id if member else None,
            f"{len(deleted)} mensagens removidas"
        )
        try:
            await ctx.message.delete()
        except (discord.Forbidden, discord.NotFound, discord.HTTPException):
            pass
        confirmation = await ctx.send(f"🧹 {len(deleted)} mensagem(ns) removida(s).")
        await asyncio.sleep(4)
        try:
            await confirmation.delete()
        except discord.HTTPException:
            pass

    @commands.command(name="myx-timeout")
    @commands.guild_only()
    @commands.has_guild_permissions(moderate_members=True)
    @commands.bot_has_guild_permissions(moderate_members=True)
    async def timeout_member(
        self, ctx: commands.Context, member: discord.Member, minutes: int,
        *, reason="Sem motivo informado"
    ) -> None:
        if not 1 <= minutes <= 40320:
            return await ctx.send("O tempo deve ficar entre 1 minuto e 28 dias.")
        allowed, error = self._can_target(ctx, member)
        if not allowed:
            return await ctx.send(error)
        try:
            await member.timeout(
                timedelta(minutes=minutes),
                reason=f"MYX Moderação por {ctx.author}: {reason[:400]}"
            )
        except (discord.Forbidden, discord.HTTPException):
            return await ctx.send("Não consegui aplicar timeout. Verifique permissões e hierarquia.")
        await self.audit(
            ctx.guild.id, ctx.author.id, "TIMEOUT", member.id,
            f"{minutes} min · {reason}"
        )
        await self.send_log(
            ctx.guild, "Timeout aplicado",
            f"**Membro:** {member.mention}\n**Responsável:** {ctx.author.mention}\n"
            f"**Duração:** {minutes} min\n**Motivo:** {reason}",
            discord.Color.orange()
        )
        await ctx.send(
            f"🔇 {member.mention} recebeu timeout de {minutes} minuto(s).",
            allowed_mentions=discord.AllowedMentions.none()
        )

    @commands.command(name="myx-untimeout")
    @commands.guild_only()
    @commands.has_guild_permissions(moderate_members=True)
    @commands.bot_has_guild_permissions(moderate_members=True)
    async def untimeout_member(
        self, ctx: commands.Context, member: discord.Member,
        *, reason="Removido pela moderação"
    ) -> None:
        allowed, error = self._can_target(ctx, member)
        if not allowed:
            return await ctx.send(error)
        try:
            await member.timeout(None, reason=f"MYX Moderação: {reason[:400]}")
        except (discord.Forbidden, discord.HTTPException):
            return await ctx.send("Não consegui remover timeout. Verifique permissões e hierarquia.")
        await self.audit(
            ctx.guild.id, ctx.author.id, "UNTIMEOUT", member.id, reason
        )
        await self.send_log(
            ctx.guild, "Timeout removido",
            f"**Membro:** {member.mention}\n**Responsável:** {ctx.author.mention}\n"
            f"**Motivo:** {reason}",
            discord.Color.green()
        )
        await ctx.send(
            f"🔊 Timeout removido de {member.mention}.",
            allowed_mentions=discord.AllowedMentions.none()
        )

    @commands.command(name="myx-kick")
    @commands.guild_only()
    @commands.has_guild_permissions(kick_members=True)
    @commands.bot_has_guild_permissions(kick_members=True)
    async def kick_member(
        self, ctx: commands.Context, member: discord.Member,
        *, reason="Sem motivo informado"
    ) -> None:
        allowed, error = self._can_target(ctx, member)
        if not allowed:
            return await ctx.send(error)
        try:
            await member.kick(reason=f"MYX Moderação por {ctx.author}: {reason[:400]}")
        except (discord.Forbidden, discord.HTTPException):
            return await ctx.send("Não consegui expulsar. Verifique permissões e hierarquia.")
        await self.audit(ctx.guild.id, ctx.author.id, "KICK", member.id, reason)
        await self.send_log(
            ctx.guild, "Membro expulso",
            f"**ID:** {member.id}\n**Responsável:** {ctx.author.mention}\n**Motivo:** {reason}",
            discord.Color.red()
        )
        await ctx.send(f"👢 {discord.utils.escape_markdown(member.display_name)} foi expulso.")

    @commands.command(name="myx-ban")
    @commands.guild_only()
    @commands.has_guild_permissions(ban_members=True)
    @commands.bot_has_guild_permissions(ban_members=True)
    async def ban_member(
        self, ctx: commands.Context, member: discord.Member,
        *, reason="Sem motivo informado"
    ) -> None:
        allowed, error = self._can_target(ctx, member)
        if not allowed:
            return await ctx.send(error)
        try:
            await member.ban(reason=f"MYX Moderação por {ctx.author}: {reason[:400]}")
        except (discord.Forbidden, discord.HTTPException):
            return await ctx.send("Não consegui banir. Verifique permissões e hierarquia.")
        await self.audit(ctx.guild.id, ctx.author.id, "BAN", member.id, reason)
        await self.send_log(
            ctx.guild, "Membro banido",
            f"**ID:** {member.id}\n**Responsável:** {ctx.author.mention}\n**Motivo:** {reason}",
            discord.Color.red()
        )
        await ctx.send(f"⛔ {discord.utils.escape_markdown(member.display_name)} foi banido.")


async def setup(bot: commands.Bot) -> None:
    cog = FRSShield(bot)
    await bot.add_cog(cog)
    bot.add_view(MYXModerationPanel(cog))
