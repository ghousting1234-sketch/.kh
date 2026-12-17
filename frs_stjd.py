from __future__ import annotations

import os
import re

import discord
from discord import app_commands
from discord.ext import commands

import frs_database as db
from frs_identity import MANAGEMENT_ROLES, is_management

RED = discord.Color.from_rgb(20, 184, 232)


class STJDReportModal(discord.ui.Modal, title="Registrar denúncia no STJD"):
    subject = discord.ui.TextInput(label="Assunto da denúncia", placeholder="Ex.: Conduta antidesportiva", min_length=3, max_length=90)
    allegation = discord.ui.TextInput(label="Relato dos acontecimentos", style=discord.TextStyle.paragraph, placeholder="Explique o ocorrido de forma objetiva.", min_length=10, max_length=1500)
    evidence = discord.ui.TextInput(label="Link de evidências (opcional)", required=False, placeholder="Link de vídeo, imagem ou registro", max_length=500)

    def __init__(self, cog: "FRSSTJD"):
        super().__init__()
        self.cog = cog

    async def on_submit(self, interaction: discord.Interaction):
        await self.cog.open_case(interaction, str(self.subject).strip(), str(self.allegation).strip(), str(self.evidence).strip())


class STJDLookupModal(discord.ui.Modal, title="Consultar processo STJD"):
    case_id = discord.ui.TextInput(label="Número do processo", placeholder="Ex.: 15", min_length=1, max_length=10)

    def __init__(self, cog: "FRSSTJD"):
        super().__init__()
        self.cog = cog

    async def on_submit(self, interaction: discord.Interaction):
        raw = str(self.case_id).strip()
        if not raw.isdigit():
            await interaction.response.send_message("Informe somente o número do processo.", ephemeral=True)
            return
        await self.cog.lookup_case(interaction, int(raw))


class STJDDecisionModal(discord.ui.Modal):
    justification = discord.ui.TextInput(
        label="Fundamentação da decisão",
        style=discord.TextStyle.paragraph,
        placeholder="Registre os motivos da decisão do colegiado.",
        min_length=10,
        max_length=1200,
    )

    def __init__(self, cog: "FRSSTJD", case_id: int, decision: str):
        super().__init__(title=f"Decisão STJD · {decision.title()}")
        self.cog = cog
        self.case_id = case_id
        self.decision = decision

    async def on_submit(self, interaction: discord.Interaction):
        await self.cog.decide_case(interaction, self.case_id, self.decision, str(self.justification).strip())


class STJDAppealModal(discord.ui.Modal, title="Solicitar recurso ao STJD"):
    reason = discord.ui.TextInput(
        label="Motivo do recurso",
        style=discord.TextStyle.paragraph,
        placeholder="Explique por que solicita a revisão da decisão.",
        min_length=10,
        max_length=1000,
    )

    def __init__(self, cog: "FRSSTJD", case_id: int):
        super().__init__()
        self.cog = cog
        self.case_id = case_id

    async def on_submit(self, interaction: discord.Interaction):
        await self.cog.request_appeal(interaction, self.case_id, str(self.reason).strip())


