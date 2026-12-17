from __future__ import annotations

import discord
from discord.ext import commands

import frs_database as db

RED = discord.Color.from_rgb(20, 184, 232)


def management(member: discord.Member) -> bool:
    from frs_identity import is_management
    return is_management(member)



class ClubCreateModal(discord.ui.Modal, title="Cadastrar clube MYX"):
    name = discord.ui.TextInput(label="Nome do clube", max_length=60)
    short_name = discord.ui.TextInput(label="Sigla", max_length=8)
    division = discord.ui.TextInput(label="Divisão", placeholder="Primeira Divisão ou Segunda Divisão", max_length=30)

    def __init__(self, cog):
        super().__init__()
        self.cog = cog

    async def on_submit(self, interaction: discord.Interaction):
        await self.cog.create_club(interaction, str(self.name), str(self.short_name), str(self.division))


class ClubDecisionModal(discord.ui.Modal, title="Analisar cadastro de clube"):
    club_id = discord.ui.TextInput(label="ID do clube", placeholder="Ex.: 12", max_length=10)
    decision = discord.ui.TextInput(label="Decisão", placeholder="aprovar ou rejeitar", max_length=10)

    def __init__(self, cog):
        super().__init__()
        self.cog = cog

    async def on_submit(self, interaction: discord.Interaction):
        await self.cog.decide_club(interaction, str(self.club_id), str(self.decision))


class PlayerCreateModal(discord.ui.Modal, title="Cadastrar jogador MYX"):
    player_name = discord.ui.TextInput(label="Nome do jogador", max_length=60)
    club_id = discord.ui.TextInput(label="ID do clube aprovado", max_length=10)
    position = discord.ui.TextInput(label="Posição", placeholder="Ex.: Goleiro, defensor, atacante", max_length=30)
    discord_user_id = discord.ui.TextInput(label="ID Discord do jogador (opcional)", required=False, max_length=22)

    def __init__(self, cog):
        super().__init__()
        self.cog = cog

    async def on_submit(self, interaction: discord.Interaction):
        await self.cog.create_player(
            interaction, str(self.player_name), str(self.club_id),
            str(self.position), str(self.discord_user_id)
        )



class CompetitionCreateModal(discord.ui.Modal, title="Criar temporada MYX"):
    name = discord.ui.TextInput(label="Nome da competição", max_length=60)
    season = discord.ui.TextInput(label="Temporada", placeholder="Ex.: Temporada 2026", max_length=30)
    division = discord.ui.TextInput(label="Divisão", placeholder="Primeira Divisão ou Segunda Divisão", max_length=30)

    def __init__(self, cog):
        super().__init__()
        self.cog = cog

    async def on_submit(self, interaction: discord.Interaction):
        await self.cog.create_competition(interaction, str(self.name), str(self.season), str(self.division))


class CompetitionEnrollModal(discord.ui.Modal, title="Inscrever clube na temporada"):
    competition_id = discord.ui.TextInput(label="ID da temporada", max_length=10)
    club_id = discord.ui.TextInput(label="ID do clube aprovado", max_length=10)

    def __init__(self, cog):
        super().__init__()
        self.cog = cog

    async def on_submit(self, interaction: discord.Interaction):
        await self.cog.enroll_competition_club(interaction, str(self.competition_id), str(self.club_id))


class CompetitionGroupsModal(discord.ui.Modal, title="Gerar grupos e calendário"):
    competition_id = discord.ui.TextInput(label="ID da temporada", max_length=10)

    def __init__(self, cog):
        super().__init__()
        self.cog = cog

    async def on_submit(self, interaction: discord.Interaction):
        await self.cog.generate_competition_groups(interaction, str(self.competition_id))



class MatchResultModal(discord.ui.Modal, title="Registrar resultado oficial"):
    match_id = discord.ui.TextInput(label="ID da partida", max_length=10)
    home_score = discord.ui.TextInput(label="Gols do mandante", max_length=2)
    away_score = discord.ui.TextInput(label="Gols do visitante", max_length=2)

    def __init__(self, cog):
        super().__init__()
        self.cog = cog

    async def on_submit(self, interaction: discord.Interaction):
        values = (str(self.match_id).strip(), str(self.home_score).strip(), str(self.away_score).strip())
        if not all(value.isdigit() for value in values):
            await interaction.response.send_message("Use apenas números nos três campos.", ephemeral=True)
            return
        match_id, home, away = map(int, values)
        if home > 99 or away > 99:
            await interaction.response.send_message("O placar máximo permitido é 99 gols por equipe.", ephemeral=True)
            return
        await self.cog.run_competition_command(interaction, "finish_match", match_id, home, away)


