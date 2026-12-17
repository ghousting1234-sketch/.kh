from __future__ import annotations
import os, sqlite3, logging, io
from urllib.parse import urlsplit
import discord
from discord import app_commands
from discord.ext import commands
import frs_database as db
from frs_cards import render_card

log = logging.getLogger("frs.core")
ROLES = {x.strip().casefold() for x in os.getenv("FRS_MANAGEMENT_ROLE_NAMES", "Presidente,Vice-presidente,Diretoria,Diretor Executivo,Diretor de Competições,Secretário-geral").split(",") if x.strip()}

def manager(member):
    return any(r.name.casefold() in ROLES for r in member.roles)

def clean(value):
    return " ".join(value.strip().split())

def valid_image_url(value: str) -> bool:
    try:
        parsed = urlsplit(value.strip())
        return (
            parsed.scheme == "https"
            and bool(parsed.netloc)
            and not parsed.username
            and not parsed.password
            and len(value) <= 500
        )
    except ValueError:
        return False

class FRSCore(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        db.initialize()

    async def authorize(self, interaction):
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            await interaction.response.send_message("Use este comando no servidor MYX.", ephemeral=True)
            return False
        if not manager(interaction.user):
            await interaction.response.send_message("Acesso restrito à Presidência e à Diretoria autorizada.", ephemeral=True)
            return False
        return True

    @app_commands.command(name="myx-clube-adicionar", description="Cadastrar clube pendente de aprovação.")
    async def club_add(self, interaction: discord.Interaction, nome: str, sigla: str, divisao: str = "Segunda Divisão"):
        if not await self.authorize(interaction): return
        nome, sigla, divisao = clean(nome), clean(sigla).upper(), clean(divisao)
        if not nome or len(nome)>60 or not sigla or len(sigla)>8 or divisao not in {"Primeira Divisão","Segunda Divisão"}:
            await interaction.response.send_message("Dados inválidos. Confira nome, sigla e divisão.", ephemeral=True); return
        try:
            with db.transaction() as c:
                n=c.execute("SELECT COUNT(*) FROM clubs WHERE guild_id=? AND division=? AND status='approved'",(interaction.guild_id,divisao)).fetchone()[0]
                if n>=12:
                    await interaction.response.send_message("Essa divisão já possui 12 clubes aprovados.",ephemeral=True); return
                cur=c.execute("INSERT INTO clubs(guild_id,name,short_name,division) VALUES(?,?,?,?)",(interaction.guild_id,nome,sigla,divisao))
                db.audit(c,interaction.guild_id,interaction.user.id,"club.created","club",cur.lastrowid,nome)
            await interaction.response.send_message(f"Clube {nome} cadastrado como pendente. ID: {cur.lastrowid}.",ephemeral=True)
        except sqlite3.IntegrityError:
            await interaction.response.send_message("Nome ou sigla já cadastrado.",ephemeral=True)

    @app_commands.command(name="myx-clube-aprovar", description="Aprovar clube cadastrado.")
    async def club_approve(self, interaction: discord.Interaction, clube_id: int):
        if not await self.authorize(interaction): return
        with db.transaction() as c:
            r=c.execute("SELECT * FROM clubs WHERE id=? AND guild_id=?",(clube_id,interaction.guild_id)).fetchone()
            if not r:
                await interaction.response.send_message("Clube não encontrado.",ephemeral=True); return
            n=c.execute("SELECT COUNT(*) FROM clubs WHERE guild_id=? AND division=? AND status='approved'",(interaction.guild_id,r["division"])).fetchone()[0]
            if r["status"]!="approved" and n>=12:
                await interaction.response.send_message("Limite de 12 clubes nessa divisão atingido.",ephemeral=True); return
            c.execute("UPDATE clubs SET status='approved' WHERE id=?",(clube_id,))
            db.audit(c,interaction.guild_id,interaction.user.id,"club.approved","club",clube_id,r["name"])
        await interaction.response.send_message(f"{r['name']} aprovado.",ephemeral=True)

    @app_commands.command(name="myx-clubes", description="Listar clubes da federação.")
    async def clubs(self, interaction: discord.Interaction):
        if not interaction.guild:
            await interaction.response.send_message("Use no servidor MYX.",ephemeral=True); return
        with db.connect() as c:
            rows=c.execute("SELECT id,name,short_name,division,status FROM clubs WHERE guild_id=? ORDER BY division,name",(interaction.guild_id,)).fetchall()
        msg="\n".join(f"#{r['id']} {r['name']} ({r['short_name']}) · {r['division']} · {r['status']}" for r in rows[:35])
        await interaction.response.send_message(msg or "Nenhum clube cadastrado.",ephemeral=True)

    @app_commands.command(name="myx-jogador-adicionar", description="Adicionar ou aprovar jogador no elenco do MYSTRIX.")
    async def player_add(self, interaction: discord.Interaction, nome: str, clube_id: int, posicao: str = "Não informada", usuario: discord.Member | None = None):
        if not await self.authorize(interaction): return
        nome,posicao=clean(nome),clean(posicao)
        if not nome or len(nome)>60 or len(posicao)>30:
            await interaction.response.send_message("Nome ou posição inválidos.",ephemeral=True); return
        with db.transaction() as c:
            club=c.execute("SELECT id,name FROM clubs WHERE id=? AND guild_id=? AND status='approved'",(clube_id,interaction.guild_id)).fetchone()
            if not club:
                await interaction.response.send_message("Time não encontrado ou não aprovado.",ephemeral=True); return
            existing=c.execute(
                "SELECT id,discord_id FROM players WHERE guild_id=? AND player_name=? COLLATE NOCASE AND status='pending' ORDER BY id LIMIT 1",
                (interaction.guild_id,nome),
            ).fetchone()
            if existing:
                linked_discord = usuario.id if usuario else existing["discord_id"]
                player_id = int(existing["id"])
                c.execute(
                    "UPDATE players SET club_id=?,discord_id=?,position=?,status='active' WHERE id=? AND guild_id=?",
                    (clube_id,linked_discord,posicao,player_id,interaction.guild_id),
                )
                action = "player.approved"
            else:
                active=c.execute(
                    "SELECT 1 FROM players WHERE guild_id=? AND player_name=? COLLATE NOCASE AND status='active' LIMIT 1",
                    (interaction.guild_id,nome),
                ).fetchone()
                if active:
                    await interaction.response.send_message(f"{nome} já está no elenco ativo.",ephemeral=True)
                    return
                cur=c.execute(
                    "INSERT INTO players(guild_id,club_id,discord_id,player_name,position) VALUES(?,?,?,?,?)",
                    (interaction.guild_id,clube_id,usuario.id if usuario else None,nome,posicao),
                )
                player_id = int(cur.lastrowid)
                action = "player.created"
            db.audit(c,interaction.guild_id,interaction.user.id,action,"player",player_id,nome)
        await interaction.response.send_message(f"⚽ {nome} agora faz parte do elenco de {club['name']}.",ephemeral=True)

    @app_commands.command(name="myx-clube-imagem", description="Definir ou atualizar o escudo/imagem de um clube.")
    @app_commands.describe(clube_id="ID do clube", url="Link HTTPS direto da imagem do clube")
    async def club_image(self, interaction: discord.Interaction, clube_id: int, url: str):
        if not await self.authorize(interaction): return
        url = url.strip()
        if not valid_image_url(url):
            await interaction.response.send_message("Envie um link HTTPS válido da imagem (máximo de 500 caracteres).", ephemeral=True); return
        with db.transaction() as c:
            club = c.execute("SELECT name FROM clubs WHERE id=? AND guild_id=?", (clube_id, interaction.guild_id)).fetchone()
            if not club:
                await interaction.response.send_message("Clube não encontrado.", ephemeral=True); return
            c.execute("UPDATE clubs SET image_url=? WHERE id=? AND guild_id=?", (url, clube_id, interaction.guild_id))
            db.audit(c, interaction.guild_id, interaction.user.id, "club.image_updated", "club", clube_id)
        await interaction.response.send_message(f"Imagem do clube **{club['name']}** atualizada.", ephemeral=True)

    @app_commands.command(name="myx-jogador-foto", description="Definir ou atualizar a foto de um jogador.")
    @app_commands.describe(jogador_id="ID do jogador", url="Link HTTPS direto da foto")
    async def player_photo(self, interaction: discord.Interaction, jogador_id: int, url: str):
        if not await self.authorize(interaction): return
        url = url.strip()
        if not valid_image_url(url):
            await interaction.response.send_message("Envie um link HTTPS válido da foto (máximo de 500 caracteres).", ephemeral=True); return
        with db.transaction() as c:
            player = c.execute("SELECT player_name FROM players WHERE id=? AND guild_id=?", (jogador_id, interaction.guild_id)).fetchone()
            if not player:
                await interaction.response.send_message("Jogador não encontrado.", ephemeral=True); return
            c.execute("UPDATE players SET photo_url=? WHERE id=? AND guild_id=?", (url, jogador_id, interaction.guild_id))
            db.audit(c, interaction.guild_id, interaction.user.id, "player.photo_updated", "player", jogador_id)
        await interaction.response.send_message(f"Foto de **{player['player_name']}** atualizada.", ephemeral=True)

    @app_commands.command(name="myx-elenco", description="Mostrar o clube e os jogadores com suas fotos.")
    @app_commands.describe(clube_id="ID do clube que deseja visualizar")
    async def roster(self, interaction: discord.Interaction, clube_id: int):
        if not interaction.guild:
            await interaction.response.send_message("Use este comando no servidor MYX.", ephemeral=True); return
        with db.connect() as c:
            club = c.execute(
                "SELECT id,name,short_name,division,status,image_url FROM clubs WHERE id=? AND guild_id=?",
                (clube_id, interaction.guild_id)
            ).fetchone()
            if not club or club["status"] != "approved":
                await interaction.response.send_message("Clube não encontrado ou ainda não aprovado.", ephemeral=True); return
            players = c.execute(
                "SELECT id,player_name,position,discord_id,photo_url FROM players WHERE guild_id=? AND club_id=? AND status='active' ORDER BY player_name",
                (interaction.guild_id, clube_id)
            ).fetchall()

        card_images = []
        club_card = await render_card(
            f"{club['name']} · {club['short_name']}",
            f"{club['division']} · {len(players)} jogador(es) cadastrado(s)",
            photo_url=club["image_url"],
            metrics=[
                ("Jogadores", str(len(players))),
                ("Divisão", club["division"]),
                ("Status", "Aprovado"),
            ],
            details=[],
            footer="MYSTRIX OFFICIAL FC · PERFIL DO CLUBE",
        )
        card_images.append((f"myx-clube-{club['id']}.png", club_card))

        for player in players:
            player_card = await render_card(
                player["player_name"],
                f"{player['position']} · {club['name']}",
                photo_url=player["photo_url"],
                metrics=[],
                details=[("Discord vinculado", "Sim" if player["discord_id"] else "Não")],
                footer="MYSTRIX OFFICIAL FC · CARTÃO DE JOGADOR",
            )
            card_images.append((f"myx-jogador-{player['id']}.png", player_card))

        # Envia os cartões como arquivos PNG reais, sem embeds com imagens.
        for start_index in range(0, len(card_images), 10):
            page = card_images[start_index:start_index + 10]
            files = [
                discord.File(io.BytesIO(image_bytes), filename=filename)
                for filename, image_bytes in page
            ]
            if start_index == 0:
                await interaction.response.send_message(files=files)
            else:
                await interaction.followup.send(files=files)

    @app_commands.command(name="myx-historico", description="Ver últimas ações administrativas.")
    async def audit_history(self, interaction: discord.Interaction, limite: app_commands.Range[int,1,15] = 10):
        if not await self.authorize(interaction): return
        with db.connect() as c:
            rows=c.execute("SELECT id,actor_id,action,entity,entity_id,created_at FROM audit_log WHERE guild_id=? ORDER BY id DESC LIMIT ?",(interaction.guild_id,limite)).fetchall()
        lines=[f"#{r['id']} · <@{r['actor_id']}> · {r['action']} · {r['entity']} #{r['entity_id']} · {r['created_at']}" for r in rows]
        await interaction.response.send_message("\n".join(lines) or "Sem ações registradas.",ephemeral=True,allowed_mentions=discord.AllowedMentions.none())

async def setup(bot):
    await bot.add_cog(FRSCore(bot))
