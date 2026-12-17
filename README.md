# FRS Official

Bot oficial da Federação de Ragdoll Soccer (FRS), dedicado à organização esportiva e ao assistente técnico Ghosty.

## Estado desta etapa

Esta versão é a base limpa do bot, sem as antigas ferramentas genéricas do CodeNexus. A branch `frs-build` contém o núcleo de gestão esportiva com SQLite, clubes, jogadores, competições, resultados, classificação, cadastro visual de elenco, estatísticas individuais por partida, rankings de gols/assistências/notas, transferências, casos STJD e auditoria. Esta etapa inclui temporadas, mercado, premiações, FRS ID e um painel interativo inicial. O núcleo de gestão esportiva, temporadas, mercado, premiações, FRS ID, amistosos com tickets e painel administrativo estão implementados. O site externo FRS Tactical Center, integrações de OAuth/permissões, escalações e scout avançado não fazem parte deste repositório e precisam ser conectados/testados separadamente.

## Requisitos

- Python 3.11 ou superior compatível com discord.py 2.x.
- Aplicação e bot criados no Discord Developer Portal.
- Token do bot configurado somente nas variáveis seguras da hospedagem.

## Instalação

```bash
python -m pip install -r requirements.txt
python bot.py
```

## Configuração

Copie as variáveis de `.env.example` para o painel da hospedagem.

Obrigatórias:
- `DISCORD_TOKEN`: token do bot.
- `FRS_GHOSTY_CHANNEL_IDS`: IDs dos canais privados autorizados para Ghosty.
- Pelo menos uma chave de provedor de IA para habilitar Ghosty.

Provedores suportados:
1. Kafox.
2. Groq.
3. Cloudflare Workers AI.
4. OpenRouter.

As chaves ficam exclusivamente no ambiente do servidor. Nunca envie tokens ou chaves pelo Discord nem os coloque no repositório.

## Comandos MYX (prefixo !)

Os comandos ativos são prefixados com `!`. Para ver a lista gerada a partir do que realmente está registrado, use `!ajuda` ou `!myx-ajuda`.

- `!myx`: conversa com o assistente geral MYX AI em `#ghosty-ai`.
- `!myx-memoria ativar|desativar|status|limpar`: controla a memória pessoal do MYX AI.
- `!myx-status`: diagnóstico do Gateway, provedores, módulos, comandos e armazenamento.
- `!ghosty`: assistente técnico especializado em Ragdoll Soccer.
- Os demais comandos esportivos usam o prefixo `!`; os nomes e argumentos disponíveis são mostrados por `!ajuda`.

Os comandos de aplicação são mantidos internamente para reutilização dos callbacks, mas a sincronização remota de comandos slash permanece desativada. O usuário deve utilizar o prefixo `!`.

## MYX AI 2.0 · Memória e contexto

A memória persistente é individual por servidor e usuário, e vem **desativada por padrão**. Cada pessoa controla sua própria memória com:

- `!myx-memoria ativar`: permite salvar até 16 mensagens recentes da conversa no SQLite persistente.
- `!myx-memoria status`: mostra se a memória está ativa e quantas mensagens estão salvas.
- `!myx-memoria desativar`: pausa novos registros; o histórico existente permanece até ser apagado.
- `!myx-memoria limpar`: apaga o histórico pessoal salvo.

O MYX também recebe contexto operacional não sensível desta instância, como estado do Gateway, módulos carregados, provedores configurados e contagens de clubes, jogadores, competições e partidas do servidor. A IA pode chamar ferramentas locais para pesquisar clubes, jogadores, competições e partidas; todas são consultas SQLite somente de leitura e ficam limitadas ao servidor em que a pergunta foi feita. Não há ferramentas de alteração de registros. Isso não concede acesso automático ao GitHub, Railway, Roblox ou a outras contas externas.

Formatos comuns de tokens e chaves são mascarados antes de salvar conversas, mas nunca envie credenciais ao bot. O armazenamento persistente usa `FRS_PERSISTENT_DATABASE_PATH`; a memória depende de o volume SQLite estar montado e acessível.

## Banco de dados e permissões de gestão