class MatchPenaltiesModal(discord.ui.Modal, title="Registrar desempate por pênaltis"):
    match_id = discord.ui.TextInput(label="ID da partida eliminatória", max_length=10)
    home_penalties = discord.ui.TextInput(label="Pênaltis do mandante", max_length=2)
    away_penalties = discord.ui.TextInput(label="Pênaltis do visitante", max_length=2)

    def __init__(self, cog):
        super().__init__()
        self.cog = cog

    async def on_submit(self, interaction: discord.Interaction):
        values = (str(self.match_id).strip(), str(self.home_penalties).strip(), str(self.away_penalties).strip())
        if not all(value.isdigit() for value in values):
            await interaction.response.send_message("Use apenas números nos três campos.", ephemeral=True)
            return
        match_id, home, away = map(int, values)
        if home > 30 or away > 30 or home == away:
            await interaction.response.send_message("Informe placares de 0 a 30 e um vencedor nos pênaltis.", ephemeral=True)
            return
        await self.cog.run_competition_command(interaction, "record_penalties", match_id, home, away)


class CompetitionCommandModal(discord.ui.Modal):
    competition_id = discord.ui.TextInput(label="ID da temporada", max_length=10)

    def __init__(self, cog, command_name: str, title: str):
        super().__init__(title=title)
        self.cog = cog
        self.command_name = command_name

    async def on_submit(self, interaction: discord.Interaction):
        raw_id = str(self.competition_id).strip()
        if not raw_id.isdigit():
            await interaction.response.send_message("Informe um ID numérico de temporada.", ephemeral=True)
            return
        await self.cog.run_competition_command(interaction, self.command_name, int(raw_id))


