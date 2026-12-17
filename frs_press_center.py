from __future__ import annotations

import os
import re
import sqlite3
from urllib.parse import urlparse

import discord
from discord import app_commands
from discord.ext import commands

import frs_database as db
from frs_identity import MANAGEMENT_ROLES, is_management

RED = discord.Color.from_rgb(20, 184, 232)
MAX_BODY = 1800


def _clean(value: str) -> str:
    return " ".join(value.split()).strip()


def _valid_https_url(value: str) -> bool:
    if not value:
        return True
    try:
        parsed = urlparse(value)
        return parsed.scheme == "https" and bool(parsed.netloc)
    except ValueError:
        return False


def _slug(value: str) -> str:
    value = re.sub(r"[^a-zA-Z0-9]+", "-", value.casefold()).strip("-")
    return value[:35] or "materia"


class PressReleaseModal(discord.ui.Modal, title="Enviar matéria para a MYX"):
    title_input = discord.ui.TextInput(
        label="Título da matéria", placeholder="Ex.: MYX anuncia calendário da temporada",
        min_length=5, max_length=100,
    )
    category_input = discord.ui.TextInput(
        label="Categoria", placeholder="Notícia, comunicado, mercado, competição...",
        min_length=3, max_length=35,
    )
    body_input = discord.ui.TextInput(
        label="Texto da matéria", style=discord.TextStyle.paragraph,
        placeholder="Escreva a matéria com as informações principais.",
        min_length=30, max_length=MAX_BODY,
    )
    source_input = discord.ui.TextInput(
        label="Link da fonte (opcional)", required=False, max_length=300,
        placeholder="https://...",
    )
    image_input = discord.ui.TextInput(
        label="Imagem HTTPS (opcional)", required=False, max_length=300,
        placeholder="https://...",
    )

    def __init__(self, cog: "FRSPressCenter"):
        super().__init__()
        self.cog = cog

    async def on_submit(self, interaction: discord.Interaction):
        await self.cog.submit_release(
            interaction,
            str(self.title_input), str(self.category_input),
            str(self.body_input), str(self.source_input), str(self.image_input),
        )


