from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands
import frs_database as db
from frs_identity import is_management

RED = discord.Color.from_rgb(20, 184, 232)

class FederationPanelView(discord.ui.View):
    def __init__(self, cog):
        super().__init__(timeout=None)
        self.cog = cog

    @discord.ui.button(label='🇧🇷 Sobre a MYSTRIX | 🇺🇸 About MYSTRIX FC', emoji='🏛️', style=discord.ButtonStyle.primary, custom_id='frs:federation:about', row=0)
    async def about(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.cog.show_about(interaction)

    @discord.ui.button(label='🇧🇷 Dados oficiais | 🇺🇸 Official data', emoji='📊', style=discord.ButtonStyle.secondary, custom_id='frs:federation:stats', row=0)
    async def stats(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.cog.show_stats(interaction)

    @discord.ui.button(label='🇧🇷 Áreas | 🇺🇸 Departments', emoji='🗂️', style=discord.ButtonStyle.secondary, custom_id='frs:federation:departments', row=1)
    async def departments(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.cog.show_departments(interaction)

    @discord.ui.button(label='🇧🇷 Diretoria | 🇺🇸 Board', emoji='🔐', style=discord.ButtonStyle.danger, custom_id='frs:federation:board', row=1)
    async def board(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.cog.show_board(interaction)

class FRSFederationCenter(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        db.initialize()

    async def cog_load(self):
        self.bot.add_view(FederationPanelView(self))

    @app_commands.command(name='myx-clube-painel', description='Publicar o MYSTRIX CLUB HUB.')
    async def publish_panel(self, interaction: discord.Interaction):
        if not interaction.guild or not isinstance(interaction.user, discord.Member) or not is_management(interaction.user):
            await interaction.response.send_message('🇧🇷 Somente a Presidência e a Diretoria podem publicar este painel.\n🇺🇸 Only the President and Board can publish this panel.', ephemeral=True)
            return
        embed = discord.Embed(title='🏛️ MYSTRIX OFFICIAL FC · CLUB HUB', description='🇧🇷 **MYSTRIX OFFICIAL FC**\nO centro de informações do clube. Consulte os registros esportivos, acompanhe competições, equipes parceiras, comunicação e áreas de gestão.\n\n🇺🇸 **MYSTRIX OFFICIAL FC**\nThe official club hub. Explore sporting records, competitions, partner teams, communications and club departments.', color=RED)
        embed.add_field(name='🇧🇷 Áreas do clube', value='Elenco · Equipes parceiras · Competições · Disciplina · Comunicação · Premiações', inline=False)
        embed.add_field(name='🇺🇸 Club departments', value='Squad · Partner teams · Competitions · Discipline · Communications · Awards', inline=False)
        embed.set_footer(text='MYSTRIX OFFICIAL FC · CLUB HUB')
        message = await interaction.channel.send(embed=embed, view=FederationPanelView(self))
        try:
            await message.pin(reason='Painel permanente do MYSTRIX OFFICIAL FC')
        except (discord.Forbidden, discord.HTTPException):
            pass
        await interaction.response.send_message(f'✅ Central do MYSTRIX publicada. | MYSTRIX club hub published. ({message.jump_url})', ephemeral=True)

    async def show_about(self, interaction: discord.Interaction):
        embed = discord.Embed(title='🏛️ 🇧🇷 Sobre o MYSTRIX | 🇺🇸 About MYSTRIX FC', description='**🇧🇷 Português**\nO MYSTRIX OFFICIAL FC reúne neste espaço seus registros esportivos, informações do elenco e acessos de gestão do clube.\n\n**🇺🇸 English**\nMYSTRIX OFFICIAL FC brings together sporting records, squad information and club management access in this hub.', color=RED)
        embed.add_field(name='🇧🇷 Transparência', value='Cadastros, decisões e publicações são registrados nos sistemas correspondentes.', inline=False)
        embed.add_field(name='🇺🇸 Transparency', value='Registrations, decisions and publications are stored in their respective systems.', inline=False)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    async def show_stats(self, interaction: discord.Interaction):
        if not interaction.guild:
            await interaction.response.send_message('Use este painel no servidor do MYSTRIX OFFICIAL FC.', ephemeral=True)
            return
        queries = {
            'clubs': "SELECT COUNT(*) FROM clubs WHERE guild_id=? AND status='approved'",
            'players': "SELECT COUNT(*) FROM players WHERE guild_id=? AND status='active'",
            'competitions': 'SELECT COUNT(*) FROM competitions WHERE guild_id=?',
            'active_competitions': "SELECT COUNT(*) FROM competitions WHERE guild_id=? AND status='active'",
            'matches': "SELECT COUNT(*) FROM matches WHERE guild_id=? AND status='official'",
            'cases': 'SELECT COUNT(*) FROM disciplinary_cases WHERE guild_id=?',
            'press': "SELECT COUNT(*) FROM press_releases WHERE guild_id=? AND status='published'",
        }
        with db.connect() as conn:
            values = {key: int(conn.execute(sql, (interaction.guild_id,)).fetchone()[0]) for key, sql in queries.items()}
        embed = discord.Embed(title='📊 MYSTRIX · DADOS DO CLUBE', description='Indicadores calculados diretamente a partir dos registros atuais do MYSTRIX.\nMetrics calculated from the current MYSTRIX records.', color=RED)
        embed.add_field(name='🛡️ 🇧🇷 Clubes aprovados | 🇺🇸 Approved clubs', value=str(values['clubs']), inline=True)
        embed.add_field(name='👤 🇧🇷 Jogadores ativos | 🇺🇸 Active players', value=str(values['players']), inline=True)
        embed.add_field(name='🏆 🇧🇷 Competições | 🇺🇸 Competitions', value=str(values['competitions']), inline=True)
        embed.add_field(name='🟢 🇧🇷 Competições ativas | 🇺🇸 Active competitions', value=str(values['active_competitions']), inline=True)
        embed.add_field(name='⚽ 🇧🇷 Partidas oficiais | 🇺🇸 Official matches', value=str(values['matches']), inline=True)
        embed.add_field(name='⚖️ 🇧🇷 Processos STJD | 🇺🇸 Sports justice cases', value=str(values['cases']), inline=True)
        embed.add_field(name='📰 🇧🇷 Matérias publicadas | 🇺🇸 Published articles', value=str(values['press']), inline=True)
        embed.set_footer(text='MYSTRIX OFFICIAL FC · Dados atualizados a cada consulta')
        await interaction.response.send_message(embed=embed, ephemeral=True)

    async def show_departments(self, interaction: discord.Interaction):
        embed = discord.Embed(title='🗂️ MYSTRIX OFFICIAL FC · DEPARTAMENTOS', color=RED)
        items = [
            ('🛡️ Equipes parceiras | Partner teams', 'Cadastro e consulta de equipes parceiras autorizadas.\nRegister and browse approved partner teams.\n/myx-clubes-painel'),
            ('🏆 Competições | Competitions', 'Temporadas, grupos, calendário, resultados e campeões.\nSeasons, groups, fixtures, results and champions.\n/myx-competicoes-painel'),
            ('⚖️ Disciplina | Discipline', 'Relatos, análise de ocorrências, decisões e recursos internos.\nReports, reviews, decisions and internal appeals.\n/myx-stjd-painel'),
            ('📰 Comunicação | Communications', 'Envio, revisão e publicação de notícias do clube.\nSubmission, review and publication of club news.\n/myx-imprensa-painel'),
            ('🪪 Identidade esportiva | Player identity', 'Cadastro de atleta e consulta de perfil MYX.\nPlayer registration and MYX profile lookup.\n/myx-painel'),
        ]
        for name, value in items:
            embed.add_field(name=name, value=value, inline=False)
        await interaction.response.send_message(embed=embed, ephemeral=True)

    async def show_board(self, interaction: discord.Interaction):
        if not isinstance(interaction.user, discord.Member) or not is_management(interaction.user):
            await interaction.response.send_message('🔒 🇧🇷 Área exclusiva da Presidência e da Diretoria.\n🇺🇸 Restricted to the President and Board.', ephemeral=True)
            return
        embed = discord.Embed(title='🔐 MYSTRIX · ÁREA DA DIRETORIA', description='Use os painéis abaixo para administrar o elenco, equipes parceiras, competições e operações do MYSTRIX OFFICIAL FC.', color=RED)
        embed.add_field(name='🇧🇷 Painéis disponíveis', value='/myx-clubes-painel — equipes parceiras\n/myx-competicoes-painel — competições\n/myx-stjd-painel — disciplina\n/myx-imprensa-painel — comunicação', inline=False)
        embed.add_field(name='🇺🇸 Available panels', value='/myx-clubes-painel — partner teams\n/myx-competicoes-painel — competitions\n/myx-stjd-painel — discipline\n/myx-imprensa-painel — communications', inline=False)
        await interaction.response.send_message(embed=embed, ephemeral=True)

async def setup(bot: commands.Bot):
    await bot.add_cog(FRSFederationCenter(bot))
