from __future__ import annotations

import os
import sqlite3

import discord
from discord import app_commands
from discord.ext import commands

import frs_database as db

CATEGORIES = (
    "Artilheiro", "Líder de assistências", "Melhor avaliação",
    "MVP", "Melhor goleiro", "Melhor técnico", "Revelação",
    "Fair Play", "Seleção da temporada",
)
AUTO_CATEGORIES = {
    "Artilheiro": ("goals", "SUM(s.goals)", "Maior número de gols registrados"),
    "Líder de assistências": ("assists", "SUM(s.assists)", "Maior número de assistências registradas"),
    "Melhor avaliação": ("rating", "AVG(s.rating)", "Maior média de avaliações oficiais (mínimo de 3 partidas avaliadas)"),
}


def manager(member: discord.Member) -> bool:
    allowed = {
        value.strip().casefold()
        for value in os.getenv(
            "FRS_MANAGEMENT_ROLE_NAMES",
            "Presidente,Vice-presidente,Diretoria,Diretor Executivo,Diretor de Competições,Secretário-geral",
        ).split(",") if value.strip()
    }
    return any(role.name.casefold() in allowed for role in member.roles)


class FRSAwards(commands.Cog):
    """Premiações auditáveis e arquivo histórico de membros da MYX."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        db.initialize()

    async def authorize(self, interaction: discord.Interaction) -> bool:
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            await interaction.response.send_message("Use este comando no servidor MYX.", ephemeral=True)
            return False
        if not manager(interaction.user):
            await interaction.response.send_message("Acesso restrito à Presidência e à Diretoria autorizada.", ephemeral=True)
            return False
        return True

    @app_commands.command(name="myx-premio-indicar", description="Indicar jogador para uma categoria da temporada.")
    @app_commands.describe(categoria="Categoria oficial", jogador_id="ID MYX do jogador", competicao_id="ID da temporada")
    @app_commands.choices(categoria=[app_commands.Choice(name=x, value=x) for x in CATEGORIES])
    async def nominate(self, interaction: discord.Interaction, categoria: app_commands.Choice[str],
                       jogador_id: int, competicao_id: int):
        if not await self.authorize(interaction):
            return
        with db.transaction() as conn:
            comp = conn.execute(
                "SELECT name,season,status FROM competitions WHERE id=? AND guild_id=?",
                (competicao_id, interaction.guild_id),
            ).fetchone()
            player = conn.execute(
                "SELECT player_name FROM players WHERE id=? AND guild_id=?",
                (jogador_id, interaction.guild_id),
            ).fetchone()
            if not comp or not player or comp["status"] not in {"active", "completed"}:
                await interaction.response.send_message("Temporada ou jogador não encontrado, ou temporada ainda não iniciada.", ephemeral=True)
                return
            exists = conn.execute(
                "SELECT id FROM awards WHERE guild_id=? AND competition_id=? AND player_id=? AND category=?",
                (interaction.guild_id, competicao_id, jogador_id, categoria.value),
            ).fetchone()
            if exists:
                await interaction.response.send_message("Este jogador já foi indicado nesta categoria e temporada.", ephemeral=True)
                return
            cur = conn.execute(
                "INSERT INTO awards(guild_id,competition_id,player_id,category,status) VALUES(?,?,?,?, 'nominated')",
                (interaction.guild_id, competicao_id, jogador_id, categoria.value),
            )
            db.audit(conn, interaction.guild_id, interaction.user.id, "award.nominated", "award", cur.lastrowid,
                     f"player={jogador_id};category={categoria.value}")
        await interaction.response.send_message(
            f"🏅 **{player['player_name']}** indicado para **{categoria.value}** · {comp['name']} ({comp['season']}). Indicação #{cur.lastrowid}.",
            ephemeral=False,
        )

    @app_commands.command(name="myx-premio-sugerir", description="Gerar indicações sugeridas a partir das estatísticas oficiais.")
    @app_commands.choices(categoria=[
        app_commands.Choice(name="Artilheiro", value="Artilheiro"),
        app_commands.Choice(name="Líder de assistências", value="Líder de assistências"),
        app_commands.Choice(name="Melhor avaliação", value="Melhor avaliação"),
    ])
    async def suggest(self, interaction: discord.Interaction, competicao_id: int,
                      categoria: app_commands.Choice[str]):
        if not await self.authorize(interaction):
            return
        metric, aggregate, description = AUTO_CATEGORIES[categoria.value]
        having = "COUNT(s.rating)>=3" if metric == "rating" else f"{aggregate}>0"
        with db.transaction() as conn:
            comp = conn.execute(
                "SELECT name,season,status FROM competitions WHERE id=? AND guild_id=?",
                (competicao_id, interaction.guild_id),
            ).fetchone()
            if not comp or comp["status"] not in {"active", "completed"}:
                await interaction.response.send_message("Temporada ativa ou encerrada não encontrada.", ephemeral=True)
                return
            if metric == "rating":
                rows = conn.execute(
                    """SELECT p.id,p.player_name,AVG(s.rating) AS metric,COUNT(DISTINCT s.match_id) AS appearances
                       FROM player_match_stats s JOIN players p ON p.id=s.player_id
                       JOIN matches m ON m.id=s.match_id
                       WHERE s.guild_id=? AND m.competition_id=? AND m.status='official' AND s.rating IS NOT NULL
                       GROUP BY p.id,p.player_name HAVING COUNT(DISTINCT s.match_id)>=3
                       ORDER BY metric DESC,p.player_name COLLATE NOCASE LIMIT 5""",
                    (interaction.guild_id, competicao_id),
                ).fetchall()
            else:
                rows = conn.execute(
                    f"""SELECT p.id,p.player_name,{aggregate} AS metric,COUNT(DISTINCT s.match_id) AS appearances
                        FROM player_match_stats s JOIN players p ON p.id=s.player_id
                        JOIN matches m ON m.id=s.match_id
                        WHERE s.guild_id=? AND m.competition_id=? AND m.status='official'
                        GROUP BY p.id,p.player_name HAVING {having}
                        ORDER BY metric DESC,p.player_name COLLATE NOCASE LIMIT 5""",
                    (interaction.guild_id, competicao_id),
                ).fetchall()
            if not rows:
                await interaction.response.send_message("Ainda não há dados oficiais suficientes para sugerir indicações.", ephemeral=True)
                return
            created = []
            for row in rows:
                cur = conn.execute(
                    """INSERT OR IGNORE INTO awards(guild_id,competition_id,player_id,category,status)
                       VALUES(?,?,?,?,'nominated')""",
                    (interaction.guild_id, competicao_id, row["id"], categoria.value),
                )
                if cur.rowcount:
                    created.append((row["player_name"], row["metric"], row["appearances"], cur.lastrowid))
            db.audit(conn, interaction.guild_id, interaction.user.id, "award.suggestions_generated",
                     "competition", competicao_id, f"category={categoria.value};created={len(created)}")
        lines = [f"**Sugestões · {categoria.value}**", f"{comp['name']} · {comp['season']}", description]
        lines.extend(f"#{item[3]} · {item[0]} — {item[1]:.2f} ({item[2]} partidas)" for item in created)
        if not created:
            lines.append("Todos os nomes já estavam indicados.")
        lines.append("Sugestões estatísticas não escolhem vencedores automaticamente.")
        await interaction.response.send_message("\n".join(lines)[:1900], ephemeral=False)

    @app_commands.command(name="myx-premios", description="Consultar indicações e vencedores de uma temporada.")
    async def list_awards(self, interaction: discord.Interaction, competicao_id: int):
        if not interaction.guild:
            await interaction.response.send_message("Use no servidor MYX.", ephemeral=True)
            return
        with db.connect() as conn:
            comp = conn.execute(
                "SELECT name,season FROM competitions WHERE id=? AND guild_id=?",
                (competicao_id, interaction.guild_id),
            ).fetchone()
            rows = conn.execute(
                """SELECT a.id,a.category,a.status,a.integrity_note,p.player_name
                   FROM awards a LEFT JOIN players p ON p.id=a.player_id
                   WHERE a.guild_id=? AND a.competition_id=? ORDER BY a.category,a.id""",
                (interaction.guild_id, competicao_id),
            ).fetchall()
        if not comp:
            await interaction.response.send_message("Temporada não encontrada.", ephemeral=True)
            return
        lines = [f"🏆 **MYX AWARDS · {comp['name']} · {comp['season']}**"]
        for row in rows:
            label = "VENCEDOR" if row["status"] == "winner" else "Indicado"
            lines.append(f"#{row['id']} · {row['category']}: **{row['player_name'] or 'Registro histórico'}** · {label}")
            if row["integrity_note"]:
                lines.append(f"  Integridade: {row['integrity_note'][:140]}")
        await interaction.response.send_message("\n".join(lines)[:1950] if rows else "Ainda não há indicações para esta temporada.", ephemeral=False)

    @app_commands.command(name="myx-premio-vencedor", description="Registrar oficialmente o vencedor de uma categoria.")
    async def set_winner(self, interaction: discord.Interaction, premio_id: int):
        if not await self.authorize(interaction):
            return
        with db.transaction() as conn:
            award = conn.execute(
                """SELECT a.*,p.player_name FROM awards a LEFT JOIN players p ON p.id=a.player_id
                   WHERE a.id=? AND a.guild_id=?""",
                (premio_id, interaction.guild_id),
            ).fetchone()
            if not award:
                await interaction.response.send_message("Indicação não encontrada.", ephemeral=True)
                return
            if award["status"] == "winner":
                await interaction.response.send_message("Esta indicação já está marcada como vencedora.", ephemeral=True)
                return
            conn.execute(
                "UPDATE awards SET status='nominated' WHERE guild_id=? AND competition_id=? AND category=? AND status='winner'",
                (interaction.guild_id, award["competition_id"], award["category"]),
            )
            conn.execute("UPDATE awards SET status='winner' WHERE id=?", (premio_id,))
            db.audit(conn, interaction.guild_id, interaction.user.id, "award.winner_recorded", "award", premio_id,
                     f"player={award['player_id']};category={award['category']}")
        await interaction.response.send_message(
            f"🏆 **{award['player_name'] or 'Registro'}** venceu **{award['category']}**. Resultado registrado no histórico MYX.",
            ephemeral=False,
        )

    @app_commands.command(name="myx-premio-integridade", description="Registrar ajuste de integridade baseado em decisão confirmada do STJD.")
    @app_commands.describe(premio_id="Indicação", caso_id="Caso STJD com decisão procedente", ajuste_percentual="Ajuste documentado de 0 a 100; não é desclassificação automática", justificativa="Motivo e referência da decisão")
    async def integrity_adjustment(self, interaction: discord.Interaction, premio_id: int,
                                   caso_id: int, ajuste_percentual: app_commands.Range[int, 0, 100],
                                   justificativa: str):
        if not await self.authorize(interaction):
            return
        justification = " ".join(justificativa.split())
        if not justification or len(justification) > 500:
            await interaction.response.send_message("A justificativa deve ter entre 1 e 500 caracteres.", ephemeral=True)
            return
        with db.transaction() as conn:
            award = conn.execute(
                "SELECT id,player_id,competition_id,category FROM awards WHERE id=? AND guild_id=?",
                (premio_id, interaction.guild_id),
            ).fetchone()
            case = conn.execute(
                "SELECT id,player_id,decision,appeal_status,subject FROM disciplinary_cases WHERE id=? AND guild_id=?",
                (caso_id, interaction.guild_id),
            ).fetchone()
            if not award or not case or award["player_id"] is None or case["player_id"] != award["player_id"]:
                await interaction.response.send_message("Indicação e caso STJD não correspondem ao mesmo jogador.", ephemeral=True)
                return
            if case["decision"] != "procedente":
                await interaction.response.send_message("Só uma decisão STJD marcada como procedente pode fundamentar o registro.", ephemeral=True)
                return
            if case["appeal_status"] == "pending":
                await interaction.response.send_message("O recurso está pendente. Aguarde sua conclusão antes de registrar o ajuste.", ephemeral=True)
                return
            note = f"Ajuste de integridade: {ajuste_percentual}% · STJD #{caso_id} · {justification}"
            conn.execute("UPDATE awards SET integrity_note=? WHERE id=?", (note, premio_id))
            db.audit(conn, interaction.guild_id, interaction.user.id, "award.integrity_adjusted", "award", premio_id,
                     f"case={caso_id};adjustment={ajuste_percentual};{justification}")
        await interaction.response.send_message(
            f"Registro de integridade salvo para a indicação #{premio_id}. Ajuste documentado: **{ajuste_percentual}%**. "
            "Isso não altera automaticamente o vencedor nem substitui a decisão da comissão.",
            ephemeral=True,
        )

    @app_commands.command(name="myx-hall-indicar", description="Indicar uma pessoa para o Hall of Fame da MYX.")
    async def hall_induct(self, interaction: discord.Interaction, nome: str, contribuicao: str,
                          temporada: str = "Legado MYX", jogador_id: int | None = None):
        if not await self.authorize(interaction):
            return
        nome, contribuicao, temporada = " ".join(nome.split()), " ".join(contribuicao.split()), " ".join(temporada.split())
        if not nome or len(nome) > 80 or not contribuicao or len(contribuicao) > 700 or not temporada or len(temporada) > 40:
            await interaction.response.send_message("Confira nome, contribuição (até 700 caracteres) e temporada.", ephemeral=True)
            return
        with db.transaction() as conn:
            if jogador_id is not None and not conn.execute(
                "SELECT 1 FROM players WHERE id=? AND guild_id=?", (jogador_id, interaction.guild_id)
            ).fetchone():
                await interaction.response.send_message("ID de jogador não encontrado.", ephemeral=True)
                return
            cur = conn.execute(
                """INSERT INTO hall_of_fame(guild_id,player_id,display_name,contribution,season,status,inducted_by)
                   VALUES(?,?,?,?,?,'inducted',?)""",
                (interaction.guild_id, jogador_id, nome, contribuicao, temporada, interaction.user.id),
            )
            db.audit(conn, interaction.guild_id, interaction.user.id, "hall_of_fame.inducted", "hall_of_fame",
                     cur.lastrowid, f"{nome};{temporada}")
        await interaction.response.send_message(
            f"🏛️ **{nome}** foi registrado no Hall of Fame da MYX · {temporada}.\n{contribuicao}",
            ephemeral=False,
        )

    @app_commands.command(name="myx-hall", description="Consultar o Hall of Fame da MYX.")
    async def hall_list(self, interaction: discord.Interaction):
        if not interaction.guild:
            await interaction.response.send_message("Use no servidor MYX.", ephemeral=True)
            return
        with db.connect() as conn:
            rows = conn.execute(
                """SELECT display_name,contribution,season,created_at FROM hall_of_fame
                   WHERE guild_id=? AND status='inducted' ORDER BY created_at DESC,id DESC LIMIT 20""",
                (interaction.guild_id,),
            ).fetchall()
        lines = ["🏛️ **MYX HALL OF FAME**"]
        lines.extend(f"**{r['display_name']}** · {r['season']}\n{r['contribution']}" for r in rows)
        await interaction.response.send_message("\n\n".join(lines)[:1950] if rows else "O Hall of Fame ainda está vazio.", ephemeral=False)


async def setup(bot: commands.Bot):
    await bot.add_cog(FRSAwards(bot))