class PressPanelView(discord.ui.View):
    def __init__(self, cog: "FRSPressCenter"):
        super().__init__(timeout=None)
        self.cog = cog

    @discord.ui.button(label="Enviar matéria", emoji="📝", style=discord.ButtonStyle.success, custom_id="frs:press:submit")
    async def submit(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.send_modal(PressReleaseModal(self.cog))

    @discord.ui.button(label="Últimas publicações", emoji="📰", style=discord.ButtonStyle.primary, custom_id="frs:press:latest")
    async def latest(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self.cog.show_latest(interaction)

    @discord.ui.button(label="Como funciona", emoji="❔", style=discord.ButtonStyle.secondary, custom_id="frs:press:help")
    async def help(self, interaction: discord.Interaction, button: discord.ui.Button):
        embed = discord.Embed(
            title="Como funciona a Central de Comunicação",
            description=(
                "1. Clique em **Enviar matéria** e preencha os campos.\n"
                "2. O MYSTRIX OFFICIAL FC abre um ticket privado para revisão.\n"
                "3. A Diretoria pode aprovar ou rejeitar a matéria.\n"
                "4. Matérias aprovadas são publicadas no canal oficial configurado."
            ),
            color=RED,
        )
        embed.set_footer(text="MYSTRIX OFFICIAL FC · Central de Comunicação")
        await interaction.response.send_message(embed=embed, ephemeral=True)


class PressDecisionView(discord.ui.View):
    def __init__(self, cog: "FRSPressCenter", release_id: int):
        super().__init__(timeout=None)
        self.cog = cog
        self.release_id = release_id
        approve = discord.ui.Button(
            label="Aprovar e publicar", emoji="✅", style=discord.ButtonStyle.success,
            custom_id=f"frs:press:approve:{release_id}",
        )
        reject = discord.ui.Button(
            label="Rejeitar", emoji="❌", style=discord.ButtonStyle.danger,
            custom_id=f"frs:press:reject:{release_id}",
        )
        approve.callback = self.approve
        reject.callback = self.reject
        self.add_item(approve)
        self.add_item(reject)

    async def approve(self, interaction: discord.Interaction):
        await self.cog.review_release(interaction, self.release_id, True)

    async def reject(self, interaction: discord.Interaction):
        await self.cog.review_release(interaction, self.release_id, False)


class FRSPressCenter(commands.Cog):
    """Editorial submission, director review and official press publication."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        db.initialize()

    async def cog_load(self):
        self.bot.add_view(PressPanelView(self))
        with db.connect() as conn:
            rows = conn.execute(
                "SELECT id FROM press_releases WHERE status='pending'"
            ).fetchall()
        for row in rows:
            self.bot.add_view(PressDecisionView(self, int(row["id"])))

    @app_commands.command(name="myx-imprensa-painel", description="Publicar o painel da Central de Comunicação.")
    async def publish_panel(self, interaction: discord.Interaction):
        if not interaction.guild or not isinstance(interaction.user, discord.Member) or not is_management(interaction.user):
            await interaction.response.send_message("Acesso restrito à Diretoria.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True, thinking=True)
        embed = discord.Embed(
            title="📰 MYSTRIX OFFICIAL FC · CENTRAL DE COMUNICAÇÃO",
            description=(
                "O espaço oficial de notícias, comunicados e cobertura da MYSTRIX OFFICIAL FC.\n\n"
                "Envie uma matéria pelo botão abaixo. Toda submissão passa por revisão antes de aparecer "
                "nos canais oficiais da MYX."
            ),
            color=RED,
        )
        embed.add_field(name="📝 Envio editorial", value="Envie notícias, comunicados, anúncios de competição e mercado.", inline=True)
        embed.add_field(name="🔎 Revisão", value="A Diretoria analisa cada matéria em um ticket privado.", inline=True)
        embed.add_field(name="📢 Publicação", value="Somente matérias aprovadas são publicadas no canal configurado.", inline=True)
        embed.set_footer(text="MYSTRIX OFFICIAL FC · Comunicação oficial do clube MYSTRIX")
        message = await interaction.channel.send(embed=embed, view=PressPanelView(self))
        try:
            await message.pin(reason="Painel permanente da Central de Comunicação MYX")
        except (discord.Forbidden, discord.HTTPException):
            pass
        await interaction.followup.send(f"Painel publicado em {message.channel.mention}.", ephemeral=True)

    @app_commands.command(name="myx-imprensa-configurar", description="Definir o canal de publicação oficial da imprensa.")
    @app_commands.describe(canal="Canal onde as matérias aprovadas serão publicadas.")
    async def configure_channel(self, interaction: discord.Interaction, canal: discord.TextChannel):
        if not interaction.guild or not isinstance(interaction.user, discord.Member) or not is_management(interaction.user):
            await interaction.response.send_message("Acesso restrito à Diretoria.", ephemeral=True)
            return
        with db.transaction() as conn:
            conn.execute(
                """INSERT INTO press_settings(guild_id,channel_id,updated_by)
                   VALUES(?,?,?) ON CONFLICT(guild_id) DO UPDATE SET
                   channel_id=excluded.channel_id,updated_by=excluded.updated_by,
                   updated_at=CURRENT_TIMESTAMP""",
                (interaction.guild_id, canal.id, interaction.user.id),
            )
            db.audit(conn, interaction.guild_id, interaction.user.id,
                     "press.channel_configured", "channel", canal.id)
        await interaction.response.send_message(
            f"Canal oficial da imprensa definido: {canal.mention}.", ephemeral=True
        )

    async def _publication_channel(self, guild: discord.Guild):
        with db.connect() as conn:
            row = conn.execute(
                "SELECT channel_id FROM press_settings WHERE guild_id=?",
                (guild.id,),
            ).fetchone()
        if not row:
            return None
        channel = guild.get_channel(int(row["channel_id"]))
        return channel if isinstance(channel, discord.TextChannel) else None

    async def submit_release(self, interaction: discord.Interaction, title: str,
                             category: str, body: str, source: str, image: str):
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            await interaction.response.send_message("Envie matérias dentro do servidor oficial da MYX.", ephemeral=True)
            return
        title, category = _clean(title), _clean(category)
        body = body.strip()
        source, image = source.strip(), image.strip()
        if len(title) < 5 or len(category) < 3 or len(body) < 30 or len(body) > MAX_BODY:
            await interaction.response.send_message("Confira o título, a categoria e o texto da matéria.", ephemeral=True)
            return
        if not _valid_https_url(source) or not _valid_https_url(image):
            await interaction.response.send_message("Os links opcionais precisam começar com https://.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True, thinking=True)
        with db.transaction() as conn:
            cur = conn.execute(
                """INSERT INTO press_releases
                   (guild_id,author_id,title,category,body,source_url,image_url,status)
                   VALUES(?,?,?,?,?,?,?,'pending')""",
                (interaction.guild_id, interaction.user.id, title, category, body, source, image),
            )
            release_id = int(cur.lastrowid)

        guild = interaction.guild
        management_roles = [
            role for role in guild.roles
            if role.name.casefold() in MANAGEMENT_ROLES
        ]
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
        for role in management_roles:
            overwrites[role] = discord.PermissionOverwrite(
                view_channel=True, send_messages=True, read_message_history=True,
                manage_messages=True,
            )

        try:
            channel = await guild.create_text_channel(
                name=f"imprensa-{release_id}-{_slug(title)}"[:95],
                overwrites=overwrites,
                topic=f"MYX press release #{release_id} · author={interaction.user.id}",
                reason=f"Revisão de matéria MYX #{release_id}",
            )
            with db.transaction() as conn:
                conn.execute(
                    "UPDATE press_releases SET review_channel_id=? WHERE id=?",
                    (channel.id, release_id),
                )
                db.audit(conn, interaction.guild_id, interaction.user.id,
                         "press.submitted", "press_release", release_id, title)
        except (discord.Forbidden, discord.HTTPException):
            with db.transaction() as conn:
                conn.execute("DELETE FROM press_releases WHERE id=?", (release_id,))
            await interaction.followup.send(
                "Não consegui abrir o ticket. A equipe precisa conferir a permissão **Gerenciar canais** do bot.",
                ephemeral=True,
            )
            return

        embed = self._release_embed(release_id, title, category, body, interaction.user.id, source, image)
        mentions = " ".join(role.mention for role in management_roles)
        notice = f"{mentions} Nova matéria aguardando revisão." if mentions else (
            "⚠️ Não encontrei cargos da Diretoria. Confira FRS_MANAGEMENT_ROLE_NAMES."
        )
        await channel.send(
            content=notice, embed=embed, view=PressDecisionView(self, release_id),
            allowed_mentions=discord.AllowedMentions(roles=True, users=False, everyone=False),
        )
        await interaction.followup.send(
            f"✅ Matéria enviada para revisão. Seu ticket privado: {channel.mention}.", ephemeral=True
        )

    @staticmethod
    def _release_embed(release_id: int, title: str, category: str, body: str,
                       author_id: int, source: str = "", image: str = "") -> discord.Embed:
        embed = discord.Embed(
            title=title[:256], description=body[:4096], color=RED,
        )
        embed.add_field(name="Categoria", value=category[:100], inline=True)
        embed.add_field(name="Protocolo", value=f"MYX-IMP-{release_id:05d}", inline=True)
        embed.add_field(name="Enviado por", value=f"<@{author_id}>", inline=True)
        if source:
            embed.add_field(name="Fonte", value=f"[Acessar fonte]({source})", inline=False)
        if image:
            embed.set_image(url=image)
        embed.set_footer(text="MYSTRIX OFFICIAL FC · Central de Comunicação")
        return embed

    async def review_release(self, interaction: discord.Interaction, release_id: int, approve: bool):
        if not interaction.guild or not isinstance(interaction.user, discord.Member) or not is_management(interaction.user):
            await interaction.response.send_message("Você não é da Diretoria, aguarde um instante.", ephemeral=True)
            return
        with db.connect() as conn:
            row = conn.execute(
                "SELECT * FROM press_releases WHERE id=? AND guild_id=?",
                (release_id, interaction.guild_id),
            ).fetchone()
        if not row or row["status"] != "pending":
            await interaction.response.send_message("Esta matéria já foi analisada ou não existe.", ephemeral=True)
            return

        if approve:
            publication_channel = await self._publication_channel(interaction.guild)
            if publication_channel is None:
                await interaction.response.send_message(
                    "Canal oficial não configurado ou indisponível. Use /myx-imprensa-configurar antes de aprovar.",
                    ephemeral=True,
                )
                return
            if not publication_channel.permissions_for(interaction.guild.me).send_messages:
                await interaction.response.send_message(
                    "O bot não tem permissão para enviar mensagens no canal oficial.", ephemeral=True
                )
                return
            try:
                published = await publication_channel.send(
                    embed=self._release_embed(
                        release_id, row["title"], row["category"], row["body"],
                        row["author_id"], row["source_url"], row["image_url"],
                    ),
                    allowed_mentions=discord.AllowedMentions.none(),
                )
            except (discord.Forbidden, discord.HTTPException):
                await interaction.response.send_message("Não consegui publicar no canal configurado.", ephemeral=True)
                return
            status = "published"
            result = f"✅ Matéria aprovada e publicada em {publication_channel.mention}: {published.jump_url}"
            published_channel_id, published_message_id = publication_channel.id, published.id
        else:
            status = "rejected"
            result = "❌ Matéria rejeitada pela Diretoria. Ela não foi publicada."
            published_channel_id = published_message_id = None

        with db.transaction() as conn:
            cur = conn.execute(
                """UPDATE press_releases SET status=?,reviewed_by=?,reviewed_at=CURRENT_TIMESTAMP,
                   published_channel_id=?,published_message_id=?
                   WHERE id=? AND guild_id=? AND status='pending'""",
                (status, interaction.user.id, published_channel_id, published_message_id,
                 release_id, interaction.guild_id),
            )
            if cur.rowcount != 1:
                await interaction.response.send_message(
                    "Outro diretor já analisou esta matéria. Confira o registro antes de agir novamente.",
                    ephemeral=True,
                )
                return
            db.audit(conn, interaction.guild_id, interaction.user.id,
                     f"press.{status}", "press_release", release_id, row["title"])

        await interaction.response.edit_message(
            content=f"Análise concluída por {interaction.user.mention}.\n{result}",
            embed=discord.Embed(title="MYX · Resultado editorial", description=result, color=RED),
            view=None,
        )
        review_channel = interaction.guild.get_channel(row["review_channel_id"]) if row["review_channel_id"] else interaction.channel
        if review_channel:
            try:
                await review_channel.send(result)
                await review_channel.edit(
                    name=f"imprensa-{status}-{release_id}"[:95],
                    reason=f"Revisão editorial MYX #{release_id} finalizada",
                )
            except (discord.Forbidden, discord.HTTPException):
                pass

    async def show_latest(self, interaction: discord.Interaction):
        if not interaction.guild:
            await interaction.response.send_message("Use este painel dentro do servidor MYX.", ephemeral=True)
            return
        with db.connect() as conn:
            rows = conn.execute(
                """SELECT id,title,category,author_id,created_at,published_channel_id,published_message_id
                   FROM press_releases WHERE guild_id=? AND status='published'
                   ORDER BY reviewed_at DESC,id DESC LIMIT 8""",
                (interaction.guild_id,),
            ).fetchall()
        embed = discord.Embed(title="📰 Últimas publicações da MYX", color=RED)
        if not rows:
            embed.description = "Ainda não há matérias publicadas."
        else:
            lines = []
            for row in rows:
                channel = interaction.guild.get_channel(row["published_channel_id"]) if row["published_channel_id"] else None
                message_link = (
                    f"https://discord.com/channels/{interaction.guild_id}/{row['published_channel_id']}/{row['published_message_id']}"
                    if row["published_channel_id"] and row["published_message_id"] else ""
                )
                title = discord.utils.escape_markdown(row["title"])
                lines.append(
                    f"**[{title}]({message_link})** · {row['category']}" if message_link
                    else f"**{title}** · {row['category']}"
                )
        if rows:
            embed.description = "\n".join(lines)
        embed.set_footer(text="MYSTRIX OFFICIAL FC · Arquivo de publicações")
        await interaction.response.send_message(embed=embed, ephemeral=True)


async def setup(bot: commands.Bot):
    await bot.add_cog(FRSPressCenter(bot))
