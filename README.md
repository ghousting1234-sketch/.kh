# JARVIS GENESIS — Phase 59 Command Center + Engine Resilience

O nome oficial continua sendo **JARVIS GENESIS**. A main já contém a Phase 58 (commit 779cf9055a67ec4630829aee0e497cdc32085bab). Esta branch prepara a Phase 59, com rota inicial para o Control Center, painel HUD premium com dados reais do Core e circuito de recuperação do provedor remoto. A CI da Phase 59 ainda precisa concluir antes de merge/deploy.

## Phase 31 — Conversas e memória remota
- CRUD autenticado de sessões e memórias por dispositivo.
- Aba Memória no Android, renomeação local e sincronização remota best-effort.

## Phase 32 — Contrato do Neural Core
- Valida respostas OpenAI-compatible mesmo com HTTP 200.
- Normaliza texto/multimodal, recusa e SSE; exige [DONE] e rejeita streams truncados.
- Fallback não mistura respostas depois do primeiro token remoto.

## Phase 33 — Diagnósticos Android
- Mostra resultado, perfil rápido/aprofundado, duração, fila, latência e classe de erro sanitizada.
- Telemetria não inclui prompts, respostas ou exceções brutas.

## Phase 34 — Sincronização de sessões
- Registra sessões locais vazias e reconcilia IDs depois do pareamento.
- IDs idempotentes por dispositivo, sem transferência de mensagens entre aparelhos.
- CI PR #204: 96 testes backend, APK e Docker — PASS.

## Phase 35 — Memória por projeto
- Cria, lista, atualiza e exclui projetos por dispositivo.
- Cada projeto inicia com memória contextual desligada; ativação é explícita.
- Classifica memórias como fato, preferência, decisão, requisito ou tarefa.
- Vincula conversas a projetos; chat, streaming e planejamento usam o escopo da conversa.
- Memórias e lembranças explícitas de um chat vinculado ficam no projeto; desativar memória pausa recuperação sem apagar dados.
- Excluir projeto apaga suas memórias e desvincula conversas; históricos permanecem preservados.

## Validação atual
- Phase 31–34: workflows aprovados conforme os relatórios de cada fase.
- Phase 35 local: compileall e 105 testes backend — PASS.
- Phase 35 CI #224: 105 testes backend, APK Android e imagem Docker — PASS.
- Teste físico Moto G20, chamada live TurboRouter e deploy Railway: não realizados.

## Phase 36 — Resiliência da captura de tela
- Redimensiona o VirtualDisplay e troca o ImageReader ao detectar mudanças na tela/orientação.
- Limita a conversão de quadros a um intervalo de 3,5 segundos e descarta frames enquanto um upload está ativo.
- Libera o listener de display e o reader ao encerrar a projeção.
- O painel informa a resolução atual da captura.
- CI #241: 105 testes, APK Android e Docker — PASS. Validação física no Moto G20 ainda não realizada.
- O Mini Chat ainda aparece nos pixels capturados; o modelo recebe instrução para ignorá-lo semanticamente. Exclusão física do overlay ainda não foi demonstrada.

## Phase 37 — Registro de pesquisa e evidências
- Espaços de pesquisa por dispositivo, com título, pergunta, projeto opcional e referências anexadas.
- Referências manuais incluem URL HTTPS, tipo, data de publicação e notas; os metadados são cifrados em repouso.
- Cada referência começa como **NÃO VERIFICADA**. Esta fase não abre nem busca páginas automaticamente e não permite que o cliente altere esse estado.
- Excluir projeto desvincula as pesquisas mas preserva o registro; excluir pesquisa remove apenas suas próprias referências.
- Phase 37 CI #248: 110 testes backend, APK Android e Docker — PASS. APK artifact 17786385614; source artifact 17785828108.

## Phase 38 — Grafo de tarefas e aprovação supervisionada
- Cria planos com objetivo, 1–30 passos e dependências entre etapas anteriores, formando um DAG acíclico.
- Cada plano pode ser ligado a um projeto/conversa do dispositivo; o plano herda o projeto da conversa e não pode misturar escopos.
- Estados: rascunho, aguardando aprovação, aprovado, rejeitado ou cancelado.
- Aprovação exige a frase exata **APROVAR PLANO** e registra somente a decisão.
- Cada passo permanece `not_executed`; não existe executor de shell, plugins, ferramentas ou ações externas nesta fase.
- Phase 38 CI #268: 118 testes backend, APK Android e Docker — PASS. APK artifact 17786528464; source artifact 17786239981.

