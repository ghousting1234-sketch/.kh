from __future__ import annotations

import os
import re
import sqlite3
import unicodedata

import discord
from discord import app_commands
from discord.ext import commands

import frs_database as db
from frs_identity import MANAGEMENT_ROLES, is_management

RED = discord.Color.from_rgb(20, 184, 232)
VALID_DIVISIONS = {"Primeira Divisão", "Segunda Divisão"}


def _slug(value: str) -> str:
    value = unicodedata.normalize("NFKD", value)
    value = "".join(ch for ch in value if not unicodedata.combining(ch))
    value = re.sub(r"[^a-zA-Z0-9]+", "-", value.casefold()).strip("-")
    return value[:35] or "solicitacao"


def _make_short_name(name: str, request_id: int) -> str:
    words = re.findall(r"[A-Za-zÀ-ÿ0-9]+", name)
    initials = "".join(word[0] for word in words).upper()
    base = initials if len(initials) >= 2 else (words[0][:4].upper() if words else "CLUB")
    base = re.sub(r"[^A-Z0-9]", "", base)[:5] or "CLUB"
    return f"{base}{request_id % 1000:03d}"[:8]


class ClubRequestModal(discord.ui.Modal, title="Solicitar cadastro de clube"):
    club_name = discord.ui.TextInput(
        label="Nome oficial do clube",
        placeholder="Digite o nome do seu clube",
        min_length=2,
        max_length=60,
    )

    def __init__(self, cog: "FRSClubCenter"):
        super().__init__()
        self.cog = cog

    async def on_submit(self, interaction: discord.Interaction):
        await self.cog.create_request(interaction, str(self.club_name).strip())


