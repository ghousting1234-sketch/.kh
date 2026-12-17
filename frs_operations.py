from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands

import frs_database as db
from frs_analytics import competition_standings, player_leaderboards


class FRSOperations(commands.Cog):
    """Public competition insights and a private federation operations summary."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        db.initialize()

    @app_commands.command(name="myx-tabela", description="Consultar a classificação oficial de uma competição.")
    @app_commands.describe(competicao_id="ID da competição no cadastro MYX")
    async def standings(self, interaction: discord.Interaction, competicao_id: int):
        if not interaction.guild:
            await interaction.response.send_message("Use este comando no servidor oficial da MYX.", ephemeral=True)
            return
        with db.connect() as conn:
            result = competition_standings(conn, interaction.guild_id, competicao_id)
        if not result:
            await interaction.response.send_message("Competição não encontrada ou arquivada.", ephemeral=True)
            return
        competition = result["competition"]
        lines = [
            f"**🏆 {competition['name']} · {competition['season']}**",
            f"{competition['division']} · Tabela calculada com resultados oficiais",
            "",
            "POS | CLUBE | PJ | V | E | D | SG | PTS",
        ]
        for row in result["table"][:16]:
            name = str(row["short_name"] or row["name"])[:14]
            lines.append(
                f"{row['position']}. {name} | {row['played']} | {row['wins']} | "
                f"{row['draws']} | {row['losses']} | {row['goal_difference']} | {row['points']}"
            )
        if not result["table"]:
            lines.append("Ainda não há clubes inscritos ou resultados registrados.")
        await interaction.response.send_message(
            "\n".join(lines)[:1950],
            allowed_mentions=discord.AllowedMentions.none(),
        )

    @app_commands.command(name="myx-ranking", description="Consultar rankings oficiais de jogadores da MYX.")
    @app_commands.choices(categoria=[
        app_commands.Choice(name="Artilharia · Gols", value="scorers"),
        app_commands.Choice(name="Assistências", value="assists"),
        app_commands.Choice(name="Nota média · mínimo 3 partidas", value="ratings"),
    ])
    async def rankings(self, interaction: discord.Interaction, categoria: app_commands.Choice[str]):
        if not interaction.guild:
            await interaction.response.send_message("Use este comando no servidor oficial da MYX.", ephemeral=True)
            return
        with db.connect() as conn:
            data = player_leaderboards(conn, interaction.guild_id, 10)
        rows = data.get(categoria.value, [])
        labels = {"scorers": "⚽ ARTILHARIA MYX", "assists": "🎯 RANKING DE ASSISTÊNCIAS",
                  "ratings": "⭐ NOTAS MÉDIAS MYX"}
        lines = [f"**{labels[categoria.value]}**", "Dados de partidas oficiais registradas."]
        for position, row in enumerate(rows, 1):
            club = row.get("club_short_name") or row.get("club_name") or "Sem clube"
            value = (f"{float(row['average_rating']):.2f}" if categoria.value == "ratings"
                     else str(int(row.get("goals" if categoria.value == "scorers" else "assists") or 0)))
            suffix = " de média" if categoria.value == "ratings" else (" gols" if categoria.value == "scorers" else " assist.")
            lines.append(f"{position}. **{row['player_name']}** · {club} — {value}{suffix}")
        if not rows:
            lines.append("Ainda não há estatísticas suficientes para este ranking.")
        await interaction.response.send_message(
            "\n".join(lines)[:1950],
            allowed_mentions=discord.AllowedMentions.none(),
        )

    @app_commands.command(name="myx-agenda", description="Consultar próximas partidas e últimos resultados oficiais.")
    async def agenda(self, interaction: discord.Interaction):
        if not interaction.guild:
            await interaction.response.send_message("Use este comando no servidor oficial da MYX.", ephemeral=True)
            return
        with db.connect() as conn:
            rows = conn.execute(
                """SELECT m.id,m.status,m.home_score,m.away_score,m.scheduled_at,m.played_at,
                          m.stage,m.round_no,h.short_name AS home,a.short_name AS away,
                          cp.name AS competition,cp.season
                   FROM matches m
                   LEFT JOIN clubs h ON h.id=m.home_club_id
                   LEFT JOIN clubs a ON a.id=m.away_club_id
                   LEFT JOIN competitions cp ON cp.id=m.competition_id
                   WHERE m.guild_id=? AND (
                       (m.status<>'official' AND TRIM(COALESCE(m.scheduled_at,''))<>'')
                       OR m.status='official')
                   ORDER BY CASE WHEN m.status='official' THEN 1 ELSE 0 END,
                            CASE WHEN m.status='official' THEN COALESCE(m.played_at,'')
                                 ELSE COALESCE(NULLIF(m.scheduled_at,''),'9999') END ASC
                   LIMIT 12""",
                (interaction.guild_id,),
            ).fetchall()
        lines = ["**🗓️ CENTRAL DE PARTIDAS · MYX**"]
        for row in rows:
            teams = f"{row['home'] or 'Casa'} × {row['away'] or 'Fora'}"
            if row["status"] == "official":
                score = f"{row['home_score']} × {row['away_score']}"
                stamp = row["played_at"] or "Resultado oficial"
                lines.append(f"✅ **{teams} · {score}**\n{row['competition'] or 'MYX'} · {stamp}")
            else:
                stamp = row["scheduled_at"] or "Data a definir"
                lines.append(f"⏳ **{teams}**\n{row['competition'] or 'MYX'} · {stamp}")
        if not rows:
            lines.append("Ainda não há partidas agendadas com data ou resultados oficiais.")
        await interaction.response.send_message(
            "\n\n".join(lines)[:1950],
            allowed_mentions=discord.AllowedMentions.none(),
        )

    @app_commands.command(name="myx-relatorio", description="Resumo privado das operações do clube MYSTRIX.")
    async def operations_report(self, interaction: discord.Interaction):
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            await interaction.response.send_message("Use este comando no servidor oficial.", ephemeral=True)
            return
        from frs_identity import is_management
        if not is_management(interaction.user):
            await interaction.response.send_message("Relatório restrito à Presidência e à Diretoria autorizada.", ephemeral=True)
            return
        queries = {
            "Clubes aprovados": "SELECT COUNT(*) FROM clubs WHERE guild_id=? AND status='approved'",
            "Jogadores ativos": "SELECT COUNT(*) FROM players WHERE guild_id=? AND status='active'",
            "Competições ativas": "SELECT COUNT(*) FROM competitions WHERE guild_id=? AND status='active' AND archived_at IS NULL",
            "Partidas oficiais": "SELECT COUNT(*) FROM matches WHERE guild_id=? AND status='official'",
            "Solicitações de clube": "SELECT COUNT(*) FROM club_requests WHERE guild_id=? AND status='pending'",
            "Revisões da imprensa": "SELECT COUNT(*) FROM press_releases WHERE guild_id=? AND status='pending'",
            "Processos STJD pendentes": "SELECT COUNT(*) FROM disciplinary_cases WHERE guild_id=? AND decision='pending'",
            "Cartas para validar": "SELECT COUNT(*) FROM player_cards WHERE guild_id=? AND status='pending'",
            "Contratos próximos do fim": """SELECT COUNT(*) FROM player_contracts WHERE guild_id=?
                AND status='active' AND date(end_date) BETWEEN date('now') AND date('now','+14 days')""",
            "Empréstimos para retorno": """SELECT COUNT(*) FROM player_loans WHERE guild_id=?
                AND status='active' AND date(end_date) BETWEEN date('now') AND date('now','+14 days')""",
        }
        with db.connect() as conn:
            values = {label: int(conn.execute(sql, (interaction.guild_id,)).fetchone()[0] or 0)
                      for label, sql in queries.items()}
        embed = discord.Embed(
            title="📊 MYX · RELATÓRIO DE OPERAÇÕES",
            description="Indicadores calculados a partir dos registros persistentes do clube MYSTRIX. Nenhuma decisão é tomada automaticamente.",
            color=discord.Color.from_rgb(20, 184, 232),
        )
        for label, value in values.items():
            embed.add_field(name=label, value=str(value), inline=True)
        embed.set_footer(text="MYSTRIX OFFICIAL FC · Uso interno da Diretoria")
        await interaction.response.send_message(embed=embed, ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(FRSOperations(bot))