## Recursos protegidos
Preserve o volume myx-frs-data em /mnt/frs-data. O projeto separado Discord.bot não faz parte do JARVIS e não deve ser alterado. Nunca coloque tokens, API Keys, códigos de pareamento, prompts ou conteúdo privado em commits/logs.


## Phase 39 — Code Forge por projeto
- Adiciona arquivos de texto UTF-8 por projeto, com importação pelo seletor Android, edição e exclusão.
- Conteúdo e snapshots de revisão são criptografados em repouso; o backend registra SHA-256, tamanho, tipo MIME e revisão.
- Mantém as últimas 20 revisões por arquivo e apresenta diff unificado entre versões.
- Edições exigem expected_revision; conflitos concorrentes retornam HTTP 409 sem sobrescrever a versão atual.
- Limites: 256 KiB por arquivo, 50 arquivos e 5 MiB por projeto. Caminhos absolutos, traversal, duplicatas e conteúdo além do limite são rejeitados.
- Remover um projeto remove seus arquivos e snapshots. Logs de auditoria não contêm conteúdo nem diffs.
- Não executa código, scripts, comandos ou builds no backend.
- Phase 39 CI #277 (run 51652925606): 123 testes backend, APK Android e Docker — PASS. APK artifact 17794363547; source artifact 17795122668. Teste físico no Moto G20 ainda não realizado.


## Phase 40–44 — pacote de finalização 4.4.0

- **Phase 40 — Sandbox isolado:** runner separado para Python com limites de CPU/RAM/tempo/saída e encerramento de grupo de processos. Imagem Docker própria; requer deploy separado com isolamento de rede/filesystem/capabilities antes de uso real. Não recebe segredos nem volume do Core.
- **Phase 41 — Revisão por agentes:** três passes de arquitetura, segurança e verificação através do mesmo provedor/modelo Neural Core. Não executa ferramentas nem representa agentes baseados em modelos independentes.
- **Phase 42 — Perfil de voz:** ajuste persistente de pitch e velocidade, usando vozes pt-BR já instaladas no Android. Não é TTS proprietário nem clonagem de voz.
- **Phase 43 — Laboratório de dados:** análise local de CSV e arrays JSON com estatísticas básicas e limites de tamanho; nenhum dado é enviado ao servidor. XLSX e geração de mídia dependem de provedores/bibliotecas não configurados.
- **Phase 44 — Hardening:** headers de segurança, no-store nas rotas autenticadas e versão Android 4.4.0 / code 50.
- Validação local: 126 testes Core + 8 testes do runner, compileall PASS. CI Phases 40–44: em execução. APK debug apenas; sem assinatura release.

**Gates restantes antes de produção:** deploy dedicado do sandbox com controles de isolamento e teste adversarial; TTS proprietário se exigido; provedores de imagem/vídeo; APK release assinado; aceitação física no Moto G20/Android 11 e teste autenticado end-to-end. Nenhum deploy Railway ou alteração em main foi realizado.

## Phases 40–44 — pacote de finalização 4.4.0
- **Phase 40 — Sandbox isolado:** serviço Python separado, não conectado ao Core. Limites de código/saída, tempo, CPU, memória, arquivos, processos e token; troca para UID/GID 65534 quando inicia como root; encerra grupo de processos após timeout e término normal. Imagem própria; smoke test em contêiner com rede desligada, raiz somente leitura, capabilities reduzidas, no-new-privileges e limites de recursos.
- **Phase 41 — Revisão por agentes:** passes de arquitetura, segurança e verificação pelo mesmo Neural Core configurado. Sem ferramentas, ações externas ou histórico salvo.
- **Phase 42 — Perfil de voz:** preferências de pitch/velocidade e seleção best-effort de voz pt-BR instalada no Android. Não é TTS proprietário nem clonagem de voz.
- **Phase 43 — Data Lab local:** análise de CSV e arrays JSON no aparelho, com limites de linhas/colunas/tamanho; conteúdo não é enviado ao servidor. XLSX e geração de mídia continuam sem provedor.
- **Phase 44 — Hardening:** headers de segurança, no-store na API autenticada e Android 4.4.0 / versionCode 50.
- Validação local: compileall, 126 testes Core e 9 testes de runner — PASS.
- GitHub Actions PR #321 (run 51663163035, commit 06f175dec78ac773e7a74038abddff0ebb1570d4): 126 Core tests + 9 sandbox tests, Android debug APK, SHA-256, Core Docker, sandbox Docker e smoke test do contêiner endurecido — PASS. APK artifact 17798638608; source artifact 17798852987.