class STJDPanelView(discord.ui.View):
    def __init__(self, cog: "FRSSTJD"):
        super().__init__(timeout=None)
        self.cog = cog

    @discord.ui.button(label="Registrar denúncia", emoji="⚖️", style=discord.ButtonStyle.danger, custom_id="frs:stjd:report")
    async def report(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(STJDReportModal(self.cog))

    @discord.ui.button(label="Consultar processo", emoji="🔎", style=discord.ButtonStyle.secondary, custom_id="frs:stjd:lookup")
    async def lookup(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(STJDLookupModal(self.cog))

    @discord.ui.button(label="Como funciona", emoji="📘", style=discord.ButtonStyle.secondary, custom_id="frs:stjd:help")
    async def help(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = discord.Embed(
            title="Procedimento disciplinar da MYX",
            description=(
                "1. Registre o relato com informações objetivas e evidências, se houver.\n"
                "2. O MYSTRIX OFFICIAL FC abrirá um ticket privado para a análise.\n"
                "3. A Diretoria/STJD responsável avaliará o caso e registrará uma decisão fundamentada.\n"
                "4. Após uma decisão, o autor da denúncia poderá solicitar recurso pelo ticket."
            ),
            color=RED,
        )
        embed.add_field(name="Importante", value="O bot apenas organiza os registros. Não aplica punições automaticamente e não substitui a análise humana.", inline=False)
        await interaction.response.send_message(embed=embed, ephemeral=True)


class STJDCloseTicketModal(discord.ui.Modal, title="Fechar ticket STJD"):
    reason = discord.ui.TextInput(
        label="Motivo do encerramento",
        style=discord.TextStyle.paragraph,
        placeholder="A Diretoria deve explicar por que o ticket está sendo fechado.",
        min_length=5,
        max_length=1000,
    )

    def __init__(self, cog: "FRSSTJD", case_id: int):
        super().__init__()
        self.cog = cog
        self.case_id = case_id

    async def on_submit(self, interaction: discord.Interaction):
        await self.cog.close_ticket(interaction, self.case_id, str(self.reason).strip())


class STJDCaseView(discord.ui.View):
    def __init__(self, cog: "FRSSTJD", case_id: int):
        super().__init__(timeout=None)
        self.cog = cog
        self.case_id = case_id

        for decision, label, emoji, style in (
            ("procedente", "Procedente", "✅", discord.ButtonStyle.success),
            ("improcedente", "Improcedente", "❎", discord.ButtonStyle.secondary),
            ("arquivado", "Arquivar", "📁", discord.ButtonStyle.danger),
        ):
            button = discord.ui.Button(
                label=label, emoji=emoji, style=style,
                custom_id=f"frs:stjd:decide:{case_id}:{decision}",
            )
            async def callback(interaction: discord.Interaction, selected=decision):
                await interaction.response.send_modal(STJDDecisionModal(self.cog, self.case_id, selected))
            button.callback = callback
            self.add_item(button)

        appeal = discord.ui.Button(
            label="Solicitar recurso", emoji="📨", style=discord.ButtonStyle.primary,
            custom_id=f"frs:stjd:appeal:{case_id}",
        )
        appeal.callback = self.open_appeal
        self.add_item(appeal)

        close_button = discord.ui.Button(
            label="Fechar ticket", emoji="🔒", style=discord.ButtonStyle.danger,
            custom_id=f"frs:stjd:close:{case_id}",
        )
        close_button.callback = self.open_close
        self.add_item(close_button)

    async def open_appeal(self, interaction: discord.Interaction):
        await interaction.response.send_modal(STJDAppealModal(self.cog, self.case_id))

    async def open_close(self, interaction: discord.Interaction):
        if not isinstance(interaction.user, discord.Member) or not is_management(interaction.user):
            await interaction.response.send_message("Você não é da Diretoria, aguarde um instante.", ephemeral=True)
            return
        await interaction.response.send_modal(STJDCloseTicketModal(self.cog, self.case_id))


class FRSSTJD(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        db.initialize()
        self._migrate_cases()

    @staticmethod
    def _migrate_cases():
        with db.connect() as conn:
            columns = {row["name"] for row in conn.execute("PRAGMA table_info(disciplinary_cases)")}
            if "reporter_id" not in columns:
                conn.execute("ALTER TABLE disciplinary_cases ADD COLUMN reporter_id INTEGER")
            if "ticket_channel_id" not in columns:
                conn.execute("ALTER TABLE disciplinary_cases ADD COLUMN ticket_channel_id INTEGER")
            if "decided_by" not in columns:
                conn.execute("ALTER TABLE disciplinary_cases ADD COLUMN decided_by INTEGER")
            if "appeal_reason" not in columns:
                conn.execute("ALTER TABLE disciplinary_cases ADD COLUMN appeal_reason TEXT NOT NULL DEFAULT ''")
            if "ticket_closed" not in columns:
                conn.execute("ALTER TABLE disciplinary_cases ADD COLUMN ticket_closed INTEGER NOT NULL DEFAULT 0")
            if "ticket_close_reason" not in columns:
                conn.execute("ALTER TABLE disciplinary_cases ADD COLUMN ticket_close_reason TEXT NOT NULL DEFAULT ''")
            if "ticket_closed_by" not in columns:
                conn.execute("ALTER TABLE disciplinary_cases ADD COLUMN ticket_closed_by INTEGER")
            if "ticket_closed_at" not in columns:
                conn.execute("ALTER TABLE disciplinary_cases ADD COLUMN ticket_closed_at TEXT")

    async def cog_load(self):
        self.bot.add_view(STJDPanelView(self))
        with db.connect() as conn:
            rows = conn.execute(
                "SELECT id FROM disciplinary_cases WHERE ticket_channel_id IS NOT NULL"
            ).fetchall()
        for row in rows:
            self.bot.add_view(STJDCaseView(self, int(row["id"])))

    @app_commands.command(name="myx-stjd-painel", description="Publicar o painel oficial de denúncias e processos do STJD.")
    async def publish_panel(self, interaction: discord.Interaction):
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            await interaction.response.send_message("Use este comando dentro do servidor MYX.", ephemeral=True)
            return
        if not is_management(interaction.user):
            await interaction.response.send_message("Acesso restrito à Presidência e à Diretoria autorizada.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True, thinking=True)
        embed = discord.Embed(
            title="⚖️ MYSTRIX · COMISSÃO DISCIPLINAR",
            description=(
                "Canal oficial para registro e acompanhamento de ocorrências disciplinares do clube MYSTRIX.\n\n"
                "⚖️ **Registrar denúncia** — envie um relato objetivo e, se possível, evidências.\n"
                "🔎 **Consultar processo** — consulte o andamento e a decisão de um processo.\n"
                "📨 **Recurso** — após uma decisão, o autor poderá solicitar revisão dentro do ticket."
            ),
            color=RED,
        )
        embed.add_field(
            name="Garantias do procedimento",
            value="Toda denúncia fica pendente até análise humana. O MYSTRIX OFFICIAL FC não aplica suspensão, multa ou qualquer punição automaticamente.",
            inline=False,
        )
        embed.set_footer(text="MYSTRIX OFFICIAL FC · Comissão disciplinar")
        message = await interaction.channel.send(embed=embed, view=STJDPanelView(self))
        try:
            await message.pin(reason="Painel oficial do STJD MYX")
        except (discord.Forbidden, discord.HTTPException):
            pass
        await interaction.followup.send(f"Painel do STJD publicado em {message.channel.mention}.", ephemeral=True)

    async def _director_roles(self, guild: discord.Guild) -> list[discord.Role]:
        return [role for role in guild.roles if role.name.casefold() in MANAGEMENT_ROLES]

    async def open_case(self, interaction: discord.Interaction, subject: str, allegation: str, evidence: str):
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            await interaction.response.send_message("Registre a denúncia dentro do servidor MYX.", ephemeral=True)
            return
        if len(subject) < 3 or len(allegation) < 10:
            await interaction.response.send_message("Assunto ou relato muito curto. Revise as informações.", ephemeral=True)
            return
        if evidence and not (evidence.startswith("https://") and len(evidence) <= 500):
            await interaction.response.send_message("A evidência deve ser um link HTTPS válido.", ephemeral=True)
            return

        await interaction.response.defer(ephemeral=True, thinking=True)
        with db.transaction() as conn:
            cur = conn.execute(
                """INSERT INTO disciplinary_cases(guild_id,player_id,subject,allegation,evidence,reporter_id)
                   VALUES(?,NULL,?,?,?,?)""",
                (interaction.guild_id, subject, allegation, evidence, interaction.user.id),
            )
            case_id = int(cur.lastrowid)
            db.audit(conn, interaction.guild_id, interaction.user.id, "disciplinary.reported", "case", case_id, subject)

        guild = interaction.guild
        director_roles = await self._director_roles(guild)
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            interaction.user: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, attach_files=True, embed_links=True),
        }
        if guild.me:
            overwrites[guild.me] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, manage_channels=True, manage_messages=True)
        for role in director_roles:
            overwrites[role] = discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True, manage_messages=True)

        category = None
        category_id = os.getenv("FRS_STJD_TICKETS_CATEGORY_ID", "").strip()
        if category_id.isdigit():
            candidate = guild.get_channel(int(category_id))
            if isinstance(candidate, discord.CategoryChannel):
                category = candidate
        try:
            channel = await guild.create_text_channel(
                name=f"stjd-{case_id}-{re.sub(r'[^a-z0-9]+', '-', subject.casefold()).strip('-')[:28] or 'denuncia'}"[:95],
                category=category,
                overwrites=overwrites,
                topic=f"MYX STJD case #{case_id} · reporter={interaction.user.id}",
                reason=f"Nova denúncia STJD MYX #{case_id}",
            )
            with db.transaction() as conn:
                conn.execute("UPDATE disciplinary_cases SET ticket_channel_id=? WHERE id=? AND guild_id=?", (channel.id, case_id, interaction.guild_id))
        except (discord.Forbidden, discord.HTTPException):
            with db.transaction() as conn:
                conn.execute("DELETE FROM disciplinary_cases WHERE id=? AND guild_id=? AND decision='pending'", (case_id, interaction.guild_id))
            await interaction.followup.send("Não consegui abrir o ticket. A equipe precisa conferir se o MYSTRIX OFFICIAL FC pode gerenciar canais.", ephemeral=True)
            return

        embed = discord.Embed(
            title=f"⚖️ Processo STJD · #{case_id}",
            description=(
                f"**Assunto:** {discord.utils.escape_markdown(subject)}\n"
                f"**Denunciante:** {interaction.user.mention}\n"
                f"**Relato:**\n{discord.utils.escape_markdown(allegation)}\n"
                f"**Evidência:** {evidence or 'Não informada'}\n\n"
                "**Situação:** Aguardando análise. Nenhuma punição foi aplicada."
            ),
            color=RED,
        )
        embed.set_footer(text="MYSTRIX OFFICIAL FC · Registro disciplinar")
        mentions = " ".join(role.mention for role in director_roles)
        content = f"{mentions} Nova denúncia aguardando análise." if mentions else "⚠️ Nenhum cargo da Diretoria foi encontrado. Confira FRS_MANAGEMENT_ROLE_NAMES."
        await channel.send(
            content=content,
            embed=embed,
            view=STJDCaseView(self, case_id),
            allowed_mentions=discord.AllowedMentions(roles=True, users=False, everyone=False),
        )
        await interaction.followup.send(f"Denúncia registrada como processo **#{case_id}**. Seu ticket privado: {channel.mention}. A decisão será feita pela equipe responsável.", ephemeral=True)

    async def lookup_case(self, interaction: discord.Interaction, case_id: int):
        if not interaction.guild:
            await interaction.response.send_message("Use no servidor MYX.", ephemeral=True)
            return
        with db.connect() as conn:
            row = conn.execute(
                "SELECT id,subject,decision,appeal_status,created_at,reporter_id,decided_at FROM disciplinary_cases WHERE id=? AND guild_id=?",
                (case_id, interaction.guild_id),
            ).fetchone()
        if not row:
            await interaction.response.send_message("Processo não encontrado.", ephemeral=True)
            return
        if row["reporter_id"] != interaction.user.id and not (isinstance(interaction.user, discord.Member) and is_management(interaction.user)):
            await interaction.response.send_message("Por privacidade, somente o denunciante e a Diretoria podem consultar este processo.", ephemeral=True)
            return
        embed = discord.Embed(title=f"⚖️ Processo STJD · #{case_id}", description=f"**Assunto:** {row['subject']}\n**Situação:** {row['decision']}\n**Recurso:** {row['appeal_status']}\n**Aberto em:** {row['created_at']}\n**Decidido em:** {row['decided_at'] or 'Ainda não decidido'}", color=RED)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    async def decide_case(self, interaction: discord.Interaction, case_id: int, decision: str, justification: str):
        if not interaction.guild or not isinstance(interaction.user, discord.Member) or not is_management(interaction.user):
            await interaction.response.send_message("Você não é da Diretoria, aguarde um instante.", ephemeral=True)
            return
        with db.transaction() as conn:
            row = conn.execute("SELECT decision,ticket_channel_id,subject FROM disciplinary_cases WHERE id=? AND guild_id=?", (case_id, interaction.guild_id)).fetchone()
            if not row or row["decision"] != "pending":
                await interaction.response.send_message("Este processo já foi decidido ou não existe.", ephemeral=True)
                return
            conn.execute(
                "UPDATE disciplinary_cases SET decision=?,decided_by=?,decided_at=CURRENT_TIMESTAMP WHERE id=? AND guild_id=? AND decision='pending'",
                (decision, interaction.user.id, case_id, interaction.guild_id),
            )
            db.audit(conn, interaction.guild_id, interaction.user.id, "disciplinary.decided", "case", case_id, f"{decision}: {justification}")
        await interaction.response.send_message(f"Decisão do processo #{case_id} registrada.", ephemeral=True)
        channel = interaction.guild.get_channel(row["ticket_channel_id"]) if row["ticket_channel_id"] else None
        if channel:
            embed = discord.Embed(title=f"Decisão do STJD · Processo #{case_id}", description=f"**Resultado:** {decision}\n**Fundamentação:** {discord.utils.escape_markdown(justification)}\n**Responsável:** {interaction.user.mention}\n\nO autor pode solicitar recurso pelo botão do ticket.", color=RED)
            await channel.send(embed=embed)

    async def close_ticket(self, interaction: discord.Interaction, case_id: int, reason: str):
        if not interaction.guild or not isinstance(interaction.user, discord.Member) or not is_management(interaction.user):
            await interaction.response.send_message("Você não é da Diretoria, aguarde um instante.", ephemeral=True)
            return
        if len(reason.strip()) < 5:
            await interaction.response.send_message("Informe um motivo válido para fechar o ticket.", ephemeral=True)
            return

        await interaction.response.defer(ephemeral=True, thinking=True)
        with db.transaction() as conn:
            row = conn.execute(
                "SELECT reporter_id,ticket_channel_id,subject,ticket_closed FROM disciplinary_cases WHERE id=? AND guild_id=?",
                (case_id, interaction.guild_id),
            ).fetchone()
            if not row:
                await interaction.followup.send("Processo não encontrado.", ephemeral=True)
                return
            if row["ticket_closed"]:
                await interaction.followup.send("Este ticket já foi fechado.", ephemeral=True)
                return
            conn.execute(
                """UPDATE disciplinary_cases
                   SET ticket_closed=1,ticket_close_reason=?,ticket_closed_by=?,ticket_closed_at=CURRENT_TIMESTAMP
                   WHERE id=? AND guild_id=? AND ticket_closed=0""",
                (reason.strip(), interaction.user.id, case_id, interaction.guild_id),
            )
            db.audit(conn, interaction.guild_id, interaction.user.id, "disciplinary.ticket_closed", "case", case_id, reason.strip())

        # Notify the reporter before deleting the private channel.
        dm_sent = False
        reporter_id = row["reporter_id"]
        if reporter_id:
            try:
                reporter_user = self.bot.get_user(reporter_id) or await self.bot.fetch_user(reporter_id)
                dm_embed = discord.Embed(
                    title="🔒 MYX — STJD | Ticket fechado",
                    description=(
                        "Seu ticket foi fechado pela Diretoria.\n\n"
                        f"**Motivo do encerramento:** {discord.utils.escape_markdown(reason.strip())}\n\n"
                        "Agradecemos por entrar em contato com a MYSTRIX."
                    ),
                    color=RED,
                )
                await reporter_user.send(embed=dm_embed)
                dm_sent = True
            except (discord.Forbidden, discord.HTTPException):
                dm_sent = False

        channel_deleted = False
        channel = interaction.guild.get_channel(row["ticket_channel_id"]) if row["ticket_channel_id"] else None
        if channel:
            try:
                await channel.delete(reason=f"Ticket STJD #{case_id} encerrado pela Diretoria: {reason.strip()[:400]}")
                channel_deleted = True
            except (discord.Forbidden, discord.HTTPException):
                channel_deleted = False

        status = "A pessoa recebeu a mensagem privada." if dm_sent else "Não foi possível enviar a mensagem privada (DM fechada ou bloqueada)."
        channel_status = "O canal privado foi excluído." if channel_deleted else "Não consegui excluir o canal; confira a permissão Gerenciar Canais do bot."
        await interaction.followup.send(
            f"Ticket do processo **#{case_id}** encerrado. {status} {channel_status} O registro e a justificativa permanecem salvos no histórico do STJD.",
            ephemeral=True,
        )

    async def request_appeal(self, interaction: discord.Interaction, case_id: int, reason: str):
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            await interaction.response.send_message("Use o recurso dentro do servidor MYX.", ephemeral=True)
            return
        with db.transaction() as conn:
            row = conn.execute("SELECT reporter_id,decision,appeal_status,ticket_channel_id,ticket_closed FROM disciplinary_cases WHERE id=? AND guild_id=?", (case_id, interaction.guild_id)).fetchone()
            if not row or row["reporter_id"] != interaction.user.id:
                await interaction.response.send_message("Somente o autor da denúncia pode solicitar recurso neste processo.", ephemeral=True)
                return
            if row["decision"] == "pending" or row["decision"] == "arquivado":
                await interaction.response.send_message("O recurso só pode ser solicitado após uma decisão de mérito.", ephemeral=True)
                return
            if row["ticket_closed"]:
                await interaction.response.send_message("Este ticket já foi fechado pela Diretoria.", ephemeral=True)
                return
            if row["appeal_status"] == "requested":
                await interaction.response.send_message("Este processo já possui um recurso solicitado.", ephemeral=True)
                return
            conn.execute("UPDATE disciplinary_cases SET appeal_status='requested',appeal_reason=? WHERE id=? AND guild_id=?", (reason, case_id, interaction.guild_id))
            db.audit(conn, interaction.guild_id, interaction.user.id, "disciplinary.appeal_requested", "case", case_id, reason)
        await interaction.response.send_message(f"Recurso do processo #{case_id} encaminhado à Diretoria.", ephemeral=True)
        channel = interaction.guild.get_channel(row["ticket_channel_id"]) if row["ticket_channel_id"] else None
        if channel:
            roles = await self._director_roles(interaction.guild)
            mentions = " ".join(role.mention for role in roles)
            await channel.send(f"{mentions} **Recurso solicitado pelo denunciante.**\n{discord.utils.escape_markdown(reason)}", allowed_mentions=discord.AllowedMentions(roles=True, users=False, everyone=False))


async def setup(bot: commands.Bot):
    await bot.add_cog(FRSSTJD(bot))