class ClubRequestPanel(discord.ui.View):
    def __init__(self, cog: "FRSClubCenter"):
        super().__init__(timeout=None)
        self.cog = cog

    @discord.ui.button(label="Cadastrar clube", emoji="➕", style=discord.ButtonStyle.success, custom_id="frs:clubs:request")
    async def request(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(ClubRequestModal(self.cog))

    @discord.ui.button(label="Ver clubes aprovados", emoji="🛡️", style=discord.ButtonStyle.secondary, custom_id="frs:clubs:list")
    async def list_clubs(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.cog.show_approved_clubs(interaction)

    @discord.ui.button(label="Como funciona", emoji="❔", style=discord.ButtonStyle.secondary, custom_id="frs:clubs:help")
    async def help(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = discord.Embed(
            title="Como cadastrar um clube na MYX",
            description=(
                "1. Clique em **Cadastrar clube** e informe o nome oficial.\n"
                "2. O MYSTRIX OFFICIAL FC abrirá um ticket privado.\n"
                "3. A Diretoria analisará a solicitação.\n"
                "4. Após a aprovação, o sistema criará o registro e gerará o ID e a sigla."
            ),
            color=RED,
        )
        embed.set_footer(text="MYX · MYSTRIX OFFICIAL FC")
        await interaction.response.send_message(embed=embed, ephemeral=True)


class ClubRequestDecisionView(discord.ui.View):
    def __init__(self, cog: "FRSClubCenter", request_id: int):
        super().__init__(timeout=None)
        self.cog = cog
        self.request_id = request_id
        approve = discord.ui.Button(
            label="Aprovar", emoji="✅", style=discord.ButtonStyle.success,
            custom_id=f"frs:clubs:approve:{request_id}",
        )
        reject = discord.ui.Button(
            label="Rejeitar", emoji="❌", style=discord.ButtonStyle.danger,
            custom_id=f"frs:clubs:reject:{request_id}",
        )
        approve.callback = self.approve
        reject.callback = self.reject
        self.add_item(approve)
        self.add_item(reject)

    async def approve(self, interaction: discord.Interaction):
        await self.cog.decide_request(interaction, self.request_id, "approved")

    async def reject(self, interaction: discord.Interaction):
        await self.cog.decide_request(interaction, self.request_id, "rejected")


class FRSClubCenter(commands.Cog):
    """Public club-request panel and private director review tickets."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        db.initialize()

    async def cog_load(self):
        self.bot.add_view(ClubRequestPanel(self))
        with db.connect() as conn:
            pending = conn.execute("SELECT id FROM club_requests WHERE status='pending'").fetchall()
        for row in pending:
            self.bot.add_view(ClubRequestDecisionView(self, int(row["id"])))

    @app_commands.command(name="myx-clubes-painel", description="Publicar o painel de cadastro e consulta de clubes.")
    async def publish_clubs_panel(self, interaction: discord.Interaction):
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            await interaction.response.send_message("Use este comando no servidor MYSTRIX OFFICIAL FC.", ephemeral=True)
            return
        if not is_management(interaction.user):
            await interaction.response.send_message("Acesso restrito à Presidência e à Diretoria.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True, thinking=True)
        embed = discord.Embed(
            title="🛡️ MYSTRIX · CLUBES & PARCEIROS",
            description=(
                "Bem-vindo à Central de Clubes da MYSTRIX OFFICIAL FC.\n\n"
                "Use os botões abaixo para solicitar o cadastro do seu clube ou consultar "
                "as equipes oficialmente aprovadas.\n\n"
                "📨 **Cadastro:** informe somente o nome do clube.\n"
                "🔒 **Análise:** a solicitação será encaminhada à Diretoria em um ticket privado.\n"
                "🆔 **Identificação:** o MYSTRIX OFFICIAL FC gera o ID e a sigla após a aprovação."
            ),
            color=RED,
        )
        embed.add_field(
            name="Importante",
            value="Enviar uma solicitação não significa que o clube já foi aprovado. Aguarde a decisão oficial da Diretoria.",
            inline=False,
        )
        embed.set_footer(text="MYSTRIX OFFICIAL FC · MYSTRIX OFFICIAL FC · cadastro de equipes parceiras")
        message = await interaction.channel.send(embed=embed, view=ClubRequestPanel(self))
        try:
            await message.pin(reason="Painel oficial da Central de Clubes MYX")
        except (discord.Forbidden, discord.HTTPException):
            pass
        await interaction.followup.send(
            f"Painel da Central de Clubes publicado em {message.channel.mention}.",
            ephemeral=True,
        )

    async def show_approved_clubs(self, interaction: discord.Interaction):
        if not interaction.guild:
            await interaction.response.send_message("Use no servidor MYX.", ephemeral=True)
            return
        with db.connect() as conn:
            rows = conn.execute(
                """SELECT id,name,short_name,division FROM clubs
                   WHERE guild_id=? AND status='approved'
                   ORDER BY division,name COLLATE NOCASE LIMIT 40""",
                (interaction.guild_id,),
            ).fetchall()
        embed = discord.Embed(title="🛡️ Clubes oficiais da MYX", color=RED)
        if rows:
            embed.description = "\n".join(
                f"**{row['name']}** · {row['short_name']} · {row['division']} · MYX-C{row['id']:04d}"
                for row in rows
            )
        else:
            embed.description = "Ainda não há clubes aprovados cadastrados."
        await interaction.response.send_message(embed=embed, ephemeral=True)

    async def _director_roles(self, guild: discord.Guild) -> list[discord.Role]:
        return [role for role in guild.roles if role.name.casefold() in MANAGEMENT_ROLES]

    async def create_request(self, interaction: discord.Interaction, name: str):
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            await interaction.response.send_message("Faça a solicitação dentro do servidor MYX.", ephemeral=True)
            return
        name = " ".join(name.split()).strip()
        if len(name) < 2 or len(name) > 60:
            await interaction.response.send_message("O nome precisa ter entre 2 e 60 caracteres.", ephemeral=True)
            return
        with db.connect() as conn:
            duplicate = conn.execute(
                """SELECT id FROM club_requests WHERE guild_id=? AND requester_id=?
                   AND status='pending' LIMIT 1""",
                (interaction.guild_id, interaction.user.id),
            ).fetchone()
            existing = conn.execute(
                """SELECT id FROM clubs WHERE guild_id=? AND name=? COLLATE NOCASE
                   AND status IN ('pending','approved') LIMIT 1""",
                (interaction.guild_id, name),
            ).fetchone()
            pending_name = conn.execute(
                """SELECT id FROM club_requests WHERE guild_id=? AND club_name=? COLLATE NOCASE
                   AND status='pending' LIMIT 1""",
                (interaction.guild_id, name),
            ).fetchone()
        if duplicate:
            await interaction.response.send_message(
                "Você já possui uma solicitação de clube em análise. Continue pelo ticket que já foi aberto.",
                ephemeral=True,
            )
            return
        if existing or pending_name:
            await interaction.response.send_message(
                "Esse nome já está cadastrado ou possui uma solicitação aguardando aprovação.",
                ephemeral=True,
            )
            return

        await interaction.response.defer(ephemeral=True, thinking=True)
        division = os.getenv("FRS_NEW_CLUB_DEFAULT_DIVISION", "Segunda Divisão").strip()
        if division not in VALID_DIVISIONS:
            division = "Segunda Divisão"
        with db.transaction() as conn:
            cur = conn.execute(
                """INSERT INTO club_requests(guild_id,requester_id,club_name,division,status)
                   VALUES(?,?,?,?,'pending')""",
                (interaction.guild_id, interaction.user.id, name, division),
            )
            request_id = int(cur.lastrowid)

        guild = interaction.guild
        director_roles = await self._director_roles(guild)
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            interaction.user: discord.PermissionOverwrite(
                view_channel=True, send_messages=True, read_message_history=True,
                attach_files=True, embed_links=True,
            ),
        }
        if guild.me:
            overwrites[guild.me] = discord.PermissionOverwrite(
                view_channel=True, send_messages=True, read_message_history=True,
                manage_channels=True, manage_messages=True,
            )
        for role in director_roles:
            overwrites[role] = discord.PermissionOverwrite(
                view_channel=True, send_messages=True, read_message_history=True,
                manage_messages=True,
            )

        category = None
        category_id = os.getenv("FRS_CLUB_TICKETS_CATEGORY_ID", "").strip()
        if category_id.isdigit():
            candidate = guild.get_channel(int(category_id))
            if isinstance(candidate, discord.CategoryChannel):
                category = candidate

        try:
            channel = await guild.create_text_channel(
                name=f"clube-{request_id}-{_slug(name)}"[:95],
                category=category,
                overwrites=overwrites,
                topic=f"MYX club request #{request_id} · requester={interaction.user.id}",
                reason=f"Solicitação de cadastro de clube MYX #{request_id}",
            )
            with db.transaction() as conn:
                conn.execute(
                    "UPDATE club_requests SET ticket_channel_id=? WHERE id=? AND guild_id=?",
                    (channel.id, request_id, interaction.guild_id),
                )
                db.audit(conn, interaction.guild_id, interaction.user.id,
                         "club.requested", "club_request", request_id, name)
        except (discord.Forbidden, discord.HTTPException):
            with db.transaction() as conn:
                conn.execute("DELETE FROM club_requests WHERE id=?", (request_id,))
            await interaction.followup.send(
                "Não consegui abrir o ticket. A equipe precisa conferir se o MYSTRIX OFFICIAL FC tem permissão para gerenciar canais.",
                ephemeral=True,
            )
            return

        embed = discord.Embed(
            title=f"📨 Solicitação de clube · #{request_id}",
            description=(
                f"**Clube solicitado:** {discord.utils.escape_markdown(name)}\n"
                f"**Solicitante:** {interaction.user.mention}\n"
                f"**Divisão inicial:** {division}\n"
                "**Status:** Aguardando análise da Diretoria"
            ),
            color=RED,
        )
        embed.set_footer(text="MYSTRIX OFFICIAL FC · Decisão exclusiva da Diretoria")
        mentions = " ".join(role.mention for role in director_roles)
        content = f"{mentions} Nova solicitação de cadastro de clube." if mentions else (
            "⚠️ Não encontrei cargos da Diretoria configurados. Confira FRS_MANAGEMENT_ROLE_NAMES."
        )
        await channel.send(
            content=content,
            embed=embed,
            view=ClubRequestDecisionView(self, request_id),
            allowed_mentions=discord.AllowedMentions(roles=True, users=False, everyone=False),
        )
        await interaction.followup.send(
            f"✅ Solicitação enviada! Seu ticket privado foi aberto: {channel.mention}. Aguarde a Diretoria.",
            ephemeral=True,
        )

    async def decide_request(self, interaction: discord.Interaction, request_id: int, decision: str):
        if not interaction.guild or not isinstance(interaction.user, discord.Member) or not is_management(interaction.user):
            await interaction.response.send_message(
                "Você não é da Diretoria, aguarde um instante.", ephemeral=True
            )
            return
        with db.connect() as conn:
            request = conn.execute(
                "SELECT * FROM club_requests WHERE id=? AND guild_id=?",
                (request_id, interaction.guild_id),
            ).fetchone()
        if not request or request["status"] != "pending":
            await interaction.response.send_message(
                "Essa solicitação já foi analisada ou não existe. Nenhuma alteração foi feita.",
                ephemeral=True,
            )
            return

        if decision == "approved":
            with db.connect() as conn:
                total = conn.execute(
                    """SELECT COUNT(*) FROM clubs WHERE guild_id=? AND division=?
                       AND status='approved'""",
                    (interaction.guild_id, request["division"]),
                ).fetchone()[0]
            if total >= 12:
                await interaction.response.send_message(
                    f"A {request['division']} já atingiu o limite de 12 clubes. Nenhuma alteração foi feita.",
                    ephemeral=True,
                )
                return
            try:
                with db.transaction() as conn:
                    base = _make_short_name(request["club_name"], request_id)
                    short_name = base
                    suffix = 0
                    while conn.execute(
                        "SELECT 1 FROM clubs WHERE guild_id=? AND short_name=?",
                        (interaction.guild_id, short_name),
                    ).fetchone():
                        suffix += 1
                        short_name = f"{base[:5]}{suffix:03d}"[:8]
                    cur = conn.execute(
                        """INSERT INTO clubs(guild_id,name,short_name,division,status)
                           VALUES(?,?,?,?,'approved')""",
                        (interaction.guild_id, request["club_name"], short_name, request["division"]),
                    )
                    club_id = int(cur.lastrowid)
                    conn.execute(
                        """UPDATE club_requests SET status='approved',approved_club_id=?,
                           decided_by=?,decided_at=CURRENT_TIMESTAMP WHERE id=? AND status='pending'""",
                        (club_id, interaction.user.id, request_id),
                    )
                    db.audit(conn, interaction.guild_id, interaction.user.id,
                             "club.request_approved", "club", club_id,
                             f"request={request_id};name={request['club_name']}")
            except sqlite3.IntegrityError:
                await interaction.response.send_message(
                    "Não foi possível aprovar: já existe um clube com esse nome. A solicitação continua pendente para revisão.",
                    ephemeral=True,
                )
                return
            result = (
                f"✅ **Clube aprovado!**\n"
                f"**Nome:** {request['club_name']}\n"
                f"**Sigla automática:** {short_name}\n"
                f"**ID MYX:** MYX-C{club_id:04d}\n"
                f"**Divisão:** {request['division']}"
            )
        else:
            with db.transaction() as conn:
                conn.execute(
                    """UPDATE club_requests SET status='rejected',decided_by=?,
                       decided_at=CURRENT_TIMESTAMP WHERE id=? AND status='pending'""",
                    (interaction.user.id, request_id),
                )
                db.audit(conn, interaction.guild_id, interaction.user.id,
                         "club.request_rejected", "club_request", request_id,
                         request["club_name"])
            result = f"❌ A solicitação de **{request['club_name']}** foi rejeitada pela Diretoria."

        await interaction.response.edit_message(
            content=f"Análise concluída por {interaction.user.mention}.",
            embed=discord.Embed(title="MYX · Resultado da análise", description=result, color=RED),
            view=None,
        )
        channel = interaction.guild.get_channel(request["ticket_channel_id"]) if request["ticket_channel_id"] else interaction.channel
        if channel:
            try:
                await channel.send(result)
                await channel.edit(
                    name=f"clube-{decision}-{request_id}"[:95],
                    reason=f"Solicitação MYX #{request_id} finalizada",
                )
            except (discord.Forbidden, discord.HTTPException):
                pass


async def setup(bot: commands.Bot):
    await bot.add_cog(FRSClubCenter(bot))