**Ainda não é aceite de produção:** faltam implantação separada e testes adversariais do sandbox, teste autenticado ponta a ponta, aceite físico Moto G20/Android 11, TTS proprietário se exigido, provedor de imagem/vídeo, APK release assinado e plano de rollback.

## Phases 45–52 — pesquisa, ferramentas supervisionadas e comando mestre

### Phase 45 — Pesquisa com páginas consultadas
- Consulta páginas HTTPS apenas em allowlist explícita, sem redirecionamentos.
- Registra o trecho recebido, SHA-256 e horário de consulta; conteúdo e metadados permanecem cifrados.
- Referências adicionadas manualmente continuam sem verificação automática.

### Phase 46 — Síntese documental
- Produz sínteses apenas a partir de páginas públicas efetivamente consultadas pelo Core.
- Cada trecho mantém citação, URL, título, SHA-256 e horário de consulta.
- Sem correspondência suficiente, retorna insuficiência de evidência; não transforma ausência de evidência em conclusão falsa.

### Phase 47 — Mapa de afirmações e evidências
- Relaciona afirmações a trechos candidatos de páginas consultadas.
- Exclui referências manuais não verificadas e mantém citações rastreáveis.
- A interface exige revisão humana; não emite veredito automático de verdadeiro/falso.

### Phase 48 — Orquestrador de ferramentas autorizadas
- Catálogo fechado e versionado de ferramentas permitidas.
- Valida dispositivo, recurso, parâmetros, finalidade, política e validade da autorização.
- Aprovação explícita; não inclui shell, código arbitrário, HTTP genérico, credenciais nem escrita irrestrita.

### Phase 49 — Execução supervisionada
- Executa somente handlers internos correspondentes às ferramentas fixas da Phase 48.
- Exige aprovação prévia e confirmação literal separada; cada autorização é consumida uma única vez.
- Resultados cifrados e auditados sem registrar prompts, argumentos ou segredos.

### Phase 50 — Workflows supervisionados
- Organiza tarefas compostas em fluxos com etapas, dependências e aprovações.
- Mantém execução limitada às capacidades explicitamente autorizadas; não cria autonomia irrestrita.

### Phase 51 — Core endpoint e provedor ativo
- Consolida o endpoint de runtime do Core e a integração com provedor configurável.
- A disponibilidade depende de URL, credenciais e modelo válidos no ambiente de hospedagem; a presença do código não comprova uma chamada live.
- O fluxo de fallback e os contratos de resposta continuam sujeitos aos testes automatizados e ao teste autenticado ponta a ponta.

### Phase 52 — Master Intent Orchestrator & Command Center
- Classifica solicitações em pesquisa, programação, análise de dados, planejamento, mídia ou ações do dispositivo.
- Reconhece continuação da sessão por dispositivo e valida escopo opcional de projeto/sessão.
- Preserva restrições declaradas, sinaliza ambiguidades e exige confirmação para ações relevantes.
- Mantém um registro de capacidades como `available`, `limited` ou `not_configured`; não promete provedores ou integrações ausentes.
- A aba **Comando** no Android exibe classificação, sinais, confiança, escopo, capacidades e limitações.
- Solicitações claras podem ser convertidas no fluxo supervisionado de planos existente. O Command Center não executa planos automaticamente nem cria shell autônomo.
- Android 4.12.0 / versionCode 58.
- `docs/MASTER-ROADMAP-TRACEABILITY.md` mapeia os catálogos V500, V50, V19 e V9. Os catálogos têm sobreposição; não representam 770 requisitos únicos.

## Estado de validação e gates de produção

- A descrição da PR #52 registra 167 testes backend e 9 testes do runner aprovados localmente, além de um dry-run/apply do patch da Phase 51. Isso é um registro da PR, não substitui o CI da própria Phase 52.
- O CI da Phase 52 deve reconstruir as Phases 31–52, executar testes Core/runner, compilar o APK debug, gerar SHA-256, construir as imagens Docker e executar o smoke test do runner isolado.
- Ainda não há aceite físico no Moto G20/Android 11, APK release assinado, validação live autenticada com o provedor ou deploy Railway de produção declarado.
- O sandbox continua sendo serviço separado e exige isolamento de produção e testes adversariais antes de uso real.
- Não presumir disponibilidade de crawling irrestrito, 132 conectores de pesquisa, múltiplos agentes independentes, shell geral, controle Android irrestrito ou provedores de imagem/vídeo não configurados.
- Preserve o volume `myx-frs-data` em `/mnt/frs-data`. O projeto separado `Discord.bot` permanece fora do escopo do JARVIS.