O banco SQLite é criado automaticamente em `FRS_DATABASE_PATH` (padrão `data/frs.sqlite3`). Os campos `image_url` dos clubes e `photo_url` dos jogadores são adicionados por migração segura ao iniciar, inclusive em bancos já existentes. Configure esse caminho em armazenamento persistente para não perder os dados ao reiniciar ou reimplantar. `FRS_MANAGEMENT_ROLE_NAMES` define os cargos que podem executar operações administrativas; os comandos de consulta de clubes e classificação são de leitura. Registre os cargos com seus nomes exatos separados por vírgulas.

As imagens devem ser links HTTPS acessíveis pelo Discord. Somente a Presidência/Diretoria configurada pode cadastrar ou alterar imagens; a consulta de elenco é pública no servidor. O comando `/frs-elenco` envia o cabeçalho do clube e cartões dos jogadores em páginas de até 10 embeds, respeitando o limite do Discord.

O cadastro de clube começa pendente e só entra na lista oficial após aprovação. Cada divisão aceita no máximo 12 clubes aprovados. Resultados registrados alimentam a classificação calculada a partir do histórico de partidas. As estatísticas individuais são vinculadas à partida e ao jogador; o bot impede que os gols individuais registrados ultrapassem o placar oficial do clube e que as assistências totais ultrapassem os gols registrados. Uma nova gravação para o mesmo jogador e partida atualiza o registro existente, em vez de duplicá-lo. Transferências ficam pendentes até aprovação. Casos STJD começam sem sanção automática; decisão exige justificativa e fica na auditoria. A política de elegibilidade de prêmios sobre infrações ainda não foi ativada: a proposta PCS compartilhada está pendente de aprovação formal da FRS.

## Sistema de temporadas e competições

O módulo `frs_competitions.py` adiciona um fluxo próprio para temporadas de cada divisão:

- `/frs-temporada-criar`: cria uma temporada da Primeira ou Segunda Divisão.
- `/frs-inscrever-clube` e `/frs-inscritos`: controla os 12 clubes participantes.
- `/frs-grupos-gerar`: distribui os 12 inscritos em três grupos de quatro e gera 18 partidas (turno único, três rodadas por grupo).
- `/frs-calendario` e `/frs-partida-finalizar`: consulta a agenda e registra os placares das partidas agendadas.
- `/frs-grupos-classificacao`: calcula pontos (3 por vitória, 1 por empate), saldo e gols pró.
- `/frs-mata-mata-gerar`: classifica os dois primeiros de cada grupo e os dois melhores terceiros para as quartas.
- `/frs-mata-mata-avancar`: gera semifinais e final conforme os vencedores.
- `/frs-temporada-encerrar` e `/frs-campeoes`: arquiva campeão e vice sem apagar temporadas anteriores.

Empates em partidas eliminatórias exigem registro do desempate por pênaltis com `/frs-desempate-registrar` antes de avançar. A distribuição atual dos grupos é determinística pela lista de clubes; ainda não é um sorteio aleatório. Ao encerrar as duas divisões da mesma temporada, o sistema aplica 2 promoções e 2 rebaixamentos, desde que ambas tenham 12 clubes e todas as partidas oficiais concluídas. O processo é registrado em `season_movements` e impede reaplicação na mesma temporada. O calendário mensal ainda é administrado pela Diretoria; não há criação automática de temporadas. Migrações aditivas acrescentam os campos de competição e fase sem apagar os registros existentes.

## FRS Market, contratos e movimentações

O módulo `frs_market.py` registra contratos, transferências definitivas, empréstimos com retorno, agentes livres e histórico individual. Os valores são créditos fictícios internos da organização/jogo; não representam dinheiro real.

- `/frs-contrato-criar`, `/frs-contrato-renovar`, `/frs-contrato-rescindir`, `/frs-contratos`: ciclo de contratos com prazo e salário fictício mensal.
- `/frs-contratos-expirar`: processa contratos vencidos e libera jogadores; se estiverem emprestados, registra primeiro o retorno ao clube de origem.
- `/frs-emprestimo-propor` e `/frs-emprestimo-aprovar`: proposta e aprovação de empréstimo com prazo fixado na proposta; o prazo não pode ultrapassar contrato ativo.
- `/frs-emprestimo-retornar`, `/frs-emprestimos-expirar`, `/frs-emprestimos`: retorno manual, processamento administrativo dos prazos vencidos e consulta.
- `/frs-jogador-liberar`, `/frs-agentes-livres`, `/frs-agente-contratar`: liberar jogador sem contrato, consultar agentes livres e propor contratação.
- `/frs-transferencia` e `/frs-transferencia-aprovar`: transferência definitiva; a aprovação atualiza vínculo e contrato ativo, preservando o histórico.
- `/frs-mercado` e `/frs-historico-jogador`: movimentações recentes e histórico individual.

