from __future__ import annotations

import os
import io
import discord
from discord import app_commands
from discord.ext import commands

import frs_database as db
from frs_cards import render_card


def role_names(env_name: str, fallback: str) -> set[str]:
    return {x.strip().casefold() for x in os.getenv(env_name, fallback).split(",") if x.strip()}


MANAGEMENT_ROLES = role_names(
    "FRS_MANAGEMENT_ROLE_NAMES",
    "Presidente,Vice-presidente,Diretoria,Diretor Executivo,Diretor de Competições,Secretário-geral",
)
CLUB_ROLES = role_names(
    "FRS_CLUB_MANAGER_ROLE_NAMES",
    "Presidente do Clube,Gestor do Clube,Capitão",
)


def is_management(member: discord.Member) -> bool:
    return any(r.name.casefold() in MANAGEMENT_ROLES for r in member.roles)


def has_club_role(member: discord.Member) -> bool:
    return any(r.name.casefold() in CLUB_ROLES for r in member.roles)


class FRSLookupModal(discord.ui.Modal, title="Buscar jogador"):
    player_nick = discord.ui.TextInput(
        label="Nick do jogador",
        placeholder="Digite o nick do Roblox",
        min_length=3,
        max_length=60,
    )

    def __init__(self, cog: "FRSIdentity"):
        super().__init__()
        self.cog = cog

    async def on_submit(self, interaction: discord.Interaction):
        await self.cog.show_career_by_nick(interaction, str(self.player_nick).strip())


class FRSRegisterModal(discord.ui.Modal, title="Cadastro de jogador MYX"):
    roblox_nick = discord.ui.TextInput(
        label="Seu Nick do Roblox",
        placeholder="Digite seu nome de usuário do Roblox",
        min_length=3,
        max_length=60,
    )

    def __init__(self, cog: "FRSIdentity"):
        super().__init__()
        self.cog = cog

    async def on_submit(self, interaction: discord.Interaction):
        await self.cog.register_player(interaction, str(self.roblox_nick).strip())


