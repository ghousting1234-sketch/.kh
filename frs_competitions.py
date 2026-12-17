from __future__ import annotations

import sqlite3
from collections import defaultdict

import discord
from discord import app_commands
from discord.ext import commands

import frs_database as db

DIVISIONS = ("Primeira Divisão", "Segunda Divisão")
GROUPS = ("A", "B", "C")
STAGES = {"quartas": "Quartas de final", "semifinal": "Semifinais", "final": "Final"}


def manager(member: discord.Member) -> bool:
    import os
    allowed = {
        value.strip().casefold()
        for value in os.getenv(
            "FRS_MANAGEMENT_ROLE_NAMES",
            "Presidente,Vice-presidente,Diretoria,Diretor Executivo,Diretor de Competições,Secretário-geral",
        ).split(",")
        if value.strip()
    }
    return any(role.name.casefold() in allowed for role in member.roles)


def standings_for_group(conn, guild_id: int, competition_id: int, group_code: str):
    rows = conn.execute(
        """
        SELECT c.id, c.name,
          COUNT(m.id) AS played,
          SUM(CASE WHEN (m.home_club_id=c.id AND m.home_score>m.away_score)
                    OR (m.away_club_id=c.id AND m.away_score>m.home_score) THEN 1 ELSE 0 END) AS wins,
          SUM(CASE WHEN m.home_score=m.away_score THEN 1 ELSE 0 END) AS draws,
          SUM(CASE WHEN (m.home_club_id=c.id AND m.home_score<m.away_score)
                    OR (m.away_club_id=c.id AND m.away_score<m.home_score) THEN 1 ELSE 0 END) AS losses,
          SUM(CASE WHEN m.home_club_id=c.id THEN m.home_score
                   WHEN m.away_club_id=c.id THEN m.away_score ELSE 0 END) AS gf,
          SUM(CASE WHEN m.home_club_id=c.id THEN m.away_score
                   WHEN m.away_club_id=c.id THEN m.home_score ELSE 0 END) AS ga
        FROM competition_entries e
        JOIN clubs c ON c.id=e.club_id
        LEFT JOIN matches m ON m.competition_id=e.competition_id
          AND m.status='official' AND m.stage='grupos' AND m.group_code=e.group_code
          AND (m.home_club_id=c.id OR m.away_club_id=c.id)
        WHERE e.guild_id=? AND e.competition_id=? AND e.group_code=?
        GROUP BY c.id, c.name
        ORDER BY (COALESCE(wins,0)*3+COALESCE(draws,0)) DESC,
          (COALESCE(gf,0)-COALESCE(ga,0)) DESC, COALESCE(gf,0) DESC, c.name COLLATE NOCASE
        """,
        (guild_id, competition_id, group_code),
    ).fetchall()
    return rows


def overall_group_table(conn, guild_id: int, competition_id: int):
    return conn.execute(
        """SELECT c.id,c.name,
          SUM(CASE WHEN (m.home_club_id=c.id AND m.home_score>m.away_score)
                    OR (m.away_club_id=c.id AND m.away_score>m.home_score) THEN 3
                   WHEN m.home_score=m.away_score THEN 1 ELSE 0 END) AS points,
          SUM(CASE WHEN m.home_club_id=c.id THEN m.home_score
                   WHEN m.away_club_id=c.id THEN m.away_score ELSE 0 END) AS gf,
          SUM(CASE WHEN m.home_club_id=c.id THEN m.away_score
                   WHEN m.away_club_id=c.id THEN m.home_score ELSE 0 END) AS ga
        FROM competition_entries e
        JOIN clubs c ON c.id=e.club_id
        LEFT JOIN matches m ON m.competition_id=e.competition_id
          AND m.status='official' AND m.stage='grupos'
          AND (m.home_club_id=c.id OR m.away_club_id=c.id)
        WHERE e.guild_id=? AND e.competition_id=?
        GROUP BY c.id,c.name
        ORDER BY COALESCE(points,0) DESC,
          (COALESCE(gf,0)-COALESCE(ga,0)) DESC,
          COALESCE(gf,0) DESC,c.name COLLATE NOCASE
        """,
        (guild_id, competition_id),
    ).fetchall()