## Phase 53 — Local-first Privacy Router + Reactor HUD

- Solicitações com marcadores explícitos de senha, token, API key, credenciais, CPF/CNPJ e dados bancários são roteadas para Ollama local antes da inferência remota quando há fallback local configurado.
- Provedor exclusivamente remoto falha de forma segura para esses marcadores quando não existe fallback local.
- O comportamento foi integrado aos caminhos de resposta e streaming; solicitações públicas preservam o provedor configurado.
- HUD nativo do reator ganhou anéis concêntricos, varredura e nós de telemetria.
- Android 4.13.0 / versionCode 59. O stack integrado 53–56 foi validado no CI #542: backend, runner isolado, APK Debug e Docker — PASS. Aceite físico Moto G20 pendente.

## Phase 54 — Recuperação contextual de memória local
- Troca a busca por ocorrência simples por ranking BM25 lexical executado no próprio Core, com normalização de acentos, cobertura da consulta, correspondência de expressões e tamanho dos documentos.
- Usa recência e fatos explicitamente salvos apenas como desempates moderados; relevância textual continua predominante.
- Preserva o isolamento por dispositivo/projeto e a configuração de memória de cada projeto; não usa embeddings nem envia conteúdo de memória para provedores remotos.
- Android 4.14.0 / versionCode 60. Integrada à stack 53–56: CI #542 — backend, runner, APK Debug e Docker PASS.
- Limite: o mecanismo é lexical aprimorado, não busca vetorial ou entendimento semântico completo. Ver [PHASE54_REPORT.md](PHASE54_REPORT.md).

## Phase 55 — Recuperação contextual do histórico
- Seleciona mensagens antigas relevantes para a pergunta atual quando a conversa ultrapassa o orçamento, sem descartar as duas mensagens mais recentes.
- Usa o ranker local da Phase 54 e mantém cronologia, limites de tokens/caracteres e fallback de recência quando não há correspondência.
- Não mistura sessões nem dispositivos e não injeta papéis de sistema/developer vindos do histórico.
- Android 4.15.0 / versionCode 61. Integrada à stack 53–56: CI #542 — backend, runner, APK Debug e Docker PASS.
- Limite: recuperação lexical aprimorada, não busca vetorial. Ver [PHASE55_REPORT.md](PHASE55_REPORT.md).

## Phase 57 — Privacidade multimodal e consentimento de tela
- Captura de tela privada por padrão.
- Visão local preferida quando configurada; envio de quadros ao provedor remoto exige consentimento explícito em Ajustes (`allow_remote_screen_vision`).
- O Core valida o consentimento em chat e streaming e recusa consentimento remoto sem captura de tela.
- Mini Chat e wake-word encaminham a preferência autorizada; sem autorização, a visão remota continua desabilitada.
- Android 4.17.0 / versionCode 63. A integração 53–57 foi mesclada pela PR #64 no commit 531b48e; CI integrada passou.

## Phase 56 — Recuperação por troca completa
- Agrupa a pergunta do usuário com a resposta seguinte e ranqueia o conjunto, evitando recuperar só metade de uma conversa antiga.
- Só adiciona trocas antigas completas que cabem no orçamento; mantém as mensagens recentes, a cronologia e o fallback de recência.
- Mensagens sem par continuam suportadas como unidades individuais.
- Android 4.16.0 / versionCode 62. Integrada à stack 53–56: CI #542 — backend, runner, APK Debug e Docker PASS.
- Limite: agrupamento por sequência de papéis e ranking lexical. Ver [PHASE56_REPORT.md](PHASE56_REPORT.md).

## Phase 58 — Privacidade do Mini Chat durante captura
- Aplica FLAG_SECURE somente à janela do Mini Chat (painel e bolha) enquanto MediaProjection estiver ativa.
- Remove a proteção quando a captura termina e sincroniza janelas já abertas ou criadas durante a captura.
- A API Android pode ocultar a camada segura com uma região preta; não afirmar que o fundo sempre ficará visível sem teste no Moto G20 / Android 11.
- Android 4.18.0 / versionCode 64. A Phase 58 foi mesclada pela PR #65; CI passou. Teste físico ainda pendente.
- Relatório: PHASE58_REPORT.md. Especificação: docs/PHASE-58-MINI-CHAT-CAPTURE-PRIVACY.md.