Propostas de empréstimo guardam o prazo desde a criação e só ativam o vínculo após aprovação. Empréstimos e transferências têm fluxos separados para impedir que uma aprovação de empréstimo vire transferência definitiva. Os empréstimos guardam clube de origem, destino, prazo e estado; retorno antecipado ou por vencimento restaura o vínculo original. A expiração é processada por comando administrativo, não por tarefa automática em segundo plano. Contratos, empréstimos e movimentações são persistidos e auditados.

## Intents e permissões

O bot usa comandos com prefixo `!`, portanto o **Message Content Intent** deve estar ativado no Discord Developer Portal. Para receber entradas/saídas de membros e enviar boas-vindas, ative também **Server Members Intent**. Depois disso, defina `MYX_WELCOME_ENABLED=1` na hospedagem. Enquanto a variável estiver em `0` (padrão), o bot permanece online e o evento de boas-vindas fica desativado.\n\nO canal é definido por `MYX_WELCOME_CHANNEL_ID`; se não for informado, o bot procura automaticamente `#boas-vindas` ou `#welcome`. `MYX_WELCOME_BANNER_URL`, `MYX_WELCOME_ICON_URL` e `MYX_SITE_URL` são opcionais. O bot precisa de Ver canal, Enviar mensagens, Incorporar links e, para comandos prefixados, Ler histórico de mensagens.

## Segurança e escopo

- Não há comandos de programação ou geração de código.
- Não há ferramentas de pentest, exploração, proxy, Tor, scraping ou execução de comandos do sistema.
- Não há comandos para contornar restrições ou alterar controles de segurança.
- O Ghosty não altera cargos, resultados, punições ou registros oficiais.
- O painel Control Room dentro do Discord oferece navegação e operações administrativas por botões. Ele não é o site externo FRS Tactical Center. O site, o login OAuth do Discord e a validação de cargos precisam ser configurados no projeto web separado.

## Testes

```bash
python -m compileall -q bot.py frs_core.py frs_database.py frs_competitions.py check_dependencies.py
python check_dependencies.py
```

Não faça deploy até configurar o token, os canais autorizados e pelo menos um provedor.

## FRS Awards e Hall of Fame

O módulo `frs_awards.py` permite indicar jogadores, gerar sugestões estatísticas a partir de partidas oficiais, registrar vencedores e consultar o histórico de premiações. As sugestões automáticas disponíveis são Artilheiro, Líder de assistências e Melhor avaliação; a última exige pelo menos três partidas com nota registrada. As demais categorias podem receber indicações manuais.

O comando `/frs-premio-integridade` exige uma decisão do STJD marcada como procedente, referente ao mesmo jogador indicado, e bloqueia ajustes enquanto houver recurso pendente. O percentual e a justificativa ficam documentados na indicação e na auditoria. O ajuste não desclassifica automaticamente o jogador nem escolhe o vencedor: a comissão continua responsável pela decisão. A proposta PCS sobre impacto disciplinar em prêmios ainda depende de aprovação formal da FRS; o módulo não presume que ela já seja regra oficial.

O Hall of Fame mantém registros históricos separados das temporadas, com nome, contribuição, temporada e responsável pelo registro. O banco recebe a tabela por migração aditiva, sem apagar dados existentes.


## FRS ID e painel interativo