def apply_promotion_relegation(conn, guild_id: int, season: str):
    competitions = conn.execute(
        """SELECT id,division FROM competitions
           WHERE guild_id=? AND season=? AND status='completed'
             AND division IN (?,?)""",
        (guild_id, season, DIVISIONS[0], DIVISIONS[1]),
    ).fetchall()
    by_division = {row["division"]: row["id"] for row in competitions}
    if len(by_division) != 2:
        return None
    if conn.execute(
        "SELECT 1 FROM season_movements WHERE guild_id=? AND season=? LIMIT 1",
        (guild_id, season),
    ).fetchone():
        return None

    first_id, second_id = by_division[DIVISIONS[0]], by_division[DIVISIONS[1]]
    tables = []
    for competition_id in (first_id, second_id):
        entries = conn.execute(
            "SELECT COUNT(*) FROM competition_entries WHERE guild_id=? AND competition_id=?",
            (guild_id, competition_id),
        ).fetchone()[0]
        pending = conn.execute(
            "SELECT COUNT(*) FROM matches WHERE guild_id=? AND competition_id=? AND status<>'official'",
            (guild_id, competition_id),
        ).fetchone()[0]
        table = overall_group_table(conn, guild_id, competition_id)
        if entries != 12 or pending or len(table) != 12:
            return None
        tables.append(table)

    promoted = tables[1][:2]
    relegated = tables[0][-2:]
    changes = [
        *((row["id"], DIVISIONS[1], DIVISIONS[0], second_id) for row in promoted),
        *((row["id"], DIVISIONS[0], DIVISIONS[1], first_id) for row in relegated),
    ]
    for club_id, old_division, new_division, competition_id in changes:
        conn.execute(
            """INSERT INTO season_movements
               (guild_id,season,club_id,from_division,to_division,competition_id)
               VALUES(?,?,?,?,?,?)""",
            (guild_id, season, club_id, old_division, new_division, competition_id),
        )
        conn.execute(
            "UPDATE clubs SET division=? WHERE id=? AND guild_id=?",
            (new_division, club_id, guild_id),
        )
    return {
        "promoted": [row["name"] for row in promoted],
        "relegated": [row["name"] for row in relegated],
    }



class FRSSeasonCreateModal(discord.ui.Modal, title="🇧🇷 Criar temporada | 🇺🇸 Create season"):
    name = discord.ui.TextInput(label="🇧🇷 Nome | 🇺🇸 Name", min_length=3, max_length=60)
    season = discord.ui.TextInput(label="🇧🇷 Temporada | 🇺🇸 Season", placeholder="2026", max_length=30)
    division = discord.ui.TextInput(label="🇧🇷 Divisão | 🇺🇸 Division", placeholder="Primeira Divisão ou Segunda Divisão", max_length=30)

    def __init__(self, cog):
        super().__init__()
        self.cog = cog

    async def on_submit(self, interaction: discord.Interaction):
        await self.cog.season_create(interaction, str(self.name), str(self.season), str(self.division))


