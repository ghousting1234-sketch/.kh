# Configuração do login privado da FRS

## 1. Criar a aplicação OAuth no Discord

1. Abra https://discord.com/developers/applications e selecione a aplicação do **FRS Official**.
2. Entre em **OAuth2** e adicione a URL de redirecionamento exatamente como:
   \`https://SEU-DOMINIO/auth/callback\`
3. Copie o **Client ID** e gere/copiei o **Client Secret**. Guarde o Secret somente nas variáveis privadas da hospedagem.
4. O site solicita os escopos \`identify\` e \`guilds.members.read\` durante o login. Não é necessário colocar o bot token no navegador.

## 2. Variáveis privadas da hospedagem

Configure:

- \`FRS_DISCORD_CLIENT_ID\`: Client ID da aplicação Discord.
- \`FRS_DISCORD_CLIENT_SECRET\`: Client Secret da aplicação Discord.
- \`FRS_DISCORD_REDIRECT_URI\`: URL completa \`https://SEU-DOMINIO/auth/callback\`.
- \`FRS_GUILD_ID\`: ID numérico do servidor oficial da FRS (já usado para sincronização dos comandos).
- \`DISCORD_TOKEN\`: token privado já usado pelo FRS Official.

Opcional:
- \`FRS_WEB_GUILD_ID\`: ID do servidor que o site deve consultar. Se omitido, usa \`FRS_GUILD_ID\`.
- \`FRS_MANAGEMENT_ROLE_NAMES\`: nomes dos cargos autorizados, separados por vírgula. Se omitido, usa a lista padrão de \`frs_identity.py\`.

## 3. Segurança e comportamento

- O callback OAuth deve usar HTTPS e corresponder exatamente à URL cadastrada no Discord.
- A sessão fica no servidor; o token OAuth não é enviado ao JavaScript da página.
- O acesso aos dados administrativos valida novamente a participação no servidor e os cargos da Diretoria.
- A autorização usa os mesmos nomes de cargos configurados em \`FRS_MANAGEMENT_ROLE_NAMES\`.
- As sessões são mantidas em memória e expiram; reiniciar o processo exige novo login.
- Não publique Client Secret nem DISCORD_TOKEN em arquivos do repositório, prints ou mensagens.
- O Tactical Center já inclui operações protegidas para criar competições e partidas, publicar placares oficiais, analisar solicitações de clubes (aprovar/rejeitar) e vincular jogadores a clubes, editar posição e ativar/inativar cadastros.
- Quando a Diretoria aprova ou rejeita uma solicitação pelo site, o FRS Official atualiza o ticket no Discord, publica a decisão e tenta enviar uma mensagem privada ao solicitante.
- O painel informa separadamente se o ticket foi atualizado e se a mensagem privada foi enviada. Se a pessoa bloquear DMs ou o bot não tiver acesso ao ticket, a decisão permanece salva no banco e o painel sinaliza a falha de notificação.
- Aprovações de clubes geram automaticamente o ID e a sigla, respeitando o limite atual de 12 clubes por divisão.
- Alterações administrativas são registradas em `audit_log`; mudanças de clube de um jogador também geram registro em `player_movements`.
- A Central de Transferências permite registrar transferências definitivas, saídas/liberação de jogadores e empréstimos com datas e taxa informada.
- O retorno de empréstimo restaura o vínculo com o clube de origem, e cada operação gera histórico em `player_movements` e auditoria.
- A Diretoria pode criar e encerrar contratos, com datas de vigência e valor mensal opcional.
- O sistema tenta notificar o jogador por mensagem privada no Discord quando uma movimentação ou retorno é registrado. A entrega depende de o jogador ter Discord vinculado ao cadastro e permitir DMs do bot.
- As operações de movimentação são imediatas para membros autorizados da Diretoria; não existe etapa adicional de aprovação dentro do painel.
- A página administrativa pode ser aberta sem login, mas os dados e operações são bloqueados no servidor até a validação OAuth e do cargo.
- A hospedagem precisa manter o arquivo SQLite em armazenamento persistente. Se o disco for efêmero, os dados podem ser perdidos em reinicializações ou novos deploys.
- O código foi atualizado no branch `frs-build`, mas estas operações ainda precisam de teste em ambiente Python e Discord antes de uso oficial.

**Não faça deploy antes de configurar as variáveis e conferir que o domínio usa HTTPS.**