## Phase 59 — Command Center HUD + Neural Engine Resilience
- A rota pública `/` encaminha para `/console`; o painel deixa de depender de o usuário conhecer a rota interna.
- Reconstrói o Control Center com identidade visual navy/ciano, Reactor HUD animado, navegação lateral e painéis responsivos inspirados na referência visual.
- Exibe somente telemetria e estados fornecidos pelo Core: provedor primário, disponibilidade remota, fallback local, fila, latência, sucesso/falha de inferência e estado de visão.
- Acrescenta cooldown de 45 segundos para falhas transitórias do provedor remoto; durante a janela, o Core usa o fallback local elegível sem repetir imediatamente uma conexão que acabou de falhar.
- Ao fim do cooldown, uma única tentativa coordenada testa o provedor primário; sucesso restaura o caminho remoto. Falhas de autenticação/configuração não são mascaradas. Streaming não troca de provedor após entregar o primeiro token.
- Endpoint `/health` e painel autenticado apresentam diagnóstico sanitizado, sem tokens, prompts ou conteúdo privado.
- O preset Potência ampliada apenas preenche parâmetros sugeridos no painel; o operador precisa validar e aplicar. Maior contexto/tokens pode aumentar latência e consumo, especialmente no modelo local pequeno. Não altera pesos do modelo.
- Validação local desta branch: compileall, 206 testes backend, `node --check`, IDs referenciados no DOM e `patch --dry-run` — PASS. CI integrada, deploy e teste visual físico ainda pendentes.
- Relatório: [PHASE59_REPORT.md](PHASE59_REPORT.md). Especificação: [docs/PHASE-59-COMMAND-CENTER-ENGINE.md](docs/PHASE-59-COMMAND-CENTER-ENGINE.md).

## Phase 82 — migração definitiva para TrustedRouter
- Remove a integração dedicada ao TurboRouter e seus endpoints exclusivos.
- Promove TrustedRouter como perfil OpenAI-compatible oficial: base URL `https://api.trustedrouter.com/v1`, modelo inicial `trustedrouter/cheap`, catálogo `GET /models` e chat `POST /chat/completions`.
- Adiciona preset no Control Center para preencher o perfil sem embutir API key no app ou no repositório; a chave deve ser inserida diretamente no campo protegido do Console.
- Endurece validação do catálogo: resposta deve conter `data` como lista de objetos com `id` não vazio.
- Migra configurações antigas do TurboRouter para Ollama local, limpando segredo antigo e removendo perfis explicitamente identificados como TurboRouter; outros perfis são preservados.
- Mantém fallback local ativo até o operador salvar, testar catálogo, testar geração e ativar TrustedRouter explicitamente.
- Android: remove métodos específicos antigos; versão 4.20.0 / versionCode 66.
- Não afirma conexão real sem chave válida. O catálogo, o teste de geração e o uso físico no Moto G20 dependem da validação operacional após o deploy.
- Testes locais da branch: 218 testes backend, compileall e verificação JS do painel — PASS. CI da integração — pendente.


## Phase 86 — OpenRouter como gateway remoto principal
- Adiciona preset OpenRouter ao Control Center, usando `https://openrouter.ai/api/v1` e o roteador `openrouter/auto` como ponto inicial.
- Preserva o adaptador OpenAI-compatible existente: catálogo real via `GET /models`, inferência via `POST /chat/completions`, streaming e entrada multimodal conforme os recursos do modelo escolhido.
- Inclui `X-Title: JARVIS GENESIS` nas chamadas OpenRouter para identificação da aplicação.
- A chave é digitada apenas no Control Center autenticado e permanece criptografada no Core; não é embutida no APK, HTML, patch ou repositório.
- O preset não ativa automaticamente o provedor: é necessário salvar, consultar o catálogo, selecionar um ID existente, testar o modelo e aplicar explicitamente. O fallback Ollama permanece disponível até a ativação válida.
- Não promete modelos pagos gratuitamente, cota ilimitada, nem disponibilidade de identificadores Fable/Opus/GPT sem confirmação no catálogo da conta.
- Android 4.22.0 / versionCode 68. Testes locais: 236 testes backend aprovados, incluindo dois testes de contrato OpenRouter; CI/APK/Docker e chamada autenticada real pendentes.
