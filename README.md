# JARVIS GENESIS — Phases 31–39 development branch

O nome oficial continua sendo **JARVIS GENESIS**. Esta branch implementa módulos testáveis do Master Roadmap sem alterar main ou o deploy de produção.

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


## Phase 45 — Pesquisa com páginas consultadas
- A aba Pesquisa Android agora consulta páginas HTTPS de uma allowlist explícita e registra o trecho efetivamente recebido.
- Domínios permitidos: documentação Python, Android, GitHub, FastAPI e Wikipedia PT/EN; redirecionamentos são recusados.
- Resposta limitada a 1 MB; trecho a 12.000 caracteres; oito consultas por minuto/dispositivo.
- Trecho e metadados ficam cifrados; SHA-256 e horário de consulta ficam disponíveis no detalhe da pesquisa.
- Referências adicionadas manualmente continuam NÃO VERIFICADAS.
- Validação CI Phase 45 #51689183805: 129 testes Core + 9 Sandbox, APK Android e imagens Docker da API/runner — PASS. Teste físico no Moto G20 e deploy Railway não realizados.
- Relatório: [PHASE45_REPORT.md](PHASE45_REPORT.md). Especificação: [docs/PHASE-45-VERIFIED-RESEARCH.md](docs/PHASE-45-VERIFIED-RESEARCH.md).


## Phase 46 — Síntese documental e citações rastreáveis (integração corrigida)
- O Core oferece `POST /v1/research/{id}/synthesize`, extraindo até oito frases relevantes exclusivamente de páginas marcadas `fetched_public_page`.
- Cada trecho inclui citação [S{id}], URL, título, SHA-256, horário de consulta, termos correspondentes e pontuação determinística.
- Referências manuais não verificadas são excluídas; sem trecho correspondente, o estado é `insufficient_evidence` — isso não significa que a afirmação seja falsa.
- Relatórios ficam cifrados, isolados por dispositivo/pesquisa e limitados aos 20 mais recentes.
- O detalhe da pesquisa sinaliza `is_stale` quando o conjunto de fontes muda.
- A tela Android tem ação para gerar a síntese e exibe os trechos, citações e limitações.
- Versão Android: 4.6.0 / versionCode 52. Validação local corrigida: 133 testes Core + 9 Sandbox e compileall — PASS.
- O CI corrigido desta integração está em execução; não confundir com o build verde anterior, que só recompilou o pacote sem a implementação da síntese.
- Relatório: [PHASE46_REPORT.md](PHASE46_REPORT.md). Especificação: [docs/PHASE-46-RESEARCH-SYNTHESIS.md](docs/PHASE-46-RESEARCH-SYNTHESIS.md).


## Phase 47 — Mapeamento de afirmações e evidências
- Adiciona `POST /v1/research/{id}/claims/check` para mapear uma afirmação a trechos candidatos de páginas consultadas pelo Core.
- Cada trecho inclui citação [S{id}], URL, SHA-256, horário, termos correspondentes e cobertura lexical.
- Fontes manuais não verificadas são excluídas; ausência de correspondência retorna `insufficient_evidence` e não significa falsidade.
- Cada resultado é cifrado, isolado por dispositivo/pesquisa, limitado aos 20 mais recentes e marcado como desatualizado após mudanças no conjunto de fontes.
- A interface Android permite inserir uma afirmação e revisar os trechos com citações; exige leitura humana e não produz veredito verdadeiro/falso.
- Versão Android: 4.7.0 / versionCode 53.
- Validação CI Phase 47 #51720214981: 137 testes Core + 9 Sandbox, APK Android, Docker da API e runner isolado — PASS. Teste físico no Moto G20 e deploy Railway não realizados.
- Relatório: [PHASE47_REPORT.md](PHASE47_REPORT.md). Especificação: [docs/PHASE-47-CLAIM-EVIDENCE-MAP.md](docs/PHASE-47-CLAIM-EVIDENCE-MAP.md).


## Phase 48 — Orquestrador de ferramentas autorizadas
- Adiciona catálogo versionado e fechado com cinco ferramentas de leitura/pesquisa; ferramentas desconhecidas e capacidades de shell, código arbitrário, HTTP genérico, acesso a credenciais e escrita de arquivos são bloqueadas.
- Cada solicitação valida exatamente os parâmetros da ferramenta, autenticação do dispositivo, vínculo do recurso, TTL de 1–30 minutos e limites por dispositivo.
- A autorização é vinculada a ferramenta, parâmetros normalizados, finalidade e versão da política por SHA-256; o payload fica cifrado em repouso.
- Aprovação exige a frase exata `AUTORIZAR FERRAMENTA`; rejeitar, revogar e expirar são estados distintos. Uso máximo é um e não há endpoint executor nesta fase.
- Auditoria registra apenas metadados, sem finalidade, argumentos, prompts ou segredos.
- Android adiciona aba Ferramentas para catálogo, solicitação, revisão e aprovação. A interface declara que nenhuma ação externa é executada.
- Versão Android: 4.8.0 / versionCode 54.
- Validação local: 144 testes Core + 9 Sandbox e compileall — PASS. CI Phase 48 #51721244424 e #51721340870: APK Android, Docker do Core, Docker do runner e smoke test do container isolado — PASS.
- Relatório: [PHASE48_REPORT.md](PHASE48_REPORT.md). Especificação: [docs/PHASE-48-AUTHORIZED-TOOL-ORCHESTRATOR.md](docs/PHASE-48-AUTHORIZED-TOOL-ORCHESTRATOR.md).


## Phase 49 — Execução supervisionada de ferramentas
- Habilita execução apenas das cinco ferramentas fixas da Phase 48, por dispatch explícito para handlers internos.
- Exige aprovação anterior e segunda confirmação literal `EXECUTAR FERRAMENTA`; cada autorização é consumida uma vez antes do início.
- Revalida dispositivo, propriedade do recurso, parâmetros canônicos, versão da política, validade e SHA-256 do escopo antes de executar.
- Protege execuções concorrentes com transação SQLite `BEGIN IMMEDIATE` e atualização condicional.
- Armazena resultados criptografados, digest SHA-256 e status `executing` / `completed` / `failed`; não repete autorizações consumidas.
- Marca execuções abandonadas por mais de 300 segundos como falhas sem repetição e preserva autorizações ativas durante a limpeza de registros terminais.
- Android 4.9.0 / versionCode 55 adiciona confirmação final exata, sem trim, e consulta de resultado. Shell, código arbitrário, HTTP genérico, credenciais e escrita de arquivos continuam bloqueados.
- Validação local: 151 testes Core + 9 Sandbox e compileall — PASS. CI #51724685964 (run 369): reconstrução, testes, APK Android, Docker do Core, Docker do runner e smoke test — PASS. APK SHA-256 `b709197621d5330c4c2798d44f8dc6c126b2b6c4679b9796a931797074511c40`. Teste físico Moto G20 e deploy Railway não realizados.
- Relatório: [PHASE49_REPORT.md](PHASE49_REPORT.md). Especificação: [docs/PHASE-49-SUPERVISED-TOOL-EXECUTION.md](docs/PHASE-49-SUPERVISED-TOOL-EXECUTION.md).