class FRSMainPanel(discord.ui.View):
    def __init__(self, cog: "FRSIdentity"):
        super().__init__(timeout=None)
        self.cog = cog

    @discord.ui.button(label="Meu perfil", style=discord.ButtonStyle.primary, emoji="🪪", custom_id="frs:panel:profile")
    async def profile(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.cog.show_profile(interaction, None)

    @discord.ui.button(label="Meu time", style=discord.ButtonStyle.secondary, emoji="🛡️", custom_id="frs:panel:clubs")
    async def clubs(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.cog.show_clubs(interaction)

    @discord.ui.button(label="Buscar jogador", style=discord.ButtonStyle.secondary, emoji="🔎", custom_id="frs:panel:lookup")
    async def lookup(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(FRSLookupModal(self.cog))

    @discord.ui.button(label="Cadastrar meu Nick", style=discord.ButtonStyle.success, emoji="🎮", custom_id="frs:panel:register", row=1)
    async def register(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(FRSRegisterModal(self.cog))

    @discord.ui.button(label="Como usar", style=discord.ButtonStyle.secondary, emoji="❔", custom_id="frs:panel:help", row=1)
    async def help(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = discord.Embed(
            title="📘 COMO USAR A CENTRAL MYX",
            description="Você não precisa decorar comandos nem procurar IDs. Use os botões para acessar o time e os jogadores.",
            color=discord.Color.from_rgb(20, 184, 232),
        )
        embed.add_field(
            name="🎮 1. Cadastrar jogador",
            value="Clique em **Cadastrar meu Nick** e informe seu nome de usuário do Roblox. Seu Discord ficará vinculado ao cadastro.",
            inline=False,
        )
        embed.add_field(
            name="🪪 2. Ver meu perfil",
            value="Clique em **Meu perfil** para consultar seu registro. Se ainda não estiver cadastrado, use o botão de cadastro.",
            inline=False,
        )
        embed.add_field(
            name="🛡️ 3. Meu time",
            value="Use **Meu time** para consultar o elenco oficial do MYSTRIX OFFICIAL FC.",
            inline=False,
        )
        embed.add_field(
            name="🔐 4. Acesso",
            value="Jogadores podem consultar o elenco, ver perfis e enviar o próprio cadastro. Alterações no elenco e configurações ficam restritas à Diretoria.",
            inline=False,
        )
        embed.set_footer(text="MYX · MYSTRIX OFFICIAL FC")
        await interaction.response.send_message(embed=embed, ephemeral=True)

class FRSIdentity(commands.Cog):
    """MYX ID, cadastro básico de jogadores e diretório do clube."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        db.initialize()

    async def cog_load(self):
        self.bot.add_view(FRSMainPanel(self))

    async def _club_access(self, interaction: discord.Interaction, club_id: int) -> bool:
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            await interaction.response.send_message("Use no servidor MYX.", ephemeral=True)
            return False
        if is_management(interaction.user):
            return True
        if not has_club_role(interaction.user):
            await interaction.response.send_message("Apenas representantes autorizados de clubes podem fazer isso.", ephemeral=True)
            return False
        with db.connect() as conn:
            linked = conn.execute(
                """SELECT 1 FROM players WHERE guild_id=? AND club_id=? AND discord_id=? AND status='active' LIMIT 1""",
                (interaction.guild_id, club_id, interaction.user.id),
            ).fetchone()
        if not linked:
            await interaction.response.send_message("Seu Discord precisa estar vinculado a um jogador ativo desse clube para representá-lo.", ephemeral=True)
            return False
        return True

    async def register_player(self, interaction: discord.Interaction, player_nick: str):
        if not interaction.guild:
            await interaction.response.send_message("Faça seu cadastro dentro do servidor MYX.", ephemeral=True)
            return
        player_nick = " ".join(player_nick.split()).strip()
        if len(player_nick) < 3 or len(player_nick) > 60:
            await interaction.response.send_message("O Nick precisa ter entre 3 e 60 caracteres.", ephemeral=True)
            return
        with db.transaction() as conn:
            existing_discord = conn.execute(
                "SELECT id,player_name,status FROM players WHERE guild_id=? AND discord_id=? AND status IN ('active','pending') LIMIT 1",
                (interaction.guild_id, interaction.user.id),
            ).fetchone()
            if existing_discord:
                await interaction.response.send_message(
                    f"Seu Discord já possui um cadastro ativo ou aguardando aprovação: **{existing_discord['player_name']}**. Se precisar corrigir, procure a Diretoria.",
                    ephemeral=True,
                )
                return
            existing_nick = conn.execute(
                "SELECT id FROM players WHERE guild_id=? AND player_name=? COLLATE NOCASE AND status IN ('active','pending') LIMIT 1",
                (interaction.guild_id, player_nick),
            ).fetchone()
            if existing_nick:
                await interaction.response.send_message(
                    "Esse Nick já possui cadastro ativo ou aguardando aprovação. Peça à Diretoria para conferir; não crie outro pedido.",
                    ephemeral=True,
                )
                return
            cur = conn.execute(
                """INSERT INTO players(guild_id,club_id,discord_id,player_name,position,status)
                   VALUES(?,NULL,?,?, 'Não informada','pending')""",
                (interaction.guild_id, interaction.user.id, player_nick),
            )
            db.audit(conn, interaction.guild_id, interaction.user.id, "player.self_registered", "player", cur.lastrowid, player_nick)
        await interaction.response.send_message(
            f"✅ Solicitação enviada à Diretoria!\n**Nick Roblox:** {discord.utils.escape_markdown(player_nick)}\nSeu cadastro está aguardando aprovação. Depois de aprovado, seu perfil e sua carreira ficarão disponíveis no painel.",
            ephemeral=True,
        )

    async def show_career_by_nick(self, interaction: discord.Interaction, player_nick: str):
        if not interaction.guild:
            await interaction.response.send_message("Use no servidor MYX.", ephemeral=True)
            return
        player_nick = " ".join(player_nick.split()).strip()
        if not player_nick:
            await interaction.response.send_message("Digite o Nick para buscar o cadastro.", ephemeral=True)
            return
        with db.connect() as conn:
            rows = conn.execute(
                """SELECT id FROM players
                   WHERE guild_id=? AND player_name=? COLLATE NOCASE
                   ORDER BY CASE WHEN status='active' THEN 0 ELSE 1 END, id DESC""",
                (interaction.guild_id, player_nick),
            ).fetchall()
        if not rows:
            await interaction.response.send_message(
                f"Não encontrei **{discord.utils.escape_markdown(player_nick)}** no cadastro da MYX.",
                ephemeral=True,
            )
            return
        if len(rows) > 1:
            await interaction.response.send_message(
                "Encontrei cadastros duplicados com esse Nick. Peça à Diretoria para revisar o registro.",
                ephemeral=True,
            )
            return
        await self.show_profile(interaction, int(rows[0]["id"]))

    async def show_profile(self, interaction: discord.Interaction, frs_id: int | None):
        if not interaction.guild:
            await interaction.response.send_message("Use no servidor MYX.", ephemeral=True)
            return
        with db.connect() as conn:
            if frs_id is None:
                player = conn.execute(
                    """SELECT p.*,c.name AS club_name,c.short_name FROM players p
                       LEFT JOIN clubs c ON c.id=p.club_id
                       WHERE p.guild_id=? AND p.discord_id=? AND p.status='active' ORDER BY p.id LIMIT 1""",
                    (interaction.guild_id, interaction.user.id),
                ).fetchone()
            else:
                player = conn.execute(
                    """SELECT p.*,c.name AS club_name,c.short_name FROM players p
                       LEFT JOIN clubs c ON c.id=p.club_id
                       WHERE p.guild_id=? AND p.id=?""",
                    (interaction.guild_id, frs_id),
                ).fetchone()
            if not player:
                await interaction.response.send_message(
                    "Não encontrei um cadastro ativo vinculado ao seu Discord. Se precisar, peça à Diretoria para revisar.",
                    ephemeral=True,
                )
                return
        status_label = "Ativo" if player["status"] == "active" else str(player["status"]).replace("_", " ").title()
        card_bytes = await render_card(
            player["player_name"],
            f"{player['position']} · {player['club_name'] or 'Sem clube vinculado'}",
            photo_url=player["photo_url"],
            metrics=[],
            details=[
                ("Situação", status_label),
                ("Clube", player["club_name"] or "Aguardando vínculo"),
                ("Nick cadastrado", player["player_name"]),
            ],
            footer="MYSTRIX OFFICIAL FC · PERFIL",
        )
        await interaction.response.send_message(
            file=discord.File(io.BytesIO(card_bytes), filename=f"myx-perfil-{player['id']}.png"),
            ephemeral=True,
        )

    async def show_clubs(self, interaction: discord.Interaction):
        if not interaction.guild:
            await interaction.response.send_message("Use no servidor MYX.", ephemeral=True)
            return
        with db.connect() as conn:
            rows = conn.execute(
                """SELECT id,name,short_name,division,image_url FROM clubs
                   WHERE guild_id=? AND status='approved' ORDER BY name""",
                (interaction.guild_id,),
            ).fetchall()
            preferred = [row for row in rows if "mystrix" in row["name"].casefold() or "myx" in row["short_name"].casefold()]
            club = preferred[0] if len(preferred) == 1 else (rows[0] if len(rows) == 1 else None)
            if club:
                players = conn.execute(
                    """SELECT player_name,position FROM players
                       WHERE guild_id=? AND club_id=? AND status='active'
                       ORDER BY player_name LIMIT 40""",
                    (interaction.guild_id, club["id"]),
                ).fetchall()
        if not club:
            await interaction.response.send_message(
                "Não consegui identificar um único cadastro do MYSTRIX OFFICIAL FC. A Diretoria precisa revisar o cadastro do time; ninguém precisa procurar IDs.",
                ephemeral=True,
            )
            return
        embed = discord.Embed(
            title="🛡️ MYSTRIX OFFICIAL FC · NOSSO TIME",
            description=f"**{club['name']}** · {club['short_name']}\n{club['division']}",
            color=discord.Color.from_rgb(20, 184, 232),
        )
        if club["image_url"]:
            embed.set_thumbnail(url=club["image_url"])
        roster = "\n".join(
            f"• **{row['player_name']}** — {row['position']}" for row in players
        ) or "Nenhum jogador ativo cadastrado ainda."
        embed.add_field(name=f"⚽ ELENCO ({len(players)})", value=roster[:1024], inline=False)
        embed.set_footer(text="MYSTRIX OFFICIAL FC · BUILT ON DISCIPLINE")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="myx-painel", description="Publicar o painel interativo oficial da MYX.")
    async def publish_panel(self, interaction: discord.Interaction):
        if not interaction.guild or not isinstance(interaction.user, discord.Member) or not is_management(interaction.user):
            await interaction.response.send_message("Apenas a Presidência e a Diretoria podem publicar o painel oficial.", ephemeral=True)
            return
        embed = discord.Embed(
            title="🔵 MYSTRIX OFFICIAL FC · CENTRAL DO JOGADOR",
            description=(
                "Bem-vindo ao MYSTRIX OFFICIAL FC. Esta é a central do nosso time.\n\n"
                "🎮 **Cadastrar meu Nick** — registre seu usuário do Roblox\n"
                "🪪 **Meu perfil** — consulte seu cadastro\n"
                "🛡️ **Meu time** — consulte o elenco oficial\n"
                "🔎 **Buscar jogador** — encontre alguém pelo Nick\n"
                "❔ **Como usar** — veja as instruções do painel"
            ),
            color=discord.Color.from_rgb(20, 184, 232),
        )
        embed.set_footer(text="MYSTRIX OFFICIAL FC · MYX")
        await interaction.response.send_message("Painel publicado.", ephemeral=True)
        panel_message = await interaction.channel.send(embed=embed, view=FRSMainPanel(self))
        try:
            await panel_message.pin(reason="Painel permanente da Central MYX")
        except (discord.Forbidden, discord.HTTPException):
            pass


async def setup(bot: commands.Bot):
    await bot.add_cog(FRSIdentity(bot))