O módulo \`frs_identity.py\` apresenta um identificador estável no formato \`FRS-000001\`, derivado do registro persistente do jogador. O perfil reúne clube atual, posição, partidas oficiais, gols, assistências, média de notas, prêmios, movimentações, contrato e Hall of Fame. O botão "Meu FRS ID" exige que o Discord do usuário esteja vinculado ao cadastro do jogador. A consulta pelo botão substitui o antigo comando separado `/frs-id`.

A Diretoria publica o painel principal com \`/frs-painel\`. Os botões oferecem acesso ao perfil pessoal, lista de clubes aprovados, convites de amistoso e criação de convite. Os botões principais e os botões de aceitação usam identificadores persistentes e são registrados novamente quando o bot inicia.

## FRS Amistosos

Um representante autorizado de clube pode abrir um convite pelo painel, informando o ID do clube, data/horário (ou "A combinar") e observações. O convite fica disponível para outros clubes aprovados. Para publicar ou aceitar, o usuário precisa ter um dos cargos definidos em \`FRS_CLUB_MANAGER_ROLE_NAMES\` e estar vinculado a um jogador ativo do clube escolhido. Presidência e Diretoria podem administrar convites de qualquer clube.

O clube desafiante não pode aceitar o próprio convite. A aceitação é atômica no banco: se dois clubes tentarem aceitar ao mesmo tempo, apenas um será confirmado. A Diretoria registra o placar com \`/frs-amistoso-resultado\`. O resultado fica no histórico de amistosos e não altera a classificação nem as estatísticas da liga oficial. Os registros de amistosos ficam separados das partidas de competição.

Configure \`FRS_CLUB_MANAGER_ROLE_NAMES\` com os nomes exatos dos cargos de representantes dos clubes. Mantenha também os nomes em \`FRS_MANAGEMENT_ROLE_NAMES\` para a Presidência/Diretoria.


## Central de amistosos com fila e tickets

O comando de publicação `/frs-painel` agora publica também um painel fixo de amistosos no mesmo canal. Os clubes usam os botões **Procurar amistoso** e **Sair da fila**; não precisam publicar convites manualmente nem ficar aceitando listas de desafios.

Quando dois clubes diferentes entram na fila, o bot reserva o encontro no banco e cria um canal privado na categoria `FRS · Amistosos` (ou na categoria indicada por `FRS_FRIENDLY_CATEGORY_ID`). O canal libera acesso aos jogadores ativos dos dois elencos que tenham o Discord vinculado ao cadastro, aos representantes que iniciaram a busca e aos cargos da equipe configurados. Para que o elenco inteiro entre, os jogadores precisam ter seus Discords vinculados aos registros FRS.

Dentro do ticket:
- Os clubes conversam e combinam os detalhes.
- **Denunciar ocorrência** registra o relato, avisa a equipe e mantém a denúncia na base de dados/auditoria.
- **Assumir atendimento** permite que um moderador autorizado fique responsável pelo caso; o sistema evita duas atribuições simultâneas.
- **Definir recompensa** só funciona para cargos configurados em `FRS_MATCH_STAFF_ROLE_NAMES`; a recompensa fica registrada e publicada no ticket.
- **Registrar resultado** e **Encerrar ticket** são restritos à equipe responsável; o histórico permanece no canal.

A equipe deve ter permissão de visualizar os tickets; o bot precisa de **Gerenciar canais** para criar a categoria/canais privados. A fila e os tickets são persistidos no SQLite e os botões são registrados novamente após reinício. Denúncias não aplicam punições automaticamente: a análise e qualquer decisão disciplinar continuam sob responsabilidade humana/STJD. Recompensas devem ser previamente autorizadas e descritas como créditos fictícios FRS ou reconhecimento interno, nunca como pagamento em dinheiro real.


## FRS Control Center

O comando administrativo existente `/frs-painel` publica também o painel fixo **FRS Tactical Center · Control Room**. A navegação por botões oferece Visão geral, Clubes e Jogadores, Competições, Mercado, STJD, Premiações, Amistosos e Auditoria. As consultas são enviadas de forma privada (ephemeral) e verificam os cargos de Presidência/Diretoria a cada clique. A mensagem pública do painel não expõe dados administrativos.

O painel é persistente após reinicializações do bot. Esta etapa fornece navegação e indicadores de leitura; operações de criação, aprovação, transferências, decisões e edição continuam protegidas pelos fluxos administrativos existentes enquanto cada fluxo é migrado para botões. Não removemos comandos essenciais antes de existir uma substituição funcional. O bot precisa de permissão para enviar mensagens e incorporar links; fixar a mensagem requer Gerenciar Mensagens. O painel não exige verificação do aplicativo Discord.
