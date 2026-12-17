from __future__ import annotations

import os
import re
import discord
from discord import app_commands
from discord.ext import commands

import frs_database as db


def names_from_env(key: str, fallback: str) -> set[str]:
    return {part.strip().casefold() for part in os.getenv(key, fallback).split(",") if part.strip()}


MANAGEMENT_ROLES = names_from_env(
    "FRS_MANAGEMENT_ROLE_NAMES",
    "Presidente,Vice-presidente,Diretoria,Diretor Executivo,Diretor de Competições,Secretário-geral",
)
STAFF_ROLES = names_from_env("FRS_MATCH_STAFF_ROLE_NAMES", ",".join(MANAGEMENT_ROLES))


def is_staff(member: discord.Member) -> bool:
    return any(role.name.casefold() in STAFF_ROLES for role in member.roles)


def ensure_tables() -> None:
    with db.connect() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS friendly_match_queue (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id INTEGER NOT NULL,
            club_id INTEGER NOT NULL,
            requested_by INTEGER NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(guild_id, club_id)
        );
        CREATE INDEX IF NOT EXISTS idx_friendly_match_queue_order
            ON friendly_match_queue(guild_id, created_at);
        CREATE TABLE IF NOT EXISTS friendly_match_tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id INTEGER NOT NULL,
            channel_id INTEGER,
            home_club_id INTEGER NOT NULL,
            away_club_id INTEGER NOT NULL,
            home_requested_by INTEGER NOT NULL,
            away_requested_by INTEGER NOT NULL,
            status TEXT NOT NULL DEFAULT 'creating',
            reward TEXT NOT NULL DEFAULT '',
            home_score INTEGER,
            away_score INTEGER,
            assigned_staff_id INTEGER,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            closed_at TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_friendly_match_tickets_open
            ON friendly_match_tickets(guild_id, status);
        CREATE TABLE IF NOT EXISTS friendly_match_reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            guild_id INTEGER NOT NULL,
            ticket_id INTEGER NOT NULL,
            reporter_id INTEGER NOT NULL,
            report_text TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'received',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        """)
        ticket_columns = {row["name"] for row in conn.execute("PRAGMA table_info(friendly_match_tickets)")}
        for column in ("home_score", "away_score", "assigned_staff_id"):
            if column not in ticket_columns:
                conn.execute(f"ALTER TABLE friendly_match_tickets ADD COLUMN {column} INTEGER")


class ReportModal(discord.ui.Modal, title="Registrar denúncia do amistoso"):
    details = discord.ui.TextInput(
        label="O que aconteceu?",
        placeholder="Descreva os fatos, sem acusações sem fundamento. A equipe analisará.",
        style=discord.TextStyle.paragraph,
        min_length=10,
        max_length=1500,
    )

    def __init__(self, cog: "FRSMatchmaking", ticket_id: int):
        super().__init__()
        self.cog = cog
        self.ticket_id = ticket_id

    async def on_submit(self, interaction: discord.Interaction):
        await self.cog.record_report(interaction, self.ticket_id, str(self.details))


class RewardModal(discord.ui.Modal, title="Definir recompensa oficial"):
    reward = discord.ui.TextInput(
        label="Recompensa autorizada",
        placeholder="Ex.: 500 créditos MYX fictícios / Sem recompensa",
        max_length=300,
    )

    def __init__(self, cog: "FRSMatchmaking", ticket_id: int):
        super().__init__()
        self.cog = cog
        self.ticket_id = ticket_id

    async def on_submit(self, interaction: discord.Interaction):
        await self.cog.set_reward(interaction, self.ticket_id, str(self.reward))


class ResultModal(discord.ui.Modal, title="Registrar resultado do amistoso"):
    home_score = discord.ui.TextInput(label="Gols do primeiro clube", placeholder="0 a 99", max_length=2)
    away_score = discord.ui.TextInput(label="Gols do segundo clube", placeholder="0 a 99", max_length=2)

    def __init__(self, cog: "FRSMatchmaking", ticket_id: int):
        super().__init__()
        self.cog = cog
        self.ticket_id = ticket_id

    async def on_submit(self, interaction: discord.Interaction):
        home = str(self.home_score).strip()
        away = str(self.away_score).strip()
        if not home.isdigit() or not away.isdigit() or int(home) > 99 or int(away) > 99:
            await interaction.response.send_message("Informe placares inteiros entre 0 e 99.", ephemeral=True)
            return
        await self.cog.record_result(interaction, self.ticket_id, int(home), int(away))


class TicketView(discord.ui.View):
    def __init__(self, cog: "FRSMatchmaking", ticket_id: int):
        super().__init__(timeout=None)
        self.cog = cog
        self.ticket_id = ticket_id
        self.add_item(discord.ui.Button(
            label="Denunciar ocorrência", emoji="🚩", style=discord.ButtonStyle.danger,
            custom_id=f"frs:match:report:{ticket_id}",
        ))
        self.add_item(discord.ui.Button(
            label="Definir recompensa", emoji="🏆", style=discord.ButtonStyle.primary,
            custom_id=f"frs:match:reward:{ticket_id}",
        ))
        self.add_item(discord.ui.Button(
            label="Registrar resultado", emoji="📊", style=discord.ButtonStyle.success,
            custom_id=f"frs:match:result:{ticket_id}",
        ))
        self.add_item(discord.ui.Button(
            label="Assumir atendimento", emoji="👮", style=discord.ButtonStyle.secondary,
            custom_id=f"frs:match:claim:{ticket_id}",
        ))
        self.add_item(discord.ui.Button(
            label="Encerrar ticket", emoji="🔒", style=discord.ButtonStyle.secondary,
            custom_id=f"frs:match:close:{ticket_id}",
        ))
        self.children[0].callback = self.report_callback
        self.children[1].callback = self.reward_callback
        self.children[2].callback = self.result_callback
        self.children[3].callback = self.claim_callback
        self.children[4].callback = self.close_callback

    async def report_callback(self, interaction: discord.Interaction):
        await interaction.response.send_modal(ReportModal(self.cog, self.ticket_id))

    async def reward_callback(self, interaction: discord.Interaction):
        if not isinstance(interaction.user, discord.Member) or not is_staff(interaction.user):
            await interaction.response.send_message("Somente a equipe responsável pode definir a recompensa.", ephemeral=True)
            return
        await interaction.response.send_modal(RewardModal(self.cog, self.ticket_id))

    async def result_callback(self, interaction: discord.Interaction):
        if not isinstance(interaction.user, discord.Member) or not is_staff(interaction.user):
            await interaction.response.send_message("Somente a equipe responsável pode registrar o placar.", ephemeral=True)
            return
        await interaction.response.send_modal(ResultModal(self.cog, self.ticket_id))

    async def claim_callback(self, interaction: discord.Interaction):
        await self.cog.claim_ticket(interaction, self.ticket_id)

    async def close_callback(self, interaction: discord.Interaction):
        await self.cog.close_ticket(interaction, self.ticket_id)


class MatchmakingPanel(discord.ui.View):
    def __init__(self, cog: "FRSMatchmaking"):
        super().__init__(timeout=None)
        self.cog = cog

    @discord.ui.button(
        label="Procurar amistoso", emoji="⚽", style=discord.ButtonStyle.success,
        custom_id="frs:matchmaking:join",
    )
    async def search(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.cog.join_queue(interaction)

    @discord.ui.button(
        label="Sair da fila", emoji="✖️", style=discord.ButtonStyle.secondary,
        custom_id="frs:matchmaking:leave",
    )
    async def leave(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.cog.leave_queue(interaction)


class FRSMatchmaking(commands.Cog):
    """Fila de amistosos com tickets privados, denúncias e recompensa aprovada pela equipe."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        db.initialize()
        ensure_tables()

    async def cog_load(self):
        self.bot.add_view(MatchmakingPanel(self))
        with db.connect() as conn:
            rows = conn.execute(
                "SELECT id FROM friendly_match_tickets WHERE status='open' AND channel_id IS NOT NULL"
            ).fetchall()
        for row in rows:
            self.bot.add_view(TicketView(self, row["id"]))

    async def publish_panel(self, channel: discord.abc.Messageable):
        embed = discord.Embed(
            title="⚽ MYSTRIX OFFICIAL FC · CENTRAL DE AMISTOSOS",
            description=(
                "Seu clube quer jogar? Clique em **Procurar amistoso**.\n\n"
                "• O sistema procura outro clube que também esteja na fila.\n"
                "• Quando encontrar, abre um ticket privado para os dois elencos registrados.\n"
                "• A equipe responsável acompanha o ticket, recebe denúncias e publica a recompensa autorizada.\n"
                "• Use **Sair da fila** se mudar de ideia."
            ),
            color=discord.Color.from_rgb(20, 184, 232),
        )
        embed.set_footer(text="MYSTRIX OFFICIAL FC · Respeito, fair play e partidas organizadas")
        message = await channel.send(embed=embed, view=MatchmakingPanel(self))
        try:
            await message.pin(reason="Painel permanente de procura de amistosos MYX")
        except (discord.Forbidden, discord.HTTPException):
            pass

    async def _authorized_club(self, interaction: discord.Interaction) -> int | None:
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            await interaction.response.send_message("Use este painel dentro do servidor MYX.", ephemeral=True)
            return None
        with db.connect() as conn:
            rows = conn.execute(
                """SELECT p.club_id,c.name FROM players p
                   JOIN clubs c ON c.id=p.club_id
                   WHERE p.guild_id=? AND p.discord_id=? AND p.status='active'
                     AND c.status='approved'
                   ORDER BY p.id""",
                (interaction.guild_id, interaction.user.id),
            ).fetchall()
        if not rows:
            await interaction.response.send_message(
                "Seu Discord ainda não está vinculado a um jogador ativo de um clube aprovado. Peça à Diretoria para vincular seu MYX ID.",
                ephemeral=True,
            )
            return None
        club_ids = {row["club_id"] for row in rows}
        if len(club_ids) > 1:
            await interaction.response.send_message(
                "Seu cadastro está vinculado a mais de um clube. A Diretoria precisa corrigir o vínculo antes de entrar na fila.",
                ephemeral=True,
            )
            return None
        return rows[0]["club_id"]

    async def join_queue(self, interaction: discord.Interaction):
        club_id = await self._authorized_club(interaction)
        if club_id is None:
            return
        guild = interaction.guild
        matched = None
        with db.transaction() as conn:
            existing_ticket = conn.execute(
                """SELECT id FROM friendly_match_tickets
                   WHERE guild_id=? AND status IN ('creating','open')
                     AND (home_club_id=? OR away_club_id=?) LIMIT 1""",
                (guild.id, club_id, club_id),
            ).fetchone()
            if existing_ticket:
                await interaction.response.send_message(
                    f"Seu clube já está organizando o amistoso no ticket #{existing_ticket['id']}.",
                    ephemeral=True,
                )
                return
            waiting = conn.execute(
                """SELECT q.*,c.name AS club_name FROM friendly_match_queue q
                   JOIN clubs c ON c.id=q.club_id
                   WHERE q.guild_id=? AND q.club_id<>?
                   ORDER BY q.created_at,q.id LIMIT 1""",
                (guild.id, club_id),
            ).fetchone()
            if waiting:
                conn.execute("DELETE FROM friendly_match_queue WHERE id=?", (waiting["id"],))
                cur = conn.execute(
                    """INSERT INTO friendly_match_tickets
                       (guild_id,home_club_id,away_club_id,home_requested_by,away_requested_by,status)
                       VALUES(?,?,?,?,?,'creating')""",
                    (guild.id, waiting["club_id"], club_id, waiting["requested_by"], interaction.user.id),
                )
                matched = {
                    "id": cur.lastrowid,
                    "home_id": waiting["club_id"],
                    "away_id": club_id,
                    "home_name": waiting["club_name"],
                    "home_requested_by": waiting["requested_by"],
                    "away_requested_by": interaction.user.id,
                }
            else:
                conn.execute(
                    "INSERT OR IGNORE INTO friendly_match_queue(guild_id,club_id,requested_by) VALUES(?,?,?)",
                    (guild.id, club_id, interaction.user.id),
                )
                queued = conn.execute(
                    "SELECT requested_by FROM friendly_match_queue WHERE guild_id=? AND club_id=?",
                    (guild.id, club_id),
                ).fetchone()
                if queued["requested_by"] != interaction.user.id:
                    await interaction.response.send_message(
                        "Seu clube já está na fila de amistosos. Aguarde outro clube aparecer.",
                        ephemeral=True,
                    )
                    return
        if not matched:
            await interaction.response.send_message(
                "🔎 **Seu clube entrou na fila!** Vou avisar quando outro clube procurar um amistoso.",
                ephemeral=True,
            )
            return
        try:
            channel = await self._create_ticket_channel(guild, matched)
        except (discord.Forbidden, discord.HTTPException, RuntimeError) as exc:
            with db.transaction() as conn:
                conn.execute(
                    "UPDATE friendly_match_tickets SET status='failed' WHERE id=?",
                    (matched["id"],),
                )
                conn.execute(
                    "INSERT OR IGNORE INTO friendly_match_queue(guild_id,club_id,requested_by) VALUES(?,?,?)",
                    (guild.id, matched["home_id"], matched["home_requested_by"]),
                )
                conn.execute(
                    "INSERT OR IGNORE INTO friendly_match_queue(guild_id,club_id,requested_by) VALUES(?,?,?)",
                    (guild.id, matched["away_id"], matched["away_requested_by"]),
                )
            await interaction.response.send_message(
                "Encontrei outro clube, mas não consegui abrir o ticket. Avise a Diretoria para conferir a permissão **Gerenciar canais** do bot.",
                ephemeral=True,
            )
            return
        with db.transaction() as conn:
            conn.execute(
                "UPDATE friendly_match_tickets SET channel_id=?,status='open' WHERE id=?",
                (channel.id, matched["id"]),
            )
            db.audit(conn, guild.id, interaction.user.id, "friendly.match_ticket_opened",
                     "friendly_match_ticket", matched["id"],
                     f"home={matched['home_id']};away={matched['away_id']}")
        await interaction.response.send_message(
            f"🎉 **Amistoso encontrado!** O ticket privado foi aberto: {channel.mention}",
            ephemeral=True,
        )
        home = matched["home_name"]
        with db.connect() as conn:
            away = conn.execute("SELECT name FROM clubs WHERE id=?", (matched["away_id"],)).fetchone()
        staff_mentions = " ".join(role.mention for role in guild.roles if role.name.casefold() in STAFF_ROLES)
        intro = discord.Embed(
            title="🤝 AMISTOSO ENCONTRADO",
            description=(
                f"**{home} x {away['name']}**\n\n"
                "Os dois clubes podem conversar e combinar os detalhes aqui. "
                "A equipe MYX acompanha este espaço.\n\n"
                "**Recompensa:** aguardando definição da equipe responsável.\n"
                "**Fair play:** cheats, exploração de falhas, assédio e condutas antidesportivas podem ser denunciados pelo botão abaixo. "
                "Denúncias serão analisadas por pessoas responsáveis; não há punição automática."
            ),
            color=discord.Color.from_rgb(20, 184, 232),
        )
        await channel.send(
            f"⚽ <@{matched['home_requested_by']}> <@{matched['away_requested_by']}> · **{home} x {away['name']}**"
            + (f"\n{staff_mentions}" if staff_mentions else ""),
            embed=intro,
            view=TicketView(self, matched["id"]),
            allowed_mentions=discord.AllowedMentions(roles=True, users=True, everyone=False),
        )

    async def _create_ticket_channel(self, guild: discord.Guild, matched: dict) -> discord.TextChannel:
        bot_member = guild.me or guild.get_member(self.bot.user.id)
        if bot_member is None or not bot_member.guild_permissions.manage_channels:
            raise RuntimeError("missing manage_channels")
        category = None
        raw_category = os.getenv("FRS_FRIENDLY_CATEGORY_ID", "").strip()
        if raw_category.isdigit():
            category = guild.get_channel(int(raw_category))
            if category is not None and not isinstance(category, discord.CategoryChannel):
                category = None
        if category is None:
            category = discord.utils.get(guild.categories, name="MYX · Amistosos")
        if category is None:
            category = await guild.create_category("MYX · Amistosos")
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            bot_member: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True, read_message_history=True),
        }
        with db.connect() as conn:
            rows = conn.execute(
                """SELECT discord_id FROM players
                   WHERE guild_id=? AND club_id IN (?,?) AND status='active' AND discord_id IS NOT NULL""",
                (guild.id, matched["home_id"], matched["away_id"]),
            ).fetchall()
        participant_ids = {row["discord_id"] for row in rows}
        participant_ids.update((matched["home_requested_by"], matched["away_requested_by"]))
        for user_id in participant_ids:
            member = guild.get_member(int(user_id))
            if member is None:
                try:
                    member = await guild.fetch_member(int(user_id))
                except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                    continue
            overwrites[member] = discord.PermissionOverwrite(
                view_channel=True, send_messages=True, read_message_history=True,
                attach_files=True, embed_links=True,
            )
        for role in guild.roles:
            if role.name.casefold() in STAFF_ROLES:
                overwrites[role] = discord.PermissionOverwrite(
                    view_channel=True, send_messages=True, read_message_history=True,
                    manage_messages=True,
                )
        slug = re.sub(r"[^a-z0-9-]+", "-", f"amistoso-{matched['id']}-{matched['home_name'].casefold()}".replace(" ", "-")).strip("-")[:90]
        return await guild.create_text_channel(
            slug or f"amistoso-{matched['id']}",
            category=category,
            overwrites=overwrites,
            topic=f"MYX friendly ticket #{matched['id']} · Clubes {matched['home_id']} x {matched['away_id']}",
            reason="Abertura automática de ticket de amistoso MYX",
        )

    async def leave_queue(self, interaction: discord.Interaction):
        club_id = await self._authorized_club(interaction)
        if club_id is None:
            return
        with db.transaction() as conn:
            removed = conn.execute(
                "DELETE FROM friendly_match_queue WHERE guild_id=? AND club_id=?",
                (interaction.guild_id, club_id),
            ).rowcount
        await interaction.response.send_message(
            "Seu clube saiu da fila." if removed else "Seu clube não estava na fila.",
            ephemeral=True,
        )

    async def record_report(self, interaction: discord.Interaction, ticket_id: int, report_text: str):
        if not interaction.guild or not isinstance(interaction.channel, discord.TextChannel):
            await interaction.response.send_message("Denúncias devem ser enviadas dentro do ticket.", ephemeral=True)
            return
        with db.transaction() as conn:
            ticket = conn.execute(
                "SELECT * FROM friendly_match_tickets WHERE id=? AND guild_id=? AND channel_id=? AND status='open'",
                (ticket_id, interaction.guild_id, interaction.channel_id),
            ).fetchone()
            if not ticket:
                await interaction.response.send_message("Este ticket não está ativo.", ephemeral=True)
                return
            cur = conn.execute(
                """INSERT INTO friendly_match_reports(guild_id,ticket_id,reporter_id,report_text)
                   VALUES(?,?,?,?)""",
                (interaction.guild_id, ticket_id, interaction.user.id, report_text.strip()),
            )
            db.audit(conn, interaction.guild_id, interaction.user.id, "friendly.report_received",
                     "friendly_match_report", cur.lastrowid, f"ticket={ticket_id}")
        await interaction.response.send_message(
            "🚩 Denúncia registrada e encaminhada à equipe responsável. Se houver evidências, envie-as neste ticket para análise.",
            ephemeral=True,
        )
        staff_mentions = " ".join(role.mention for role in interaction.guild.roles if role.name.casefold() in STAFF_ROLES)
        await interaction.channel.send(
            f"🚩 Nova denúncia registrada por {interaction.user.mention}. {staff_mentions}\n"
            f"**Relato:** {report_text.strip()}",
            allowed_mentions=discord.AllowedMentions(roles=True, users=False),
        )

    async def set_reward(self, interaction: discord.Interaction, ticket_id: int, reward: str):
        if not reward.strip():
            await interaction.response.send_message("Informe uma recompensa válida ou escreva 'Sem recompensa'.", ephemeral=True)
            return
        if not interaction.guild or not isinstance(interaction.user, discord.Member) or not is_staff(interaction.user):
            await interaction.response.send_message("Apenas a equipe responsável pode definir a recompensa.", ephemeral=True)
            return
        with db.transaction() as conn:
            ticket = conn.execute(
                "SELECT * FROM friendly_match_tickets WHERE id=? AND guild_id=? AND channel_id=? AND status='open'",
                (ticket_id, interaction.guild_id, interaction.channel_id),
            ).fetchone()
            if not ticket:
                await interaction.response.send_message("Ticket não encontrado ou encerrado.", ephemeral=True)
                return
            conn.execute(
                "UPDATE friendly_match_tickets SET reward=? WHERE id=?",
                (reward.strip(), ticket_id),
            )
            db.audit(conn, interaction.guild_id, interaction.user.id, "friendly.reward_set",
                     "friendly_match_ticket", ticket_id, reward.strip())
        await interaction.response.send_message("Recompensa registrada.", ephemeral=True)
        await interaction.channel.send(
            f"🏆 **Recompensa oficial definida pela equipe:** {reward.strip()}",
            allowed_mentions=discord.AllowedMentions.none(),
        )

    async def claim_ticket(self, interaction: discord.Interaction, ticket_id: int):
        if not interaction.guild or not isinstance(interaction.user, discord.Member) or not is_staff(interaction.user):
            await interaction.response.send_message("Somente a equipe responsável pode assumir este ticket.", ephemeral=True)
            return
        with db.transaction() as conn:
            ticket = conn.execute(
                "SELECT assigned_staff_id,status FROM friendly_match_tickets WHERE id=? AND guild_id=? AND channel_id=?",
                (ticket_id, interaction.guild_id, interaction.channel_id),
            ).fetchone()
            if not ticket or ticket["status"] != "open":
                await interaction.response.send_message("Ticket não encontrado ou encerrado.", ephemeral=True)
                return
            assigned = ticket["assigned_staff_id"]
            if assigned and assigned != interaction.user.id:
                await interaction.response.send_message(
                    f"Este ticket já está sob responsabilidade de <@{assigned}>.",
                    ephemeral=True,
                    allowed_mentions=discord.AllowedMentions.none(),
                )
                return
            conn.execute(
                "UPDATE friendly_match_tickets SET assigned_staff_id=? WHERE id=?",
                (interaction.user.id, ticket_id),
            )
            db.audit(conn, interaction.guild_id, interaction.user.id, "friendly.ticket_claimed",
                     "friendly_match_ticket", ticket_id, "staff_assigned")
        await interaction.response.send_message("Você assumiu o atendimento deste amistoso.", ephemeral=True)
        await interaction.channel.send(f"👮 Atendimento assumido por {interaction.user.mention}.")

    async def record_result(self, interaction: discord.Interaction, ticket_id: int, home_score: int, away_score: int):
        if not interaction.guild or not isinstance(interaction.user, discord.Member) or not is_staff(interaction.user):
            await interaction.response.send_message("Somente a equipe responsável pode registrar o placar.", ephemeral=True)
            return
        with db.transaction() as conn:
            ticket = conn.execute(
                "SELECT * FROM friendly_match_tickets WHERE id=? AND guild_id=? AND channel_id=? AND status='open'",
                (ticket_id, interaction.guild_id, interaction.channel_id),
            ).fetchone()
            if not ticket:
                await interaction.response.send_message("Ticket não encontrado ou encerrado.", ephemeral=True)
                return
            conn.execute(
                "UPDATE friendly_match_tickets SET home_score=?,away_score=? WHERE id=?",
                (home_score, away_score, ticket_id),
            )
            db.audit(conn, interaction.guild_id, interaction.user.id, "friendly.result_recorded",
                     "friendly_match_ticket", ticket_id, f"{home_score}-{away_score}")
        await interaction.response.send_message("Placar oficial do amistoso registrado neste ticket.", ephemeral=True)
        await interaction.channel.send(
            f"📊 **Resultado registrado pela equipe MYX:** {home_score} x {away_score}. "
            "Este amistoso não altera a classificação da liga oficial.",
            allowed_mentions=discord.AllowedMentions.none(),
        )

    async def close_ticket(self, interaction: discord.Interaction, ticket_id: int):
        if not interaction.guild or not isinstance(interaction.user, discord.Member) or not is_staff(interaction.user):
            await interaction.response.send_message("Somente a equipe responsável pode encerrar este ticket.", ephemeral=True)
            return
        if not isinstance(interaction.channel, discord.TextChannel):
            await interaction.response.send_message("Canal de ticket inválido.", ephemeral=True)
            return
        with db.transaction() as conn:
            row = conn.execute(
                "SELECT id FROM friendly_match_tickets WHERE id=? AND guild_id=? AND channel_id=? AND status='open'",
                (ticket_id, interaction.guild_id, interaction.channel_id),
            ).fetchone()
            if not row:
                await interaction.response.send_message("Ticket já encerrado ou não encontrado.", ephemeral=True)
                return
            conn.execute(
                "UPDATE friendly_match_tickets SET status='closed',closed_at=CURRENT_TIMESTAMP WHERE id=?",
                (ticket_id,),
            )
            db.audit(conn, interaction.guild_id, interaction.user.id, "friendly.ticket_closed",
                     "friendly_match_ticket", ticket_id, "closed_by_staff")
        for target, overwrite in list(interaction.channel.overwrites.items()):
            if isinstance(target, discord.Member):
                overwrite.send_messages = False
                await interaction.channel.set_permissions(target, overwrite=overwrite)
        await interaction.response.send_message("Ticket encerrado pela equipe. O histórico permanece no canal.", ephemeral=True)
        await interaction.channel.send("🔒 Ticket encerrado pela equipe MYX.")


async def setup(bot: commands.Bot):
    await bot.add_cog(FRSMatchmaking(bot))