class ControlCenterView(discord.ui.View):
    """Persistent navigation panel; all sensitive summaries are ephemeral."""

    def __init__(self, cog: "FRSControlCenter"):
        super().__init__(timeout=None)
        self.cog = cog

    async def _open(self, interaction: discord.Interaction, section: str):
        if not isinstance(interaction.user, discord.Member) or not management(interaction.user):
            await interaction.response.send_message(
                "Acesso restrito à Presidência e à Diretoria MYX.", ephemeral=True
            )
            return
        embed = self.cog.build_section(interaction.guild_id, section)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @discord.ui.button(label="Visão geral", emoji="📊", style=discord.ButtonStyle.danger,
                       custom_id="frs:control:overview", row=0)
    async def overview(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._open(interaction, "overview")

    @discord.ui.button(label="Status do bot", emoji="🛰️", style=discord.ButtonStyle.secondary,
                       custom_id="frs:control:system", row=0)
    async def system_status(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._open(interaction, "system")

    @discord.ui.button(label="Clubes e jogadores", emoji="🛡️", style=discord.ButtonStyle.secondary,
                       custom_id="frs:control:clubs", row=0)
    async def clubs(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._open(interaction, "clubs")

    @discord.ui.button(label="Competições", emoji="🏆", style=discord.ButtonStyle.secondary,
                       custom_id="frs:control:competitions", row=0)
    async def competitions(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._open(interaction, "competitions")

    @discord.ui.button(label="Estatísticas", emoji="📈", style=discord.ButtonStyle.secondary,
                       custom_id="frs:control:stats", row=1)
    async def stats(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._open(interaction, "stats")

    @discord.ui.button(label="Mercado", emoji="🔄", style=discord.ButtonStyle.secondary,
                       custom_id="frs:control:market", row=1)
    async def market(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._open(interaction, "market")

    @discord.ui.button(label="Disciplina", emoji="⚖️", style=discord.ButtonStyle.secondary,
                       custom_id="frs:control:stjd", row=1)
    async def stjd(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._open(interaction, "stjd")

    @discord.ui.button(label="Premiações", emoji="🥇", style=discord.ButtonStyle.secondary,
                       custom_id="frs:control:awards", row=1)
    async def awards(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._open(interaction, "awards")

    @discord.ui.button(label="Amistosos", emoji="🤝", style=discord.ButtonStyle.secondary,
                       custom_id="frs:control:friendlies", row=2)
    async def friendlies(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._open(interaction, "friendlies")


    @discord.ui.button(label="Cadastrar clube", emoji="➕", style=discord.ButtonStyle.success,
                       custom_id="frs:control:club:create", row=3)
    async def create_club(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not isinstance(interaction.user, discord.Member) or not management(interaction.user):
            await interaction.response.send_message("Acesso restrito à Diretoria.", ephemeral=True)
            return
        await interaction.response.send_modal(ClubCreateModal(self.cog))

    @discord.ui.button(label="Analisar clube", emoji="📋", style=discord.ButtonStyle.primary,
                       custom_id="frs:control:club:decision", row=3)
    async def decide_club(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not isinstance(interaction.user, discord.Member) or not management(interaction.user):
            await interaction.response.send_message("Acesso restrito à Diretoria.", ephemeral=True)
            return
        await interaction.response.send_modal(ClubDecisionModal(self.cog))

    @discord.ui.button(label="Cadastrar jogador", emoji="👤", style=discord.ButtonStyle.success,
                       custom_id="frs:control:player:create", row=4)
    async def create_player(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not isinstance(interaction.user, discord.Member) or not management(interaction.user):
            await interaction.response.send_message("Acesso restrito à Diretoria.", ephemeral=True)
            return
        await interaction.response.send_modal(PlayerCreateModal(self.cog))

    @discord.ui.button(label="Auditoria", emoji="🧾", style=discord.ButtonStyle.secondary,
                       custom_id="frs:control:audit", row=2)
    async def audit(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._open(interaction, "audit")

    @discord.ui.button(label="Criar temporada", emoji="🏆", style=discord.ButtonStyle.success,
                       custom_id="frs:control:competition:create", row=4)
    async def create_competition_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not isinstance(interaction.user, discord.Member) or not management(interaction.user):
            await interaction.response.send_message("Acesso restrito à Diretoria.", ephemeral=True)
            return
        await interaction.response.send_modal(CompetitionCreateModal(self.cog))

    @discord.ui.button(label="Inscrever clube", emoji="➕", style=discord.ButtonStyle.primary,
                       custom_id="frs:control:competition:enroll", row=4)
    async def enroll_competition_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not isinstance(interaction.user, discord.Member) or not management(interaction.user):
            await interaction.response.send_message("Acesso restrito à Diretoria.", ephemeral=True)
            return
        await interaction.response.send_modal(CompetitionEnrollModal(self.cog))

    @discord.ui.button(label="Gerar grupos", emoji="📅", style=discord.ButtonStyle.primary,
                       custom_id="frs:control:competition:groups", row=4)
    async def generate_groups_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not isinstance(interaction.user, discord.Member) or not management(interaction.user):
            await interaction.response.send_message("Acesso restrito à Diretoria.", ephemeral=True)
            return
        await interaction.response.send_modal(CompetitionGroupsModal(self.cog))

    @discord.ui.button(label="Registrar placar", emoji="⚽", style=discord.ButtonStyle.success,
                       custom_id="frs:control:match:result", row=3)
    async def match_result_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not isinstance(interaction.user, discord.Member) or not management(interaction.user):
            await interaction.response.send_message("Acesso restrito à Diretoria.", ephemeral=True)
            return
        await interaction.response.send_modal(MatchResultModal(self.cog))

    @discord.ui.button(label="Pênaltis", emoji="🥅", style=discord.ButtonStyle.primary,
                       custom_id="frs:control:match:penalties", row=3)
    async def match_penalties_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not isinstance(interaction.user, discord.Member) or not management(interaction.user):
            await interaction.response.send_message("Acesso restrito à Diretoria.", ephemeral=True)
            return
        await interaction.response.send_modal(MatchPenaltiesModal(self.cog))

    @discord.ui.button(label="Calendário", emoji="🗓️", style=discord.ButtonStyle.secondary,
                       custom_id="frs:control:competition:calendar", row=3)
    async def calendar_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not isinstance(interaction.user, discord.Member) or not management(interaction.user):
            await interaction.response.send_message("Acesso restrito à Diretoria.", ephemeral=True)
            return
        await interaction.response.send_modal(CompetitionCommandModal(self.cog, "calendar", "Consultar calendário MYX"))

    @discord.ui.button(label="Gerar quartas", emoji="🏅", style=discord.ButtonStyle.primary,
                       custom_id="frs:control:competition:quarterfinals", row=2)
    async def quarterfinals_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not isinstance(interaction.user, discord.Member) or not management(interaction.user):
            await interaction.response.send_message("Acesso restrito à Diretoria.", ephemeral=True)
            return
        await interaction.response.send_modal(CompetitionCommandModal(self.cog, "generate_knockout", "Classificar para as quartas"))

    @discord.ui.button(label="Avançar fase", emoji="➡️", style=discord.ButtonStyle.primary,
                       custom_id="frs:control:competition:advance", row=2)
    async def advance_phase_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not isinstance(interaction.user, discord.Member) or not management(interaction.user):
            await interaction.response.send_message("Acesso restrito à Diretoria.", ephemeral=True)
            return
        await interaction.response.send_modal(CompetitionCommandModal(self.cog, "advance_knockout", "Avançar mata-mata"))

    @discord.ui.button(label="Encerrar temporada", emoji="🏆", style=discord.ButtonStyle.danger,
                       custom_id="frs:control:competition:close", row=2)
    async def close_season_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not isinstance(interaction.user, discord.Member) or not management(interaction.user):
            await interaction.response.send_message("Acesso restrito à Diretoria.", ephemeral=True)
            return
        await interaction.response.send_modal(CompetitionCommandModal(self.cog, "close_season", "Encerrar temporada MYX"))


class FRSControlCenter(commands.Cog):
    """Staff-only dashboard for the MYX Discord bot."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        db.initialize()

    async def cog_load(self):
        self.bot.add_view(ControlCenterView(self))

    async def publish_panel(self, channel: discord.abc.Messageable):
        embed = discord.Embed(
            title="🔵 MYSTRIX OFFICIAL FC · COMMAND CENTER",
            description=(
                "Central administrativa da MYSTRIX OFFICIAL FC.\n"
                "Selecione uma área para consultar ou executar operações autorizadas.\n\n"
                "🔐 **Acesso:** somente Presidência e Diretoria.\n"
                "As consultas são privadas para quem clicar; esta mensagem pode ficar fixa no canal."
            ),
            color=RED,
        )
        embed.add_field(name="ELENCO & CARREIRA", value="Cadastro de atletas · MYX ID · vínculos · perfis · histórico esportivo", inline=False)
        embed.add_field(name="COMPETIÇÕES", value="Temporadas · inscrições · grupos · calendário · resultados · classificação · campeões", inline=False)
        embed.add_field(name="GESTÃO DO CLUBE", value="Contratos · transferências · empréstimos · premiações · amistosos", inline=False)
        embed.add_field(name="AÇÕES RÁPIDAS", value="Cadastrar equipe · Analisar solicitação · Cadastrar atleta · Criar temporada · Registrar placar", inline=False)
        embed.add_field(name="INTEGRIDADE & CONTROLE", value="Comissão disciplinar · revisão humana · auditoria · histórico de ações", inline=False)
        embed.add_field(name="CENTRAL DE INTELIGÊNCIA", value="Rankings · artilharia · assistências · desempenho · status do sistema", inline=False)
        embed.set_footer(text="MYSTRIX OFFICIAL FC · COMMAND CENTER • acesso restrito")
        message = await channel.send(embed=embed, view=ControlCenterView(self))
        try:
            await message.pin(reason="Painel permanente MYSTRIX COMMAND CENTER")
        except (discord.Forbidden, discord.HTTPException):
            pass



    async def run_competition_command(self, interaction: discord.Interaction, command_name: str, *args):
        """Delegate dashboard actions to the existing competition rules and authorization."""
        competition_cog = self.bot.get_cog("FRSCompetitions")
        command = getattr(type(competition_cog), command_name, None) if competition_cog else None
        callback = getattr(command, "callback", None)
        if competition_cog is None or callback is None:
            await interaction.response.send_message(
                "O módulo de competições não está carregado. Nenhuma alteração foi feita.",
                ephemeral=True,
            )
            return
        await callback(competition_cog, interaction, *args)

    async def create_club(self, interaction: discord.Interaction, name: str, short_name: str, division: str):
        name, short_name, division = " ".join(name.split()), " ".join(short_name.split()).upper(), " ".join(division.split())
        if not interaction.guild or not isinstance(interaction.user, discord.Member) or not management(interaction.user):
            await interaction.response.send_message("Acesso restrito à Diretoria.", ephemeral=True)
            return
        if not name or len(name) > 60 or not short_name or len(short_name) > 8 or division not in {"Primeira Divisão", "Segunda Divisão"}:
            await interaction.response.send_message("Dados inválidos. Use uma divisão válida e confira nome e sigla.", ephemeral=True)
            return
        try:
            with db.transaction() as conn:
                cur = conn.execute(
                    "INSERT INTO clubs(guild_id,name,short_name,division,status) VALUES(?,?,?,?, 'pending')",
                    (interaction.guild_id, name, short_name, division),
                )
                db.audit(conn, interaction.guild_id, interaction.user.id, "club.created", "club", cur.lastrowid, name)
            await interaction.response.send_message(
                f"Clube **{name}** cadastrado como pendente. ID: **{cur.lastrowid}**. Ele ainda precisa ser aprovado.",
                ephemeral=True,
            )
        except Exception as exc:
            import sqlite3
            if isinstance(exc, sqlite3.IntegrityError):
                await interaction.response.send_message("Já existe um clube com esse nome ou sigla neste servidor.", ephemeral=True)
            else:
                raise

    async def decide_club(self, interaction: discord.Interaction, raw_id: str, raw_decision: str):
        if not interaction.guild or not isinstance(interaction.user, discord.Member) or not management(interaction.user):
            await interaction.response.send_message("Acesso restrito à Diretoria.", ephemeral=True)
            return
        decision = raw_decision.strip().casefold()
        if not raw_id.strip().isdigit() or decision not in {"aprovar", "rejeitar"}:
            await interaction.response.send_message("Informe um ID numérico e a decisão aprovar ou rejeitar.", ephemeral=True)
            return
        club_id = int(raw_id.strip())
        with db.transaction() as conn:
            club = conn.execute("SELECT name,division,status FROM clubs WHERE id=? AND guild_id=?", (club_id, interaction.guild_id)).fetchone()
            if not club:
                await interaction.response.send_message("Clube não encontrado neste servidor.", ephemeral=True)
                return
            if club["status"] != "pending":
                await interaction.response.send_message("Este cadastro não está pendente. Nenhuma alteração foi feita.", ephemeral=True)
                return
            if decision == "aprovar":
                total = conn.execute(
                    "SELECT COUNT(*) FROM clubs WHERE guild_id=? AND division=? AND status='approved'",
                    (interaction.guild_id, club["division"]),
                ).fetchone()[0]
                if total >= 12:
                    await interaction.response.send_message("A divisão já atingiu o limite de 12 clubes.", ephemeral=True)
                    return
                status = "approved"
            else:
                status = "rejected"
            conn.execute("UPDATE clubs SET status=? WHERE id=? AND guild_id=?", (status, club_id, interaction.guild_id))
            db.audit(conn, interaction.guild_id, interaction.user.id, f"club.{status}", "club", club_id, club["name"])
        await interaction.response.send_message(f"Cadastro de **{club['name']}**: **{status}**.", ephemeral=True)

    async def create_player(self, interaction: discord.Interaction, name: str, raw_club_id: str, position: str, raw_discord_id: str):
        if not interaction.guild or not isinstance(interaction.user, discord.Member) or not management(interaction.user):
            await interaction.response.send_message("Acesso restrito à Diretoria.", ephemeral=True)
            return
        name, position = " ".join(name.split()), " ".join(position.split()) or "Não informada"
        raw_discord_id = raw_discord_id.strip()
        if not name or len(name) > 60 or len(position) > 30 or not raw_club_id.strip().isdigit():
            await interaction.response.send_message("Confira o nome, posição e ID numérico do clube.", ephemeral=True)
            return
        discord_id = int(raw_discord_id) if raw_discord_id.isdigit() else None
        if raw_discord_id and discord_id is None:
            await interaction.response.send_message("O ID Discord deve conter apenas números.", ephemeral=True)
            return
        if discord_id and not interaction.guild.get_member(discord_id):
            try:
                await interaction.guild.fetch_member(discord_id)
            except (discord.NotFound, discord.Forbidden, discord.HTTPException):
                await interaction.response.send_message("Não encontrei esse membro no servidor. Confira o ID Discord.", ephemeral=True)
                return
        club_id = int(raw_club_id.strip())
        with db.transaction() as conn:
            club = conn.execute(
                "SELECT name FROM clubs WHERE id=? AND guild_id=? AND status='approved'",
                (club_id, interaction.guild_id),
            ).fetchone()
            if not club:
                await interaction.response.send_message("O clube não existe ou ainda não foi aprovado.", ephemeral=True)
                return
            cur = conn.execute(
                "INSERT INTO players(guild_id,club_id,discord_id,player_name,position,status) VALUES(?,?,?,?,?,'active')",
                (interaction.guild_id, club_id, discord_id, name, position),
            )
            db.audit(conn, interaction.guild_id, interaction.user.id, "player.created", "player", cur.lastrowid, name)
        frs_id = f"MYX-{cur.lastrowid:06d}"
        await interaction.response.send_message(
            f"Jogador **{name}** cadastrado em **{club['name']}**. MYX ID: **{frs_id}**.",
            ephemeral=True,
        )

    async def create_competition(self, interaction: discord.Interaction, name: str, season: str, division: str):
        name, season, division = " ".join(name.split()), " ".join(season.split()), " ".join(division.split())
        if not interaction.guild or not isinstance(interaction.user, discord.Member) or not management(interaction.user):
            await interaction.response.send_message("Acesso restrito à Diretoria.", ephemeral=True)
            return
        if not name or not season or len(name) > 60 or len(season) > 30 or division not in {"Primeira Divisão", "Segunda Divisão"}:
            await interaction.response.send_message("Confira nome, temporada e divisão. Use Primeira Divisão ou Segunda Divisão.", ephemeral=True)
            return
        try:
            with db.transaction() as conn:
                cur = conn.execute(
                    "INSERT INTO competitions(guild_id,name,season,division) VALUES(?,?,?,?)",
                    (interaction.guild_id, name, season, division),
                )
                db.audit(conn, interaction.guild_id, interaction.user.id, "season.created", "competition", cur.lastrowid, division)
            await interaction.response.send_message(
                f"Temporada **{name} · {season}** criada para **{division}**. ID: **#{cur.lastrowid}**. Inscreva 12 clubes aprovados antes de gerar os grupos.",
                ephemeral=True,
            )
        except Exception as exc:
            import sqlite3
            if isinstance(exc, sqlite3.IntegrityError):
                await interaction.response.send_message("Essa competição já existe nessa temporada.", ephemeral=True)
            else:
                raise

    async def enroll_competition_club(self, interaction: discord.Interaction, raw_competition_id: str, raw_club_id: str):
        if not interaction.guild or not isinstance(interaction.user, discord.Member) or not management(interaction.user):
            await interaction.response.send_message("Acesso restrito à Diretoria.", ephemeral=True)
            return
        if not raw_competition_id.strip().isdigit() or not raw_club_id.strip().isdigit():
            await interaction.response.send_message("Os dois IDs precisam ser numéricos.", ephemeral=True)
            return
        competition_id, club_id = int(raw_competition_id.strip()), int(raw_club_id.strip())
        with db.transaction() as conn:
            competition = conn.execute(
                "SELECT division,status FROM competitions WHERE id=? AND guild_id=?",
                (competition_id, interaction.guild_id),
            ).fetchone()
            club = conn.execute(
                "SELECT name,division,status FROM clubs WHERE id=? AND guild_id=?",
                (club_id, interaction.guild_id),
            ).fetchone()
            if not competition or competition["status"] != "planned" or not club or club["status"] != "approved":
                await interaction.response.send_message("Temporada planejada ou clube aprovado não encontrado.", ephemeral=True)
                return
            if club["division"] != competition["division"]:
                await interaction.response.send_message("O clube precisa pertencer à mesma divisão da temporada.", ephemeral=True)
                return
            count = conn.execute(
                "SELECT COUNT(*) FROM competition_entries WHERE guild_id=? AND competition_id=?",
                (interaction.guild_id, competition_id),
            ).fetchone()[0]
            if count >= 12:
                await interaction.response.send_message("A temporada já possui 12 clubes inscritos.", ephemeral=True)
                return
            try:
                conn.execute(
                    "INSERT INTO competition_entries(guild_id,competition_id,club_id) VALUES(?,?,?)",
                    (interaction.guild_id, competition_id, club_id),
                )
            except Exception as exc:
                import sqlite3
                if isinstance(exc, sqlite3.IntegrityError):
                    await interaction.response.send_message("Esse clube já está inscrito nessa temporada.", ephemeral=True)
                    return
                raise
            db.audit(conn, interaction.guild_id, interaction.user.id, "season.club_enrolled", "competition", competition_id, f"club={club_id}")
        await interaction.response.send_message(f"**{club['name']}** inscrito na temporada **#{competition_id}**.", ephemeral=True)

    async def generate_competition_groups(self, interaction: discord.Interaction, raw_competition_id: str):
        if not interaction.guild or not isinstance(interaction.user, discord.Member) or not management(interaction.user):
            await interaction.response.send_message("Acesso restrito à Diretoria.", ephemeral=True)
            return
        if not raw_competition_id.strip().isdigit():
            await interaction.response.send_message("Informe um ID numérico de temporada.", ephemeral=True)
            return
        competition_id = int(raw_competition_id.strip())
        groups = ("A", "B", "C")
        with db.transaction() as conn:
            competition = conn.execute(
                "SELECT status FROM competitions WHERE id=? AND guild_id=?",
                (competition_id, interaction.guild_id),
            ).fetchone()
            entries = conn.execute(
                """SELECT e.club_id,c.name FROM competition_entries e
                   JOIN clubs c ON c.id=e.club_id
                   WHERE e.guild_id=? AND e.competition_id=?
                   ORDER BY c.name COLLATE NOCASE""",
                (interaction.guild_id, competition_id),
            ).fetchall()
            if not competition or competition["status"] != "planned":
                await interaction.response.send_message("Temporada não encontrada ou já iniciada.", ephemeral=True)
                return
            if len(entries) != 12:
                await interaction.response.send_message(f"São necessários exatamente 12 clubes inscritos. Atual: {len(entries)}/12.", ephemeral=True)
                return
            existing = conn.execute(
                "SELECT 1 FROM matches WHERE guild_id=? AND competition_id=? LIMIT 1",
                (interaction.guild_id, competition_id),
            ).fetchone()
            if existing:
                await interaction.response.send_message("Já existem partidas nesta temporada. Nenhuma alteração foi feita.", ephemeral=True)
                return
            for index, entry in enumerate(entries):
                conn.execute(
                    "UPDATE competition_entries SET group_code=?,seed=? WHERE guild_id=? AND competition_id=? AND club_id=?",
                    (groups[index % 3], index + 1, interaction.guild_id, competition_id, entry["club_id"]),
                )
            fixtures = []
            for group_index, group in enumerate(groups):
                teams = [entry["club_id"] for index, entry in enumerate(entries) if index % 3 == group_index]
                rotation = teams[:]
                for round_no in range(1, 4):
                    fixtures.append((group, round_no, rotation[0], rotation[3]))
                    fixtures.append((group, round_no, rotation[1], rotation[2]))
                    rotation = [rotation[0], rotation[2], rotation[3], rotation[1]]
            for group, round_no, home, away in fixtures:
                conn.execute(
                    """INSERT INTO matches(guild_id,competition_id,home_club_id,away_club_id,
                       home_score,away_score,matchday,status,stage,group_code,round_no)
                       VALUES(?,?,?,?,0,0,?,'scheduled','grupos',?,?)""",
                    (interaction.guild_id, competition_id, home, away, round_no, group, round_no),
                )
            conn.execute("UPDATE competitions SET status='active' WHERE id=? AND guild_id=?", (competition_id, interaction.guild_id))
            db.audit(conn, interaction.guild_id, interaction.user.id, "season.groups_generated", "competition", competition_id, "3 grupos; 12 clubes; 18 partidas")
        await interaction.response.send_message(
            "Calendário criado: **3 grupos (A, B e C), 4 clubes por grupo e 18 partidas**. A temporada agora está ativa.",
            ephemeral=True,
        )

    @staticmethod
    def _count(conn, table: str, guild_id: int, where: str = "", params: tuple = ()) -> int:
        allowed = {
            "clubs", "players", "competitions", "matches", "transfers",
            "disciplinary_cases", "awards", "friendly_match_tickets",
            "friendly_match_reports", "audit_log", "player_contracts",
        }
        if table not in allowed:
            return 0
        sql = f"SELECT COUNT(*) FROM {table} WHERE guild_id=?"
        if where:
            sql += f" AND {where}"
        return int(conn.execute(sql, (guild_id, *params)).fetchone()[0])

    def build_section(self, guild_id: int | None, section: str) -> discord.Embed:
        embed = discord.Embed(color=RED)
        if not guild_id:
            embed.title = "MYSTRIX COMMAND CENTER"
            embed.description = "Abra este painel dentro do servidor oficial."
            return embed
        if section == "system":
            embed.title = "🛰️ MYX · SISTEMA E CONEXÃO"
            embed.description = "Diagnóstico operacional do MYSTRIX OFFICIAL FC. Indicadores observados pelo próprio bot."
            embed.add_field(name="Gateway Discord", value="🟢 Conectado" if self.bot.is_ready() else "🔴 Desconectado", inline=True)
            embed.add_field(name="Latência", value=f"{round(self.bot.latency * 1000)} ms" if self.bot.is_ready() else "—", inline=True)
            embed.add_field(name="Módulos carregados", value=str(len(self.bot.cogs)), inline=True)
            embed.add_field(name="Ghosty", value="🟢 Módulo carregado" if self.bot.get_cog("FRSCommands") else "🟠 Módulo indisponível", inline=True)
            embed.add_field(name="Servidores conectados", value=str(len(self.bot.guilds)), inline=True)
            try:
                with db.connect() as health_conn:
                    health_conn.execute("SELECT 1").fetchone()
                persistence_label = "🟢 Banco acessível"
            except Exception:
                persistence_label = "🔴 Banco indisponível"
            embed.add_field(name="Persistência", value=persistence_label, inline=True)
            embed.set_footer(text="MYSTRIX OFFICIAL FC · Diagnóstico informativo")
            return embed
        with db.connect() as conn:
            if section == "overview":
                embed.title = "📊 MYX · Visão geral"
                values = [
                    ("Clubes aprovados", self._count(conn, "clubs", guild_id, "status='approved'")),
                    ("Jogadores ativos", self._count(conn, "players", guild_id, "status='active'")),
                    ("Competições", self._count(conn, "competitions", guild_id)),
                    ("Partidas registradas", self._count(conn, "matches", guild_id)),
                    ("Casos STJD pendentes", self._count(conn, "disciplinary_cases", guild_id, "decision='pending'")),
                    ("Tickets de amistoso abertos", self._count(conn, "friendly_match_tickets", guild_id, "status='open'")),
                ]
                for name, value in values:
                    embed.add_field(name=name, value=str(value), inline=True)
                embed.description = "Resumo dos registros persistidos no banco MYX."
            elif section == "clubs":
                embed.title = "🛡️ MYX · Clubes e jogadores"
                for status, label in (("approved", "Aprovados"), ("pending", "Aguardando aprovação"), ("rejected", "Rejeitados")):
                    embed.add_field(name=label, value=str(self._count(conn, "clubs", guild_id, "status=?", (status,))), inline=True)
                embed.add_field(name="Jogadores cadastrados", value=str(self._count(conn, "players", guild_id)), inline=True)
                rows = conn.execute(
                    "SELECT division,COUNT(*) AS total FROM clubs WHERE guild_id=? AND status='approved' GROUP BY division ORDER BY division",
                    (guild_id,),
                ).fetchall()
                embed.add_field(name="Por divisão", value="\n".join(f"**{r['division']}:** {r['total']}/12" for r in rows) or "Sem clubes aprovados", inline=False)
            elif section == "competitions":
                embed.title = "🏆 MYX · Competições"
                embed.add_field(name="Temporadas", value=str(self._count(conn, "competitions", guild_id)), inline=True)
                embed.add_field(name="Partidas registradas", value=str(self._count(conn, "matches", guild_id)), inline=True)
                rows = conn.execute(
                    "SELECT name,season,status FROM competitions WHERE guild_id=? ORDER BY id DESC LIMIT 5",
                    (guild_id,),
                ).fetchall()
                embed.add_field(name="Últimas temporadas", value="\n".join(f"**{r['name']}** · {r['season']} · {r['status']}" for r in rows) or "Nenhuma temporada cadastrada", inline=False)
            elif section == "stats":
                embed.title = "📈 MYX · Estatísticas e rankings"
                totals = conn.execute(
                    """SELECT COUNT(*) entries,COALESCE(SUM(goals),0) goals,
                       COALESCE(SUM(assists),0) assists,COUNT(DISTINCT player_id) players
                       FROM player_match_stats WHERE guild_id=?""",
                    (guild_id,),
                ).fetchone()
                embed.add_field(name="Registros", value=str(totals["entries"]), inline=True)
                embed.add_field(name="Gols registrados", value=str(totals["goals"]), inline=True)
                embed.add_field(name="Assistências", value=str(totals["assists"]), inline=True)
                embed.add_field(name="Jogadores com estatísticas", value=str(totals["players"]), inline=True)
                scorers = conn.execute(
                    """SELECT p.player_name,cl.name club_name,SUM(s.goals) total
                       FROM player_match_stats s JOIN players p ON p.id=s.player_id
                       JOIN clubs cl ON cl.id=s.club_id
                       WHERE s.guild_id=? GROUP BY p.id,p.player_name,cl.name
                       HAVING SUM(s.goals)>0 ORDER BY total DESC,p.player_name LIMIT 5""",
                    (guild_id,),
                ).fetchall()
                assists = conn.execute(
                    """SELECT p.player_name,cl.name club_name,SUM(s.assists) total
                       FROM player_match_stats s JOIN players p ON p.id=s.player_id
                       JOIN clubs cl ON cl.id=s.club_id
                       WHERE s.guild_id=? GROUP BY p.id,p.player_name,cl.name
                       HAVING SUM(s.assists)>0 ORDER BY total DESC,p.player_name LIMIT 5""",
                    (guild_id,),
                ).fetchall()
                ratings = conn.execute(
                    """SELECT p.player_name,cl.name club_name,AVG(s.rating) average,COUNT(s.rating) games
                       FROM player_match_stats s JOIN players p ON p.id=s.player_id
                       JOIN clubs cl ON cl.id=s.club_id
                       WHERE s.guild_id=? AND s.rating IS NOT NULL
                       GROUP BY p.id,p.player_name,cl.name
                       HAVING COUNT(s.rating)>=3
                       ORDER BY average DESC,games DESC,p.player_name LIMIT 5""",
                    (guild_id,),
                ).fetchall()
                embed.add_field(
                    name="⚽ Artilharia · Top 5",
                    value="\n".join(f"**{i}. {r['player_name']}** · {r['total']} gols · {r['club_name']}" for i, r in enumerate(scorers, 1)) or "Sem gols individuais registrados.",
                    inline=False,
                )
                embed.add_field(
                    name="🎯 Assistências · Top 5",
                    value="\n".join(f"**{i}. {r['player_name']}** · {r['total']} assist. · {r['club_name']}" for i, r in enumerate(assists, 1)) or "Sem assistências registradas.",
                    inline=False,
                )
                embed.add_field(
                    name="⭐ Melhores médias · mínimo 3 avaliações",
                    value="\n".join(f"**{i}. {r['player_name']}** · {r['average']:.2f}/10 · {r['games']} avaliações · {r['club_name']}" for i, r in enumerate(ratings, 1)) or "Ainda não há jogadores com 3 avaliações.",
                    inline=False,
                )
                embed.description = "Rankings calculados a partir das estatísticas registradas no banco MYX. Não são dados inventados."
            elif section == "market":
                embed.title = "🔄 MYX · Mercado"
                embed.add_field(name="Propostas de transferência pendentes", value=str(self._count(conn, "transfers", guild_id, "status='pending'")), inline=True)
                embed.add_field(name="Contratos ativos", value=str(self._count(conn, "player_contracts", guild_id, "status='active'")), inline=True)
                rows = conn.execute(
                    "SELECT kind,COUNT(*) AS total FROM transfers WHERE guild_id=? GROUP BY kind ORDER BY total DESC",
                    (guild_id,),
                ).fetchall()
                embed.add_field(name="Movimentações por tipo", value="\n".join(f"{r['kind']}: {r['total']}" for r in rows) or "Sem movimentações", inline=False)
            elif section == "stjd":
                embed.title = "⚖️ MYX · STJD"
                for decision, label in (("pending", "Pendentes"), ("procedente", "Procedentes"), ("improcedente", "Improcedentes"), ("arquivado", "Arquivados")):
                    embed.add_field(name=label, value=str(self._count(conn, "disciplinary_cases", guild_id, "decision=?", (decision,))), inline=True)
                embed.add_field(name="Denúncias em tickets", value=str(self._count(conn, "friendly_match_reports", guild_id)), inline=True)
                embed.description = "Contagem de registros. A análise e as decisões continuam sob responsabilidade humana."
            elif section == "awards":
                embed.title = "🥇 MYX · Premiações"
                for status, label in (("nominated", "Indicações"), ("winner", "Vencedores")):
                    embed.add_field(name=label, value=str(self._count(conn, "awards", guild_id, "status=?", (status,))), inline=True)
                embed.description = "A elegibilidade disciplinar não é decidida automaticamente por este painel."
            elif section == "friendlies":
                embed.title = "🤝 MYX · Amistosos"
                embed.add_field(name="Tickets abertos", value=str(self._count(conn, "friendly_match_tickets", guild_id, "status='open'")), inline=True)
                embed.add_field(name="Denúncias recebidas", value=str(self._count(conn, "friendly_match_reports", guild_id)), inline=True)
                rows = conn.execute(
                    "SELECT status,COUNT(*) AS total FROM friendly_match_tickets WHERE guild_id=? GROUP BY status",
                    (guild_id,),
                ).fetchall()
                embed.add_field(name="Estado dos tickets", value="\n".join(f"{r['status']}: {r['total']}" for r in rows) or "Sem tickets", inline=False)
            elif section == "audit":
                embed.title = "🧾 MYX · Auditoria"
                rows = conn.execute(
                    "SELECT actor_id,action,entity,entity_id,created_at FROM audit_log WHERE guild_id=? ORDER BY id DESC LIMIT 8",
                    (guild_id,),
                ).fetchall()
                lines = [f"<@{r['actor_id']}> · **{r['action']}** · {r['entity']} #{r['entity_id'] or '—'} · {r['created_at']}" for r in rows]
                embed.description = "\n".join(lines) if lines else "Ainda não existem ações registradas."
                embed.set_footer(text="Últimas 8 ações • registros de auditoria")
            return embed


async def setup(bot: commands.Bot):
    await bot.add_cog(FRSControlCenter(bot))