class FRSCompetitionsPanel(discord.ui.View):
    def __init__(self, cog):
        super().__init__(timeout=None)
        self.cog = cog

    @discord.ui.button(label="🇧🇷 Temporadas | 🇺🇸 Seasons", emoji="🏆", style=discord.ButtonStyle.primary, custom_id="frs:competitions:seasons")
    async def seasons(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.cog.panel_seasons(interaction)

    @discord.ui.button(label="🇧🇷 Classificação | 🇺🇸 Standings", emoji="📊", style=discord.ButtonStyle.secondary, custom_id="frs:competitions:standings")
    async def standings(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.cog.panel_standings(interaction)

    @discord.ui.button(label="🇧🇷 Campeões | 🇺🇸 Champions", emoji="🥇", style=discord.ButtonStyle.secondary, custom_id="frs:competitions:champions")
    async def champions(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.cog.panel_champions(interaction)

    @discord.ui.button(label="🇧🇷 Criar temporada | 🇺🇸 Create season", emoji="➕", style=discord.ButtonStyle.success, custom_id="frs:competitions:create")
    async def create(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not isinstance(interaction.user, discord.Member) or not manager(interaction.user):
            await interaction.response.send_message("🇧🇷 Acesso restrito à Diretoria.\n🇺🇸 Board access only.", ephemeral=True)
            return
        await interaction.response.send_modal(FRSSeasonCreateModal(self.cog))


class FRSCompetitions(commands.Cog):
    """Calendário, grupos, classificação e mata-mata das temporadas MYX."""

    def __init__(self, bot):
        self.bot = bot
        db.initialize()


    async def cog_load(self):
        self.bot.add_view(FRSCompetitionsPanel(self))

    @app_commands.command(name="myx-competicoes-painel", description="Publicar o painel bilíngue de competições MYX.")
    async def publish_competitions_panel(self, interaction: discord.Interaction):
        if not await self.authorize(interaction):
            return
        embed = discord.Embed(
            title="🏆 MYSTRIX OFFICIAL FC · COMPETIÇÕES",
            description=(
                "🇧🇷 **PORTUGUÊS**\nAcompanhe temporadas, classificações e campeões. A Diretoria pode criar competições pelo painel.\n\n"
                "🇺🇸 **ENGLISH**\nFollow seasons, standings and champions. The Board can create competitions from this panel."
            ),
            color=discord.Color.from_rgb(20, 184, 232),
        )
        embed.add_field(name="🇧🇷 Gestão esportiva", value="Temporadas · Classificação · Campeões · Criar competição", inline=False)
        embed.add_field(name="🇺🇸 Competition management", value="Seasons · Standings · Champions · Create competition", inline=False)
        embed.set_footer(text="MYSTRIX OFFICIAL FC · 🇧🇷 MYSTRIX OFFICIAL FC | 🇺🇸 MYSTRIX OFFICIAL FC")
        await interaction.channel.send(embed=embed, view=FRSCompetitionsPanel(self))
        await interaction.response.send_message("✅ Painel publicado. | Panel published.", ephemeral=True)

    async def panel_seasons(self, interaction: discord.Interaction):
        with db.connect() as conn:
            rows = conn.execute(
                """SELECT id,name,season,division,status,category FROM competitions
                   WHERE guild_id=? AND archived_at IS NULL
                   ORDER BY season DESC,sort_order ASC,id DESC LIMIT 12""",
                (interaction.guild_id,),
            ).fetchall()
        embed = discord.Embed(title="🏆 🇧🇷 Temporadas | 🇺🇸 Seasons", color=discord.Color.from_rgb(20, 184, 232))
        embed.description = "\n".join(
            f"**{r['name']} · {r['season']}**\n🇧🇷 Divisão: {r['division']} · Estado: {r['status']}\n🇺🇸 Division: {r['division']} · Status: {r['status']} · ID #{r['id']}"
            for r in rows
        )[:4000] if rows else "🇧🇷 Nenhuma temporada cadastrada.\n🇺🇸 No seasons registered yet."
        await interaction.response.send_message(embed=embed, ephemeral=True)

    async def panel_standings(self, interaction: discord.Interaction):
        with db.connect() as conn:
            comps = conn.execute(
                """SELECT id,name,season FROM competitions
                   WHERE guild_id=? AND status IN ('active','completed') AND archived_at IS NULL
                   ORDER BY season DESC,sort_order ASC,id DESC LIMIT 5""",
                (interaction.guild_id,),
            ).fetchall()
            sections = []
            for comp in comps:
                lines = [f"**{comp['name']} · {comp['season']}**"]
                for group in GROUPS:
                    rows = standings_for_group(conn, interaction.guild_id, comp["id"], group)
                    if rows:
                        lines.append(f"**Grupo {group} | Group {group}**")
                        for pos, row in enumerate(rows, 1):
                            points = (row["wins"] or 0) * 3 + (row["draws"] or 0)
                            lines.append(f"{pos}. {row['name']} — {points} pts")
                if len(lines) > 1:
                    sections.append("\n".join(lines))
        desc = "\n\n".join(sections)[:4000] or "🇧🇷 Ainda não há resultados registrados.\n🇺🇸 No results recorded yet."
        embed = discord.Embed(title="📊 🇧🇷 Classificação | 🇺🇸 Standings", description=desc, color=discord.Color.from_rgb(20, 184, 232))
        await interaction.response.send_message(embed=embed, ephemeral=True)

    async def panel_champions(self, interaction: discord.Interaction):
        with db.connect() as conn:
            rows = conn.execute(
                """SELECT cp.name,cp.season,cp.division,c.name champion,r.name runner_up
                   FROM competitions cp LEFT JOIN clubs c ON c.id=cp.champion_club_id
                   LEFT JOIN clubs r ON r.id=cp.runner_up_club_id
                   WHERE cp.guild_id=? AND cp.status='completed' ORDER BY cp.closed_at DESC LIMIT 12""",
                (interaction.guild_id,),
            ).fetchall()
        desc = "\n".join(
            f"**{r['name']} · {r['season']} · {r['division']}**\n🇧🇷 Campeão: {r['champion']} · Vice: {r['runner_up']}\n🇺🇸 Champion: {r['champion']} · Runner-up: {r['runner_up']}"
            for r in rows
        )[:4000] if rows else "🇧🇷 Ainda não há campeões registrados.\n🇺🇸 No champions recorded yet."
        embed = discord.Embed(title="🥇 🇧🇷 Histórico de campeões | 🇺🇸 Champions history", description=desc, color=discord.Color.from_rgb(20, 184, 232))
        await interaction.response.send_message(embed=embed, ephemeral=True)

    async def authorize(self, interaction: discord.Interaction) -> bool:
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            await interaction.response.send_message("Use este comando no servidor MYX.", ephemeral=True)
            return False
        if not manager(interaction.user):
            await interaction.response.send_message("Acesso restrito à Presidência e à Diretoria autorizada.", ephemeral=True)
            return False
        return True

    @app_commands.command(name="myx-temporada-criar", description="Criar uma temporada de uma das divisões.")
    @app_commands.describe(divisao="Divisão que disputará a competição")
    async def season_create(self, interaction: discord.Interaction, nome: str, temporada: str, divisao: str):
        if not await self.authorize(interaction):
            return
        nome, temporada = " ".join(nome.split()), " ".join(temporada.split())
        if not nome or not temporada or len(nome) > 60 or len(temporada) > 30 or divisao not in DIVISIONS:
            await interaction.response.send_message("Informe nome, temporada e uma divisão válida.", ephemeral=True)
            return
        try:
            with db.transaction() as conn:
                order = conn.execute(
                    "SELECT COALESCE(MAX(sort_order),-1)+1 FROM competitions WHERE guild_id=? AND season=?",
                    (interaction.guild_id, temporada),
                ).fetchone()[0]
                cur = conn.execute(
                    "INSERT INTO competitions(guild_id,name,season,division,sort_order) VALUES(?,?,?,?,?)",
                    (interaction.guild_id, nome, temporada, divisao, order),
                )
                db.audit(conn, interaction.guild_id, interaction.user.id, "season.created", "competition", cur.lastrowid, divisao)
            await interaction.response.send_message(
                f"Temporada **{nome} · {temporada}** criada para **{divisao}**. ID: #{cur.lastrowid}.",
                ephemeral=True,
            )
        except sqlite3.IntegrityError:
            await interaction.response.send_message("Essa competição já existe nessa temporada.", ephemeral=True)

    @app_commands.command(name="myx-inscrever-clube", description="Inscrever um clube aprovado em uma temporada.")
    async def enroll_club(self, interaction: discord.Interaction, competicao_id: int, clube_id: int):
        if not await self.authorize(interaction):
            return
        with db.transaction() as conn:
            comp = conn.execute(
                "SELECT division,status FROM competitions WHERE id=? AND guild_id=?",
                (competicao_id, interaction.guild_id),
            ).fetchone()
            club = conn.execute(
                "SELECT name,division,status FROM clubs WHERE id=? AND guild_id=?",
                (clube_id, interaction.guild_id),
            ).fetchone()
            if not comp or comp["status"] != "planned" or not club or club["status"] != "approved":
                await interaction.response.send_message("Temporada aberta ou clube aprovado não encontrado.", ephemeral=True)
                return
            if club["division"] != comp["division"]:
                await interaction.response.send_message("O clube precisa pertencer à mesma divisão da temporada.", ephemeral=True)
                return
            count = conn.execute(
                "SELECT COUNT(*) FROM competition_entries WHERE competition_id=?", (competicao_id,)
            ).fetchone()[0]
            if count >= 12:
                await interaction.response.send_message("A temporada já possui 12 clubes inscritos.", ephemeral=True)
                return
            try:
                conn.execute(
                    "INSERT INTO competition_entries(guild_id,competition_id,club_id) VALUES(?,?,?)",
                    (interaction.guild_id, competicao_id, clube_id),
                )
            except sqlite3.IntegrityError:
                await interaction.response.send_message("Esse clube já está inscrito.", ephemeral=True)
                return
            db.audit(conn, interaction.guild_id, interaction.user.id, "season.club_enrolled", "competition", competicao_id, f"club={clube_id}")
        await interaction.response.send_message(f"**{club['name']}** inscrito na temporada #{competicao_id}.", ephemeral=True)

    @app_commands.command(name="myx-inscritos", description="Ver os clubes inscritos em uma temporada.")
    async def enrolled(self, interaction: discord.Interaction, competicao_id: int):
        if not interaction.guild:
            await interaction.response.send_message("Use no servidor MYX.", ephemeral=True)
            return
        with db.connect() as conn:
            comp = conn.execute(
                "SELECT name,season,division,status FROM competitions WHERE id=? AND guild_id=?",
                (competicao_id, interaction.guild_id),
            ).fetchone()
            rows = conn.execute(
                """SELECT c.id,c.name,e.group_code FROM competition_entries e
                   JOIN clubs c ON c.id=e.club_id
                   WHERE e.guild_id=? AND e.competition_id=? ORDER BY c.name""",
                (interaction.guild_id, competicao_id),
            ).fetchall()
        if not comp:
            await interaction.response.send_message("Temporada não encontrada.", ephemeral=True)
            return
        lines = [f"**{comp['name']} · {comp['season']}**", f"{comp['division']} · {len(rows)}/12 inscritos · {comp['status']}"]
        lines.extend(f"#{r['id']} {r['name']}" + (f" · Grupo {r['group_code']}" if r["group_code"] else "") for r in rows)
        await interaction.response.send_message("\n".join(lines)[:1900], ephemeral=True)

    @app_commands.command(name="myx-grupos-gerar", description="Distribuir 12 clubes em três grupos e gerar o calendário da fase de grupos.")
    async def generate_groups(self, interaction: discord.Interaction, competicao_id: int):
        if not await self.authorize(interaction):
            return
        with db.transaction() as conn:
            comp = conn.execute(
                "SELECT status FROM competitions WHERE id=? AND guild_id=?", (competicao_id, interaction.guild_id)
            ).fetchone()
            entries = conn.execute(
                """SELECT e.club_id,c.name FROM competition_entries e JOIN clubs c ON c.id=e.club_id
                   WHERE e.guild_id=? AND e.competition_id=? ORDER BY c.name COLLATE NOCASE""",
                (interaction.guild_id, competicao_id),
            ).fetchall()
            if not comp or comp["status"] != "planned":
                await interaction.response.send_message("Temporada não encontrada ou já iniciada.", ephemeral=True)
                return
            if len(entries) != 12:
                await interaction.response.send_message(f"São necessários exatamente 12 clubes inscritos. Atual: {len(entries)}/12.", ephemeral=True)
                return
            # Distribuição alternada após ordenação alfabética, evitando concentrar clubes por nome.
            for index, entry in enumerate(entries):
                group = GROUPS[index % 3]
                conn.execute(
                    "UPDATE competition_entries SET group_code=?,seed=? WHERE competition_id=? AND club_id=?",
                    (group, index + 1, competicao_id, entry["club_id"]),
                )
            fixtures = []
            for group in GROUPS:
                teams = [entry["club_id"] for index, entry in enumerate(entries) if index % 3 == GROUPS.index(group)]
                # Método circular: quatro clubes, três rodadas, dois jogos por rodada.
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
                    (interaction.guild_id, competicao_id, home, away, round_no, group, round_no),
                )
            conn.execute("UPDATE competitions SET status='active' WHERE id=?", (competicao_id,))
            db.audit(conn, interaction.guild_id, interaction.user.id, "season.groups_generated", "competition", competicao_id, "3 grupos; 12 clubes; 18 partidas")
        await interaction.response.send_message(
            "Grupos gerados e calendário criado: **A, B e C**, com 4 clubes por grupo e 3 rodadas (18 partidas).",
            ephemeral=True,
        )

    @app_commands.command(name="myx-calendario", description="Consultar partidas agendadas e seus resultados.")
    async def calendar(self, interaction: discord.Interaction, competicao_id: int):
        if not interaction.guild:
            await interaction.response.send_message("Use no servidor MYX.", ephemeral=True)
            return
        with db.connect() as conn:
            comp = conn.execute("SELECT name,season FROM competitions WHERE id=? AND guild_id=?", (competicao_id, interaction.guild_id)).fetchone()
            rows = conn.execute(
                """SELECT m.id,m.stage,m.group_code,m.round_no,m.home_score,m.away_score,m.status,
                          h.short_name home,a.short_name away
                   FROM matches m JOIN clubs h ON h.id=m.home_club_id JOIN clubs a ON a.id=m.away_club_id
                   WHERE m.guild_id=? AND m.competition_id=?
                   ORDER BY CASE m.stage WHEN 'grupos' THEN 0 WHEN 'quartas' THEN 1 WHEN 'semifinal' THEN 2 ELSE 3 END,
                            m.group_code,m.round_no,m.id""",
                (interaction.guild_id, competicao_id),
            ).fetchall()
        if not comp:
            await interaction.response.send_message("Temporada não encontrada.", ephemeral=True)
            return
        lines = [f"**CALENDÁRIO · {comp['name']} · {comp['season']}**"]
        for r in rows[:45]:
            stage = f"Grupo {r['group_code']} · Rodada {r['round_no']}" if r["stage"] == "grupos" else f"{STAGES.get(r['stage'], r['stage'])}"
            result = f"{r['home_score']} x {r['away_score']}" if r["status"] == "official" else "A agendar"
            lines.append(f"#{r['id']} · {stage}: **{r['home']} x {r['away']}** · {result}")
        await interaction.response.send_message("\n".join(lines)[:1900] or "Nenhuma partida gerada.", ephemeral=True)

    @app_commands.command(name="myx-partida-finalizar", description="Registrar o placar de uma partida do calendário.")
    async def finish_match(
        self, interaction: discord.Interaction, partida_id: int,
        gols_mandante: app_commands.Range[int, 0, 99],
        gols_visitante: app_commands.Range[int, 0, 99],
    ):
        if not await self.authorize(interaction):
            return
        with db.transaction() as conn:
            match = conn.execute(
                "SELECT * FROM matches WHERE id=? AND guild_id=?", (partida_id, interaction.guild_id)
            ).fetchone()
            if not match or match["status"] != "scheduled":
                await interaction.response.send_message("Partida agendada não encontrada ou já finalizada.", ephemeral=True)
                return
            conn.execute(
                """UPDATE matches SET home_score=?,away_score=?,status='official',played_at=CURRENT_TIMESTAMP
                   WHERE id=?""",
                (gols_mandante, gols_visitante, partida_id),
            )
            db.audit(conn, interaction.guild_id, interaction.user.id, "match.finished", "match", partida_id, f"{gols_mandante}x{gols_visitante}")
        await interaction.response.send_message(f"Resultado oficial salvo na partida #{partida_id}: **{gols_mandante} x {gols_visitante}**.", ephemeral=True)

    @app_commands.command(name="myx-desempate-registrar", description="Registrar disputa de pênaltis em uma eliminatória empatada.")
    async def record_penalties(
        self, interaction: discord.Interaction, partida_id: int,
        penaltis_mandante: app_commands.Range[int, 0, 30],
        penaltis_visitante: app_commands.Range[int, 0, 30],
    ):
        if not await self.authorize(interaction):
            return
        if penaltis_mandante == penaltis_visitante:
            await interaction.response.send_message("A disputa precisa ter um vencedor.", ephemeral=True)
            return
        with db.transaction() as conn:
            match = conn.execute(
                "SELECT stage,home_score,away_score,status FROM matches WHERE id=? AND guild_id=?",
                (partida_id, interaction.guild_id),
            ).fetchone()
            if not match or match["status"] != "official" or match["stage"] not in {"quartas", "semifinal", "final"}:
                await interaction.response.send_message("Partida eliminatória oficial não encontrada.", ephemeral=True)
                return
            if match["home_score"] != match["away_score"]:
                await interaction.response.send_message("Pênaltis só podem ser registrados quando o placar da partida termina empatado.", ephemeral=True)
                return
            conn.execute(
                "UPDATE matches SET home_penalties=?,away_penalties=? WHERE id=?",
                (penaltis_mandante, penaltis_visitante, partida_id),
            )
            db.audit(conn, interaction.guild_id, interaction.user.id, "match.penalties_recorded", "match", partida_id, f"{penaltis_mandante}x{penaltis_visitante}")
        await interaction.response.send_message(
            f"Desempate da partida #{partida_id} registrado: **{penaltis_mandante} x {penaltis_visitante}** nos pênaltis.",
            ephemeral=True,
        )

    @app_commands.command(name="myx-grupos-classificacao", description="Ver a classificação separada dos grupos A, B e C.")
    async def group_standings(self, interaction: discord.Interaction, competicao_id: int):
        if not interaction.guild:
            await interaction.response.send_message("Use no servidor MYX.", ephemeral=True)
            return
        with db.connect() as conn:
            comp = conn.execute("SELECT name,season FROM competitions WHERE id=? AND guild_id=?", (competicao_id, interaction.guild_id)).fetchone()
            if not comp:
                await interaction.response.send_message("Temporada não encontrada.", ephemeral=True)
                return
            sections = []
            for group in GROUPS:
                rows = standings_for_group(conn, interaction.guild_id, competicao_id, group)
                if not rows:
                    continue
                lines = [f"**GRUPO {group}**", "POS | CLUBE | J | V | E | D | SG | P"]
                for index, row in enumerate(rows, 1):
                    wins, draws = row["wins"] or 0, row["draws"] or 0
                    gf, ga = row["gf"] or 0, row["ga"] or 0
                    lines.append(f"{index}. {row['name'][:17]} | {row['played'] or 0} | {wins} | {draws} | {row['losses'] or 0} | {gf-ga} | {wins*3+draws}")
                sections.append("\n".join(lines))
        await interaction.response.send_message(f"**{comp['name']} · {comp['season']}**\n" + "\n".join(sections)[:1850], ephemeral=False)

    @app_commands.command(name="myx-mata-mata-gerar", description="Classificar oito clubes e gerar as quartas de final.")
    async def generate_knockout(self, interaction: discord.Interaction, competicao_id: int):
        if not await self.authorize(interaction):
            return
        with db.transaction() as conn:
            comp = conn.execute("SELECT status FROM competitions WHERE id=? AND guild_id=?", (competicao_id, interaction.guild_id)).fetchone()
            if not comp or comp["status"] != "active":
                await interaction.response.send_message("Temporada ativa não encontrada.", ephemeral=True)
                return
            pending = conn.execute(
                "SELECT COUNT(*) FROM matches WHERE competition_id=? AND stage='grupos' AND status<>'official'",
                (competicao_id,),
            ).fetchone()[0]
            if pending:
                await interaction.response.send_message(f"Ainda existem {pending} partidas da fase de grupos sem resultado.", ephemeral=True)
                return
            if conn.execute("SELECT 1 FROM matches WHERE competition_id=? AND stage<>'grupos' LIMIT 1", (competicao_id,)).fetchone():
                await interaction.response.send_message("O mata-mata já foi iniciado.", ephemeral=True)
                return
            qualifiers = []
            for group in GROUPS:
                rows = standings_for_group(conn, interaction.guild_id, competicao_id, group)
                if len(rows) != 4:
                    await interaction.response.send_message("A fase de grupos precisa ter os três grupos completos.", ephemeral=True)
                    return
                qualifiers.extend((row, group, position) for position, row in enumerate(rows[:2], 1))
                qualifiers.append((rows[2], group, 3))
            thirds = [item for item in qualifiers if item[2] == 3]
            thirds.sort(key=lambda item: (
                -((item[0]["wins"] or 0) * 3 + (item[0]["draws"] or 0)),
                -((item[0]["gf"] or 0) - (item[0]["ga"] or 0)),
                -(item[0]["gf"] or 0),
                item[0]["name"].casefold(),
            ))
            qualifiers = [item for item in qualifiers if item[2] != 3] + thirds[:2]
            qualifiers.sort(key=lambda item: (
                -((item[0]["wins"] or 0) * 3 + (item[0]["draws"] or 0)),
                -((item[0]["gf"] or 0) - (item[0]["ga"] or 0)),
                -(item[0]["gf"] or 0),
                item[0]["name"].casefold(),
            ))
            if len(qualifiers) != 8:
                await interaction.response.send_message("Não foi possível definir os oito classificados.", ephemeral=True)
                return
            pairs = [(qualifiers[i][0]["id"], qualifiers[7-i][0]["id"]) for i in range(4)]
            for home, away in pairs:
                conn.execute(
                    """INSERT INTO matches(guild_id,competition_id,home_club_id,away_club_id,
                       home_score,away_score,status,stage,round_no)
                       VALUES(?,?,?, ?,0,0,'scheduled','quartas',1)""",
                    (interaction.guild_id, competicao_id, home, away),
                )
            db.audit(conn, interaction.guild_id, interaction.user.id, "season.quarterfinals_generated", "competition", competicao_id, "8 classificados")
        await interaction.response.send_message("Quartas de final geradas: os 2 primeiros de cada grupo e os 2 melhores terceiros avançaram.", ephemeral=True)

    @app_commands.command(name="myx-mata-mata-avancar", description="Gerar a próxima fase a partir dos vencedores.")
    async def advance_knockout(self, interaction: discord.Interaction, competicao_id: int):
        if not await self.authorize(interaction):
            return
        with db.transaction() as conn:
            comp = conn.execute("SELECT status FROM competitions WHERE id=? AND guild_id=?", (competicao_id, interaction.guild_id)).fetchone()
            if not comp or comp["status"] != "active":
                await interaction.response.send_message("Temporada ativa não encontrada.", ephemeral=True)
                return
            current = conn.execute(
                """SELECT stage FROM matches WHERE competition_id=? AND stage IN ('quartas','semifinal','final')
                   ORDER BY CASE stage WHEN 'quartas' THEN 1 WHEN 'semifinal' THEN 2 ELSE 3 END DESC LIMIT 1""",
                (competicao_id,),
            ).fetchone()
            if not current:
                await interaction.response.send_message("As quartas ainda não foram geradas.", ephemeral=True)
                return
            stage = current["stage"]
            pending = conn.execute(
                "SELECT COUNT(*) FROM matches WHERE competition_id=? AND stage=? AND status<>'official'",
                (competicao_id, stage),
            ).fetchone()[0]
            if pending:
                await interaction.response.send_message(f"Finalize as {pending} partida(s) da fase atual antes de avançar.", ephemeral=True)
                return
            if conn.execute("SELECT 1 FROM matches WHERE competition_id=? AND stage IN ('semifinal','final') AND ?='quartas' LIMIT 1", (competicao_id, stage)).fetchone() or (stage == "semifinal" and conn.execute("SELECT 1 FROM matches WHERE competition_id=? AND stage='final' LIMIT 1", (competicao_id,)).fetchone()):
                await interaction.response.send_message("A próxima fase já foi criada.", ephemeral=True)
                return
            games = conn.execute(
                "SELECT home_club_id,away_club_id,home_score,away_score FROM matches WHERE competition_id=? AND stage=? ORDER BY id",
                (competicao_id, stage),
            ).fetchall()
            winners = []
            for game in games:
                if game["home_score"] == game["away_score"]:
                    penalties = conn.execute(
                        "SELECT home_penalties,away_penalties FROM matches WHERE competition_id=? AND stage=? AND home_club_id=? AND away_club_id=?",
                        (competicao_id, stage, game["home_club_id"], game["away_club_id"]),
                    ).fetchone()
                    if penalties is None or penalties["home_penalties"] is None or penalties["away_penalties"] is None or penalties["home_penalties"] == penalties["away_penalties"]:
                        await interaction.response.send_message("Registre um desempate por pênaltis válido antes de avançar.", ephemeral=True)
                        return
                    winners.append(game["home_club_id"] if penalties["home_penalties"] > penalties["away_penalties"] else game["away_club_id"])
                else:
                    winners.append(game["home_club_id"] if game["home_score"] > game["away_score"] else game["away_club_id"])
            if stage == "final":
                await interaction.response.send_message("A final já foi disputada. Use /myx-temporada-encerrar.", ephemeral=True)
                return
            next_stage = "semifinal" if stage == "quartas" else "final"
            for index in range(0, len(winners), 2):
                conn.execute(
                    """INSERT INTO matches(guild_id,competition_id,home_club_id,away_club_id,
                       home_score,away_score,status,stage,round_no)
                       VALUES(?,?,?, ?,0,0,'scheduled',?,1)""",
                    (interaction.guild_id, competicao_id, winners[index], winners[index+1], next_stage),
                )
            db.audit(conn, interaction.guild_id, interaction.user.id, "season.knockout_advanced", "competition", competicao_id, next_stage)
        await interaction.response.send_message(f"Fase **{STAGES[next_stage]}** gerada com {len(winners)//2} partida(s).", ephemeral=True)

    @app_commands.command(name="myx-temporada-encerrar", description="Encerrar a temporada e registrar campeão e vice.")
    async def close_season(self, interaction: discord.Interaction, competicao_id: int):
        if not await self.authorize(interaction):
            return
        with db.transaction() as conn:
            comp = conn.execute(
                "SELECT status,season FROM competitions WHERE id=? AND guild_id=?",
                (competicao_id, interaction.guild_id),
            ).fetchone()
            final = conn.execute(
                """SELECT home_club_id,away_club_id,home_score,away_score,home_penalties,away_penalties
                   FROM matches WHERE competition_id=? AND stage='final' AND status='official'
                   ORDER BY id DESC LIMIT 1""",
                (competicao_id,),
            ).fetchone()
            if not comp or comp["status"] != "active" or not final:
                await interaction.response.send_message("Temporada ativa ou final oficial não encontrada.", ephemeral=True)
                return
            pending = conn.execute(
                "SELECT COUNT(*) FROM matches WHERE guild_id=? AND competition_id=? AND status<>'official'",
                (interaction.guild_id, competicao_id),
            ).fetchone()[0]
            if pending:
                await interaction.response.send_message(
                    f"A temporada ainda tem {pending} partida(s) sem resultado oficial. Nenhuma alteração foi feita.",
                    ephemeral=True,
                )
                return
            if final["home_score"] == final["away_score"]:
                if final["home_penalties"] is None or final["away_penalties"] is None or final["home_penalties"] == final["away_penalties"]:
                    await interaction.response.send_message("Registre um desempate por pênaltis válido antes de encerrar a temporada.", ephemeral=True)
                    return
                champion = final["home_club_id"] if final["home_penalties"] > final["away_penalties"] else final["away_club_id"]
            else:
                champion = final["home_club_id"] if final["home_score"] > final["away_score"] else final["away_club_id"]
            runner_up = final["away_club_id"] if champion == final["home_club_id"] else final["home_club_id"]
            conn.execute(
                """UPDATE competitions SET status='completed',champion_club_id=?,
                   runner_up_club_id=?,closed_at=CURRENT_TIMESTAMP
                   WHERE id=? AND guild_id=?""",
                (champion, runner_up, competicao_id, interaction.guild_id),
            )
            db.audit(conn, interaction.guild_id, interaction.user.id, "season.closed", "competition", competicao_id, f"champion={champion};runner_up={runner_up}")
            names = conn.execute(
                "SELECT id,name FROM clubs WHERE guild_id=? AND id IN (?,?)",
                (interaction.guild_id, champion, runner_up),
            ).fetchall()
            movement = apply_promotion_relegation(conn, interaction.guild_id, comp["season"])
            if movement:
                db.audit(
                    conn, interaction.guild_id, interaction.user.id,
                    "season.promotion_relegation_applied", "season", competicao_id,
                    f"promoted={movement['promoted']};relegated={movement['relegated']}",
                )
        names_by_id = {row["id"]: row["name"] for row in names}
        message = (
            f"🏆 Temporada encerrada! Campeão: **{names_by_id[champion]}**. "
            f"Vice-campeão: **{names_by_id[runner_up]}**. O histórico foi preservado."
        )
        if movement:
            message += (
                "\n\n⬆️ **Promovidos:** " + ", ".join(movement["promoted"])
                + "\n⬇️ **Rebaixados:** " + ", ".join(movement["relegated"])
            )
        else:
            message += "\n\nA movimentação de divisão será aplicada quando as temporadas das duas divisões estiverem encerradas e completas."
        await interaction.response.send_message(message, ephemeral=False)

    @app_commands.command(name="myx-campeoes", description="Consultar campeões e vice-campeões das temporadas encerradas.")
    async def champions(self, interaction: discord.Interaction):
        if not interaction.guild:
            await interaction.response.send_message("Use no servidor MYX.", ephemeral=True)
            return
        with db.connect() as conn:
            rows = conn.execute(
                """SELECT cp.name,cp.season,cp.division,c.name champion,r.name runner_up
                   FROM competitions cp LEFT JOIN clubs c ON c.id=cp.champion_club_id
                   LEFT JOIN clubs r ON r.id=cp.runner_up_club_id
                   WHERE cp.guild_id=? AND cp.status='completed' ORDER BY cp.closed_at DESC LIMIT 15""",
                (interaction.guild_id,),
            ).fetchall()
        lines = ["🏆 **HISTÓRICO DE CAMPEÕES MYX**"]
        lines.extend(f"{r['season']} · {r['division']} · {r['name']}: **{r['champion']}** (vice: {r['runner_up']})" for r in rows)
        await interaction.response.send_message("\n".join(lines)[:1900] if rows else "Ainda não há temporadas encerradas.", ephemeral=False)


async def setup(bot):
    await bot.add_cog(FRSCompetitions(bot))
