from __future__ import annotations

from datetime import date, timedelta
import sqlite3

import discord
from discord import app_commands
from discord.ext import commands

import frs_database as db


def is_manager(member: discord.Member) -> bool:
    import os
    allowed = {
        role.strip().casefold()
        for role in os.getenv(
            "FRS_MANAGEMENT_ROLE_NAMES",
            "Presidente,Vice-presidente,Diretoria,Diretor Executivo,Diretor de Competições,Secretário-geral",
        ).split(",")
        if role.strip()
    }
    return any(role.name.casefold() in allowed for role in member.roles)


def club_label(row, field: str) -> str:
    return row[field] if row and row[field] else "Agente livre"


class FRSMarket(commands.Cog):
    """Contratos, transferências definitivas, empréstimos e agentes livres."""

    def __init__(self, bot):
        self.bot = bot
        db.initialize()

    async def authorize(self, interaction: discord.Interaction) -> bool:
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            await interaction.response.send_message("Use este comando no servidor MYX.", ephemeral=True)
            return False
        if not is_manager(interaction.user):
            await interaction.response.send_message("Acesso restrito à Presidência e à Diretoria autorizada.", ephemeral=True)
            return False
        return True

    @app_commands.command(name="myx-contrato-criar", description="Registrar contrato ativo de um jogador.")
    async def contract_create(
        self, interaction: discord.Interaction, jogador_id: int,
        duracao_dias: app_commands.Range[int, 1, 730],
        salario_mensal: app_commands.Range[int, 0, 1000000] = 0,
    ):
        if not await self.authorize(interaction):
            return
        today = date.today()
        end = today + timedelta(days=duracao_dias)
        with db.transaction() as conn:
            player = conn.execute(
                "SELECT player_name,club_id,status FROM players WHERE id=? AND guild_id=?",
                (jogador_id, interaction.guild_id),
            ).fetchone()
            if not player or not player["club_id"] or player["status"] != "active":
                await interaction.response.send_message("O jogador precisa estar vinculado a um clube para receber contrato.", ephemeral=True)
                return
            if conn.execute("SELECT 1 FROM player_contracts WHERE player_id=? AND status='active'", (jogador_id,)).fetchone():
                await interaction.response.send_message("Este jogador já possui contrato ativo. Use renovar ou rescindir.", ephemeral=True)
                return
            if conn.execute("SELECT 1 FROM player_loans WHERE player_id=? AND status='active'", (jogador_id,)).fetchone():
                await interaction.response.send_message("O jogador está emprestado; aguarde o retorno antes de criar contrato novo.", ephemeral=True)
                return
            cur = conn.execute(
                """INSERT INTO player_contracts(guild_id,player_id,club_id,start_date,end_date,monthly_salary,created_by)
                   VALUES(?,?,?,?,?,?,?)""",
                (interaction.guild_id, jogador_id, player["club_id"], today.isoformat(), end.isoformat(), salario_mensal, interaction.user.id),
            )
            db.audit(conn, interaction.guild_id, interaction.user.id, "contract.created", "contract", cur.lastrowid, f"player={jogador_id};end={end.isoformat()}")
        await interaction.response.send_message(
            f"Contrato #{cur.lastrowid} de **{player['player_name']}** criado até **{end.strftime('%d/%m/%Y')}**. Salário fictício: {salario_mensal} créditos/mês.",
            ephemeral=True,
        )

    @app_commands.command(name="myx-contrato-renovar", description="Prorrogar um contrato ativo.")
    async def contract_renew(
        self, interaction: discord.Interaction, contrato_id: int,
        dias_adicionais: app_commands.Range[int, 1, 730],
        novo_salario_mensal: app_commands.Range[int, 0, 1000000] | None = None,
    ):
        if not await self.authorize(interaction):
            return
        with db.transaction() as conn:
            contract = conn.execute(
                "SELECT * FROM player_contracts WHERE id=? AND guild_id=? AND status='active'",
                (contrato_id, interaction.guild_id),
            ).fetchone()
            if not contract:
                await interaction.response.send_message("Contrato ativo não encontrado.", ephemeral=True)
                return
            try:
                current_end = date.fromisoformat(contract["end_date"])
            except ValueError:
                await interaction.response.send_message("A data atual do contrato precisa ser corrigida pela administração.", ephemeral=True)
                return
            base = max(date.today(), current_end)
            new_end = base + timedelta(days=dias_adicionais)
            salary = contract["monthly_salary"] if novo_salario_mensal is None else novo_salario_mensal
            conn.execute(
                "UPDATE player_contracts SET end_date=?,monthly_salary=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (new_end.isoformat(), salary, contrato_id),
            )
            db.audit(conn, interaction.guild_id, interaction.user.id, "contract.renewed", "contract", contrato_id, f"end={new_end.isoformat()}")
        await interaction.response.send_message(f"Contrato #{contrato_id} renovado até **{new_end.strftime('%d/%m/%Y')}**.", ephemeral=True)

    @app_commands.command(name="myx-contrato-rescindir", description="Rescindir contrato e liberar o jogador.")
    async def contract_terminate(self, interaction: discord.Interaction, contrato_id: int, justificativa: str):
        if not await self.authorize(interaction):
            return
        if not justificativa.strip() or len(justificativa) > 500:
            await interaction.response.send_message("Informe uma justificativa de até 500 caracteres.", ephemeral=True)
            return
        with db.transaction() as conn:
            contract = conn.execute(
                "SELECT * FROM player_contracts WHERE id=? AND guild_id=? AND status='active'",
                (contrato_id, interaction.guild_id),
            ).fetchone()
            if not contract:
                await interaction.response.send_message("Contrato ativo não encontrado.", ephemeral=True)
                return
            conn.execute(
                "UPDATE player_contracts SET status='terminated',updated_at=CURRENT_TIMESTAMP WHERE id=?",
                (contrato_id,),
            )
            active_loan = conn.execute(
                "SELECT * FROM player_loans WHERE player_id=? AND status='active'",
                (contract["player_id"],),
            ).fetchone()
            if active_loan:
                self._return_loan(conn, active_loan, interaction.user.id, "Contrato rescindido; retorno ao clube de origem processado.")
            conn.execute("UPDATE players SET club_id=NULL,status='free_agent' WHERE id=?", (contract["player_id"],))
            conn.execute(
                """INSERT INTO player_movements(guild_id,player_id,from_club_id,to_club_id,movement_type,actor_id,notes)
                   VALUES(?,?,?,NULL,'contract_terminated',?,?)""",
                (interaction.guild_id, contract["player_id"], contract["club_id"], interaction.user.id, justificativa.strip()),
            )
            db.audit(conn, interaction.guild_id, interaction.user.id, "contract.terminated", "contract", contrato_id, justificativa.strip())
        await interaction.response.send_message("Contrato rescindido. O jogador foi colocado como agente livre; a movimentação ficou no histórico.", ephemeral=True)

    @app_commands.command(name="myx-contratos-expirar", description="Processar contratos com prazo encerrado e liberar jogadores.")
    async def contracts_expire(self, interaction: discord.Interaction):
        if not await self.authorize(interaction):
            return
        today = date.today().isoformat()
        with db.transaction() as conn:
            expired = conn.execute(
                "SELECT * FROM player_contracts WHERE guild_id=? AND status='active' AND end_date<?",
                (interaction.guild_id, today),
            ).fetchall()
            released = 0
            for contract in expired:
                conn.execute("UPDATE player_contracts SET status='expired',updated_at=CURRENT_TIMESTAMP WHERE id=?", (contract["id"],))
                active_loan = conn.execute(
                    "SELECT * FROM player_loans WHERE player_id=? AND status='active'", (contract["player_id"],)
                ).fetchone()
                if active_loan:
                    self._return_loan(conn, active_loan, interaction.user.id, "Contrato original expirou; retorno processado.")
                conn.execute("UPDATE players SET club_id=NULL,status='free_agent' WHERE id=?", (contract["player_id"],))
                conn.execute(
                    """INSERT INTO player_movements(guild_id,player_id,from_club_id,to_club_id,movement_type,actor_id,notes)
                       VALUES(?,?,?,NULL,'contract_expired',?,?)""",
                    (interaction.guild_id, contract["player_id"], contract["club_id"], interaction.user.id, "Contrato expirado."),
                )
                released += 1
                db.audit(conn, interaction.guild_id, interaction.user.id, "contract.expired", "contract", contract["id"])
        await interaction.response.send_message(f"Processamento concluído: {released} contrato(s) expiraram e os jogadores foram liberados.", ephemeral=True)

    @app_commands.command(name="myx-agente-contratar", description="Propor contratação de um agente livre para um clube.")
    async def sign_free_agent(self, interaction: discord.Interaction, jogador_id: int, clube_destino_id: int, valor_ficticio: app_commands.Range[int, 0, 1000000] = 0):
        if not await self.authorize(interaction):
            return
        with db.transaction() as conn:
            player = conn.execute("SELECT player_name,status,club_id FROM players WHERE id=? AND guild_id=?", (jogador_id, interaction.guild_id)).fetchone()
            club = conn.execute("SELECT name FROM clubs WHERE id=? AND guild_id=? AND status='approved'", (clube_destino_id, interaction.guild_id)).fetchone()
            if not player or player["status"] != "free_agent" or player["club_id"] is not None or not club:
                await interaction.response.send_message("O jogador precisa estar na lista de agentes livres e o clube precisa estar aprovado.", ephemeral=True)
                return
            if conn.execute("SELECT 1 FROM transfers WHERE player_id=? AND status='pending'", (jogador_id,)).fetchone():
                await interaction.response.send_message("Este jogador já possui proposta pendente.", ephemeral=True)
                return
            cur = conn.execute(
                """INSERT INTO transfers(guild_id,player_id,from_club_id,to_club_id,kind,fee)
                   VALUES(?,?,NULL,?,'Transferência',?)""",
                (interaction.guild_id, jogador_id, clube_destino_id, valor_ficticio),
            )
            db.audit(conn, interaction.guild_id, interaction.user.id, "free_agent.signing_proposed", "transfer", cur.lastrowid, f"club={clube_destino_id}")
        await interaction.response.send_message(f"Proposta #{cur.lastrowid} criada para **{player['player_name']}**. A Diretoria precisa aprovar com /myx-transferencia-aprovar.", ephemeral=True)

    @app_commands.command(name="myx-contratos", description="Consultar contratos ativos e vencidos.")
    async def contracts_list(self, interaction: discord.Interaction, clube_id: int | None = None):
        if not interaction.guild:
            await interaction.response.send_message("Use no servidor MYX.", ephemeral=True)
            return
        with db.connect() as conn:
            query = """SELECT ct.id,ct.end_date,ct.monthly_salary,ct.status,p.player_name,c.name club_name
                       FROM player_contracts ct JOIN players p ON p.id=ct.player_id
                       JOIN clubs c ON c.id=ct.club_id WHERE ct.guild_id=?"""
            args = [interaction.guild_id]
            if clube_id is not None:
                query += " AND ct.club_id=?"
                args.append(clube_id)
            query += " ORDER BY CASE ct.status WHEN 'active' THEN 0 ELSE 1 END,ct.end_date LIMIT 25"
            rows = conn.execute(query, args).fetchall()
        lines = ["📄 **CONTRATOS MYX**"]
        lines.extend(
            f"#{r['id']} · {r['player_name']} · {r['club_name']} · {r['status']} · até {r['end_date']} · {r['monthly_salary']} créditos/mês"
            for r in rows
        )
        await interaction.response.send_message("\n".join(lines)[:1900] if rows else "Nenhum contrato encontrado.", ephemeral=True)

    @app_commands.command(name="myx-emprestimo-propor", description="Propor empréstimo com prazo e retorno ao clube de origem.")
    async def loan_propose(
        self, interaction: discord.Interaction, jogador_id: int, clube_destino_id: int,
        duracao_dias: app_commands.Range[int, 1, 365],
        taxa_ficticia: app_commands.Range[int, 0, 1000000] = 0,
    ):
        if not await self.authorize(interaction):
            return
        today = date.today()
        end = today + timedelta(days=duracao_dias)
        with db.transaction() as conn:
            player = conn.execute(
                "SELECT player_name,club_id,status FROM players WHERE id=? AND guild_id=?",
                (jogador_id, interaction.guild_id),
            ).fetchone()
            dest = conn.execute(
                "SELECT name FROM clubs WHERE id=? AND guild_id=? AND status='approved'",
                (clube_destino_id, interaction.guild_id),
            ).fetchone()
            if not player or player["status"] != "active" or not player["club_id"] or not dest or player["club_id"] == clube_destino_id:
                await interaction.response.send_message("Jogador vinculado e clube de destino aprovado são necessários.", ephemeral=True)
                return
            if conn.execute("SELECT 1 FROM player_loans WHERE player_id=? AND status='active'", (jogador_id,)).fetchone():
                await interaction.response.send_message("Este jogador já está emprestado.", ephemeral=True)
                return
            contract = conn.execute(
                "SELECT end_date FROM player_contracts WHERE player_id=? AND status='active'",
                (jogador_id,),
            ).fetchone()
            if contract and date.fromisoformat(contract["end_date"]) < end:
                await interaction.response.send_message("O empréstimo não pode ultrapassar o fim do contrato atual.", ephemeral=True)
                return
            if conn.execute("SELECT 1 FROM transfers WHERE player_id=? AND status='pending'", (jogador_id,)).fetchone():
                await interaction.response.send_message("Este jogador já possui uma movimentação pendente.", ephemeral=True)
                return
            cur = conn.execute(
                """INSERT INTO transfers(guild_id,player_id,from_club_id,to_club_id,kind,fee)
                   VALUES(?,?,?,?, 'Empréstimo', ?)""",
                (interaction.guild_id, jogador_id, player["club_id"], clube_destino_id, taxa_ficticia),
            )
            conn.execute(
                """INSERT INTO player_loans(guild_id,transfer_id,player_id,original_club_id,loan_club_id,start_date,end_date,status,created_by)
                   VALUES(?,?,?,?,?,?,?,'pending',?)""",
                (interaction.guild_id, cur.lastrowid, jogador_id, player["club_id"], clube_destino_id, today.isoformat(), end.isoformat(), interaction.user.id),
            )
            db.audit(conn, interaction.guild_id, interaction.user.id, "loan.proposed", "transfer", cur.lastrowid, f"end={loan['end_date']}")
        await interaction.response.send_message(
            f"Empréstimo #{cur.lastrowid} proposto até **{end.strftime('%d/%m/%Y')}**. Aguarda aprovação; taxa fictícia: {taxa_ficticia} créditos.",
            ephemeral=True,
        )

    @app_commands.command(name="myx-emprestimo-aprovar", description="Aprovar empréstimo pendente.")
    async def loan_approve(self, interaction: discord.Interaction, emprestimo_id: int):
        if not await self.authorize(interaction):
            return
        today = date.today()
        with db.transaction() as conn:
            transfer = conn.execute(
                """SELECT * FROM transfers WHERE id=? AND guild_id=? AND status='pending' AND kind='Empréstimo'""",
                (emprestimo_id, interaction.guild_id),
            ).fetchone()
            if not transfer:
                await interaction.response.send_message("Proposta de empréstimo pendente não encontrada.", ephemeral=True)
                return
            loan = conn.execute(
                "SELECT * FROM player_loans WHERE transfer_id=? AND guild_id=? AND status='pending'",
                (emprestimo_id, interaction.guild_id),
            ).fetchone()
            if not loan:
                await interaction.response.send_message("Dados da proposta de empréstimo não encontrados.", ephemeral=True)
                return
            player = conn.execute(
                "SELECT player_name,club_id,status FROM players WHERE id=? AND guild_id=?",
                (transfer["player_id"], interaction.guild_id),
            ).fetchone()
            destination = conn.execute(
                "SELECT status FROM clubs WHERE id=? AND guild_id=?",
                (transfer["to_club_id"], interaction.guild_id),
            ).fetchone()
            if not player or player["status"] != "active" or player["club_id"] != transfer["from_club_id"] or not destination or destination["status"] != "approved":
                await interaction.response.send_message("A situação do jogador ou do clube mudou. A proposta não pode ser aprovada.", ephemeral=True)
                return
            if date.fromisoformat(loan["end_date"]) < today:
                await interaction.response.send_message("O prazo da proposta já terminou. Crie uma nova proposta de empréstimo.", ephemeral=True)
                return
            if conn.execute("SELECT 1 FROM player_loans WHERE player_id=? AND status='active'", (transfer["player_id"],)).fetchone():
                await interaction.response.send_message("O jogador já possui empréstimo ativo.", ephemeral=True)
                return
            contract = conn.execute(
                "SELECT end_date FROM player_contracts WHERE player_id=? AND status='active'",
                (transfer["player_id"],),
            ).fetchone()
            if contract and date.fromisoformat(contract["end_date"]) < date.fromisoformat(loan["end_date"]):
                await interaction.response.send_message("O prazo proposto ultrapassa o contrato atual do jogador.", ephemeral=True)
                return
            conn.execute("UPDATE player_loans SET status='active',created_by=? WHERE id=?", (interaction.user.id, loan["id"]))
            conn.execute("UPDATE transfers SET status='approved' WHERE id=?", (emprestimo_id,))
            conn.execute("UPDATE players SET club_id=? WHERE id=?", (transfer["to_club_id"], transfer["player_id"]))
            conn.execute(
                """INSERT INTO player_movements(guild_id,player_id,from_club_id,to_club_id,movement_type,transfer_id,loan_id,fee,actor_id)
                   VALUES(?,?,?,?, 'loan_start',?,?,?,?)""",
                (interaction.guild_id, transfer["player_id"], transfer["from_club_id"], transfer["to_club_id"], emprestimo_id, loan["id"], transfer["fee"], interaction.user.id),
            )
            db.audit(conn, interaction.guild_id, interaction.user.id, "loan.approved", "loan", loan["id"], f"end={loan['end_date']}")
        await interaction.response.send_message(f"Empréstimo aprovado até **{date.fromisoformat(loan['end_date']).strftime('%d/%m/%Y')}**. O clube de origem foi preservado para o retorno.", ephemeral=True)

    async def _return_loan(self, conn, loan, actor_id: int, note: str):
        conn.execute(
            "UPDATE player_loans SET status='returned',returned_at=? WHERE id=?",
            (date.today().isoformat(), loan["id"]),
        )
        conn.execute("UPDATE players SET club_id=?,status='active' WHERE id=?", (loan["original_club_id"], loan["player_id"]))
        conn.execute(
            """INSERT INTO player_movements(guild_id,player_id,from_club_id,to_club_id,movement_type,loan_id,actor_id,notes)
               VALUES(?,?,?,?,'loan_return',?,?,?)""",
            (loan["guild_id"], loan["player_id"], loan["loan_club_id"], loan["original_club_id"], loan["id"], actor_id, note),
        )
        db.audit(conn, loan["guild_id"], actor_id, "loan.returned", "loan", loan["id"], note)

    @app_commands.command(name="myx-emprestimo-retornar", description="Registrar retorno antecipado ou normal de um empréstimo.")
    async def loan_return(self, interaction: discord.Interaction, emprestimo_id: int, observacao: str = "Retorno registrado pela administração."):
        if not await self.authorize(interaction):
            return
        with db.transaction() as conn:
            loan = conn.execute(
                "SELECT * FROM player_loans WHERE id=? AND guild_id=? AND status='active'",
                (emprestimo_id, interaction.guild_id),
            ).fetchone()
            if not loan:
                await interaction.response.send_message("Empréstimo ativo não encontrado.", ephemeral=True)
                return
            self._return_loan(conn, loan, interaction.user.id, observacao[:300])
        await interaction.response.send_message("Retorno registrado. O jogador voltou ao clube de origem.", ephemeral=True)

    @app_commands.command(name="myx-emprestimos-expirar", description="Processar todos os empréstimos com prazo encerrado.")
    async def loans_expire(self, interaction: discord.Interaction):
        if not await self.authorize(interaction):
            return
        today = date.today().isoformat()
        with db.transaction() as conn:
            loans = conn.execute(
                "SELECT * FROM player_loans WHERE guild_id=? AND status='active' AND end_date<=?",
                (interaction.guild_id, today),
            ).fetchall()
            for loan in loans:
                self._return_loan(conn, loan, interaction.user.id, "Prazo de empréstimo encerrado; retorno processado.")
        await interaction.response.send_message(f"Processamento concluído: {len(loans)} jogador(es) retornaram ao clube de origem.", ephemeral=True)

    @app_commands.command(name="myx-emprestimos", description="Consultar empréstimos ativos e encerrados.")
    async def loans_list(self, interaction: discord.Interaction):
        if not interaction.guild:
            await interaction.response.send_message("Use no servidor MYX.", ephemeral=True)
            return
        with db.connect() as conn:
            rows = conn.execute(
                """SELECT l.id,l.end_date,l.status,p.player_name,o.name original,d.name destination
                   FROM player_loans l JOIN players p ON p.id=l.player_id
                   JOIN clubs o ON o.id=l.original_club_id JOIN clubs d ON d.id=l.loan_club_id
                   WHERE l.guild_id=? ORDER BY CASE l.status WHEN 'active' THEN 0 ELSE 1 END,l.end_date DESC LIMIT 25""",
                (interaction.guild_id,),
            ).fetchall()
        lines = ["🔁 **EMPRÉSTIMOS MYX**"]
        lines.extend(f"#{r['id']} · {r['player_name']} · {r['original']} → {r['destination']} · {r['status']} · até {r['end_date']}" for r in rows)
        await interaction.response.send_message("\n".join(lines)[:1900] if rows else "Nenhum empréstimo registrado.", ephemeral=False)

    @app_commands.command(name="myx-jogador-liberar", description="Liberar jogador sem contrato ativo para o mercado.")
    async def release_player(self, interaction: discord.Interaction, jogador_id: int, justificativa: str):
        if not await self.authorize(interaction):
            return
        if not justificativa.strip() or len(justificativa) > 500:
            await interaction.response.send_message("Informe uma justificativa de até 500 caracteres.", ephemeral=True)
            return
        with db.transaction() as conn:
            player = conn.execute(
                "SELECT player_name,club_id,status FROM players WHERE id=? AND guild_id=?",
                (jogador_id, interaction.guild_id),
            ).fetchone()
            if not player or not player["club_id"] or player["status"] != "active":
                await interaction.response.send_message("Jogador vinculado não encontrado.", ephemeral=True)
                return
            if conn.execute("SELECT 1 FROM player_contracts WHERE player_id=? AND status='active'", (jogador_id,)).fetchone():
                await interaction.response.send_message("Não é possível liberar: existe contrato ativo. Registre primeiro a rescisão.", ephemeral=True)
                return
            if conn.execute("SELECT 1 FROM player_loans WHERE player_id=? AND status='active'", (jogador_id,)).fetchone():
                await interaction.response.send_message("Não é possível liberar um jogador que está emprestado.", ephemeral=True)
                return
            if conn.execute("SELECT 1 FROM transfers WHERE player_id=? AND status='pending'", (jogador_id,)).fetchone():
                await interaction.response.send_message("Não é possível liberar: existe uma movimentação pendente.", ephemeral=True)
                return
            conn.execute("UPDATE players SET club_id=NULL,status='free_agent' WHERE id=?", (jogador_id,))
            conn.execute(
                """INSERT INTO player_movements(guild_id,player_id,from_club_id,to_club_id,movement_type,actor_id,notes)
                   VALUES(?,?,?,NULL,'released',?,?)""",
                (interaction.guild_id, jogador_id, player["club_id"], interaction.user.id, justificativa.strip()),
            )
            db.audit(conn, interaction.guild_id, interaction.user.id, "player.released", "player", jogador_id, justificativa.strip())
        await interaction.response.send_message(f"**{player['player_name']}** agora está disponível como agente livre.", ephemeral=True)

    @app_commands.command(name="myx-agentes-livres", description="Listar jogadores disponíveis no mercado.")
    async def free_agents(self, interaction: discord.Interaction):
        if not interaction.guild:
            await interaction.response.send_message("Use no servidor MYX.", ephemeral=True)
            return
        with db.connect() as conn:
            rows = conn.execute(
                "SELECT id,player_name,position FROM players WHERE guild_id=? AND status='free_agent' AND club_id IS NULL ORDER BY player_name LIMIT 30",
                (interaction.guild_id,),
            ).fetchall()
        lines = ["🆓 **AGENTES LIVRES MYX**"]
        lines.extend(f"#{r['id']} · {r['player_name']} · {r['position']}" for r in rows)
        await interaction.response.send_message("\n".join(lines)[:1900] if rows else "Não há agentes livres cadastrados.", ephemeral=False)

    @app_commands.command(name="myx-mercado", description="Consultar movimentações recentes do mercado MYX.")
    async def market_history(self, interaction: discord.Interaction):
        if not interaction.guild:
            await interaction.response.send_message("Use no servidor MYX.", ephemeral=True)
            return
        with db.connect() as conn:
            rows = conn.execute(
                """SELECT mv.movement_type,mv.created_at,p.player_name,
                          old.name from_club,new.name to_club,mv.fee
                   FROM player_movements mv JOIN players p ON p.id=mv.player_id
                   LEFT JOIN clubs old ON old.id=mv.from_club_id
                   LEFT JOIN clubs new ON new.id=mv.to_club_id
                   WHERE mv.guild_id=? ORDER BY mv.id DESC LIMIT 15""",
                (interaction.guild_id,),
            ).fetchall()
        lines = ["📈 **MERCADO MYX · MOVIMENTAÇÕES RECENTES**"]
        lines.extend(
            f"{r['player_name']} · {r['from_club'] or 'Agente livre'} → {r['to_club'] or 'Sem clube'} · {r['movement_type']} · {r['fee']} créditos"
            for r in rows
        )
        await interaction.response.send_message("\n".join(lines)[:1900] if rows else "Ainda não há movimentações concluídas.", ephemeral=False)

    @app_commands.command(name="myx-historico-jogador", description="Consultar histórico de clubes e movimentações de um jogador.")
    async def player_history(self, interaction: discord.Interaction, jogador_id: int):
        if not interaction.guild:
            await interaction.response.send_message("Use no servidor MYX.", ephemeral=True)
            return
        with db.connect() as conn:
            player = conn.execute("SELECT player_name FROM players WHERE id=? AND guild_id=?", (jogador_id, interaction.guild_id)).fetchone()
            rows = conn.execute(
                """SELECT mv.movement_type,mv.created_at,old.name from_club,new.name to_club,mv.fee,mv.notes
                   FROM player_movements mv LEFT JOIN clubs old ON old.id=mv.from_club_id
                   LEFT JOIN clubs new ON new.id=mv.to_club_id
                   WHERE mv.guild_id=? AND mv.player_id=? ORDER BY mv.id DESC LIMIT 15""",
                (interaction.guild_id, jogador_id),
            ).fetchall()
        if not player:
            await interaction.response.send_message("Jogador não encontrado.", ephemeral=True)
            return
        lines = [f"📚 **HISTÓRICO · {player['player_name']}**"]
        lines.extend(
            f"{r['created_at']} · {r['from_club'] or 'Agente livre'} → {r['to_club'] or 'Sem clube'} · {r['movement_type']} · {r['fee']} créditos"
            + (f" · {r['notes'][:80]}" if r["notes"] else "")
            for r in rows
        )
        await interaction.response.send_message("\n".join(lines)[:1900] if rows else "Sem movimentações registradas.", ephemeral=False)


async def setup(bot):
    await bot.add_cog(FRSMarket(bot))
