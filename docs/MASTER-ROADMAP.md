# JARVIS GENESIS — MASTER ROADMAP

**Versão:** 1.2 · **Data:** 25/12/2026  
**Estado observado:** main integrada até Phase 58. Phase 59 em branch, com rota inicial, painel Command Center e resiliência do Neural Core em CI; deploy/aceite ainda pendentes.

## 1. Missão

Evoluir o JARVIS GENESIS como assistente Android com núcleo local e online, conversa confiável, voz com identidade própria, percepção de tela, memória contextual, pesquisa verificável, engenharia de software e automações supervisionadas. Recursos serão adicionados em módulos testáveis. Não presumir inteligência ilimitada, acesso irrestrito ao Android, milhares de conectores ou execução autônoma universal.

## 2. Inventário recuperado

| Fonte histórica | Conteúdo preservado |
|---|---|
| Prediction V500 | 500 requisitos numerados (001–500), 50 categorias |
| Boundless V50 | 50 especificações arquiteturais detalhadas |
| Prediction V19 | 40 habilidades principais + 40 capacidades avançadas |
| Prediction V9 | 29 capítulos numerados de requisitos |
| JARVIS GENESIS 2.0 | Base histórica Android, voz, memória, planner e servidor |
| Repositório .kh | API, segurança, changelog, relatórios e patches |

**Atenção:** há sobreposição entre as fontes. Não são 630 ideias únicas. Não foi encontrada uma lista independente que comprove exatamente 770 itens únicos. O registro integral está em docs/IDEA-REGISTER.md. Prediction e Boundless são nomes de especificações arquivadas; o produto continua JARVIS GENESIS.

## 3. Estado técnico observado em 25/12/2026

### Repositório e CI
| Item | Estado | Evidência ou limite |
|---|---|---|
| main | Phase 58 integrada, commit 779cf905 | PR #65 mesclada; CI SUCCESS |
| Phase 59 | Branch jarvis-genesis/phase59-command-center-engine-boost | Patch em revisão/CI; ainda não integrada em main |
| Backend Phase 59 | 206 testes locais PASS | CI integrada pendente |
| Android | APK Debug Phase 58 disponível | Não é release assinada; app Android não é alterado na Phase 59 |
| Railway | Último deploy observado SUCCESS para Phase 58 | A raiz `/` retornava 404; `/console` abria a autenticação |
| Provider | TurboRouter/FABLE reportado unreachable no último health observado | Fallback local reportado pronto; geração autenticada live não confirmada |
| Volume | myx-frs-data em /mnt/frs-data | Preservado, sem migração/exclusão |

### Interface e motor
- Phase 59 redireciona `/` para `/console` e atualiza o painel com HUD navy/ciano e Reactor central inspirado na referência enviada.
- O painel exibe dados reais do `/v1/control/overview`; não cria contagens fictícias de agentes, LLMs conectados ou métricas.
- O Core adiciona cooldown de 45 segundos após falhas transitórias do provedor primário e evita repetidas tentativas remotas nesse intervalo quando existe fallback local elegível.
- Após o cooldown, uma tentativa coordenada reavalia o primário; erros de autenticação/configuração permanecem erros explícitos e o streaming não troca de provedor após o primeiro token.
- O preset Potência ampliada sugere limites maiores, mas depende de validação pelo operador; mais tokens/contexto podem elevar latência e RAM. Não altera pesos ou capacidade intrínseca do modelo.
- Teste físico no Moto G20/Android 11 e verificação visual do novo painel ainda são gates de aceite.

### Ainda não comprovado
Geração autenticada live com TurboRouter/FABLE; desempenho de produção após o circuito; aceite visual no Moto G20; release assinada; sandbox produtivo e TTS proprietário.
## 4. Princípios de engenharia

1. Mudanças começam em branch; preservar main, volume e segredos.
2. Documento, interface, mock e intenção não contam como funcionalidade.
3. Validar contrato do modelo antes de exibir ou persistir resposta.
4. Fallback não mascara autenticação nem mistura respostas após streaming iniciado.
5. Acesso Android explícito, mínimo, visível e revogável.
6. Ação externa/destrutiva exige confirmação explícita.
7. Código do usuário roda somente em sandbox real e limitado.
8. Logs nunca incluem chaves, tokens, prompts ou conteúdo privado.
9. Regressão no Moto G20 precede cosmética.
10. Métricas só aparecem quando medidas.

## 5. Roadmap por prioridade

### P0 — Confiabilidade ponta a ponta
- Chat autenticado real pelo app; texto, streaming, sequência de turnos, cancelamento e persistência.
- Matriz de contratos TurboRouter: string, multimodal, null, vazio, JSON inválido, finish_reason, HTTP 200 incompleto e stream truncado.
- Fallback para timeout, 429, 5xx e resposta inválida; autenticação permanece erro explícito.
- Diagnóstico no app: modelo ativo, local/online, estado e erro acionável, sem segredos.
**Aceite:** conversa real no Moto G20; fallback validado em casos elegíveis; nenhum dado sensível em logs.

### P1 — Android, Mini Chat e visão
- Testar overlay, rotação, teclado, arraste, minimizar/reabrir, lifecycle e troca de apps.
- Eliminar flicker via lifecycle idempotente; medir frame drops e consumo.
- Testar MediaProjection, revogação, rotação e encerramento.
- Implementar/avaliar exclusão do overlay e demonstrar visualmente se o Android permitir.
- Indicador de captura ativa, pausa imediata e encerramento seguro.
**Aceite:** sessão longa sem flicker, captura estável e evidência do frame recebido.

### P2 — Neural Core e roteador
- Contrato canônico de resposta e adaptadores de provedor.
- Estados tipados de streaming: conectando, aguardando, token, finalizado, cancelado, inválido e erro.
- Circuit breaker, backoff, cooldown, timeout e fallback por classe de erro.
- Roteamento por modalidade, contexto, latência, custo/limite e qualidade medida.
- Benchmarks reproduzíveis de modelos locais/remotos.
**Aceite:** falha de provedor não derruba o chat e conteúdo não se mistura.

### P3 — Conversas e memória
- Sessões, renomear, fixar, buscar, exportar e excluir.
- Memória opt-in por projeto: preferência, decisão, requisito, tarefa e fato.
- CRUD local/remoto, isolamento e exclusão explícita.
- Avaliar embeddings/vetores somente medindo precisão, custo e ganho sobre busca lexical.
- Retomada de tarefas após reinício.
**Aceite:** conversas isoladas, exclusão efetiva e contexto rastreável.

### P4 — Pesquisa
- Conectores independentes com timeout, rate limit e deduplicação.
- Modos rápido, normal, profundo e especializado.
- Fonte primária, data de publicação/atualização, evidência e URL.
- Mapa afirmação → fonte → data → limitações; contagem real de páginas abertas e analisadas.
- Atualização de pesquisas salvas.
**Aceite:** cada citação aponta para página efetivamente consultada; divergências são declaradas.

### P5 — Planejamento e ferramentas
- Converter planner consultivo em grafo de tarefas com dependências e critérios de sucesso.
- Registry de ferramentas com schemas, permissões mínimas, timeout, cancelamento e auditoria.
- Modos assistido, supervisionado e automação previamente aprovada.
- Confirmação para publicar, enviar, excluir, comprar ou alterar serviços/contas.
- Idempotência e verificação pós-ação.
**Aceite:** ferramenta real executada em sandbox e resultado conferido.

### P6 — Android com permissões graduais
- Matriz de acesso Android 11 para tela, microfone, arquivos, notificações e intents.
- SAF/intents oficiais; não prometer acesso universal a dados privados de outros apps.
- Onboarding claro e revogação para recursos de acessibilidade/UI.
- Painel de permissões com estado e finalidade.
**Aceite:** cada permissão testada e revogável.

### P7 — Code Forge e arquivos
- Importar via picker; indexar por projeto; diff, patch, revisão e exportação.
- Testes em ambiente isolado.
- Preview ligado ao código real; build, testes e deploy separados.
- GitHub em leitura padrão; branch/PR revisáveis.
**Aceite:** arquivos existem e abrem; diffs são reproduzíveis; testes associados.

### P8 — Sandbox/VM
- Selecionar contêiner, WASM ou worker isolado conforme recursos/custos.
- Filesystem separado por projeto/usuário; limites de CPU, RAM, tempo, processos, rede e artefatos.
- Terminal com cancelamento, snapshots e logs.
- Bloquear acesso a env vars, volume persistente principal e serviços internos.
**Aceite:** testes adversariais comprovam isolamento e limites.

### P9 — Multiagentes
- Agentes de planejamento, pesquisa, código, dados, arquivos, design, ensino e verificação.
- Contratos de entrada/saída, paralelismo controlado e deduplicação.
- Verificador independente de claims e artefatos.
**Aceite:** cada agente tem execução e resultado mensurável.

### P10 — Voz e identidade
- Definir identidade sonora original e selecionar TTS compatível.
- STT pt-BR com fim de fala, cancelamento e recuperação de microfone.
- Wake phrase em foreground primeiro; background somente com permissões e indicador Android.
- TTS interrompível, velocidade, pronúncia e sincronização com texto.
**Aceite:** conversa de voz completa e latência medida no aparelho.

### P11 — Criação, dados e ensino
- Visual Lab com provedor real; Video Studio somente com engine disponível.
- Data Science para CSV/XLSX/JSON, estatística e gráficos.
- Learning Engine com explicações e exercícios.
- Documentos/apresentações exportáveis.
**Aceite:** todo artefato existe, abre e exporta.

### P12 — Segurança, observabilidade e release
- Gestão de dispositivos, pareamento e rotação/revogação.
- Testes adversariais de prompt injection em documentos, memória e ferramentas.
- Observabilidade sem conteúdo sensível.
- Estado transacional compartilhado antes de múltiplas réplicas.
- APK release assinado, checksum, versionamento e rollback.
- Regressão física Moto G20/Android 11.
**Aceite:** auditoria de segurança, release assinado e rollback demonstrado.

## 6. Fases e estado atual

| Fases | Entrega | Estado observado |
|---|---|---|
| 31–39 | Conversas, memória por projeto, captura resiliente, pesquisa, task graph e Code Forge | Implementadas nas linhas integradas; limites preservados nos relatórios |
| 40–44 | Runner separado, revisão por passes, perfil de voz, Data Lab e hardening | CI histórica aprovada; sandbox precisa de avaliação adversarial/produção |
| 45–52 | Pesquisa allowlist, síntese com citações, evidências, ferramentas supervisionadas, workflows e Command Center intent | Integradas pelo pipeline de reconstrução; limitações documentadas |
| 53–57 | Cérebro, local-first, recuperação contextual e consentimento multimodal | Integradas em main; CI anterior PASS |
| 58 | Privacidade de captura da janela Mini Chat | Integrada em main; CI PASS; teste visual no Moto G20 pendente |
| 59 | Rota raiz, painel Control Center HUD, telemetria real e circuit breaker do Neural Core | Em branch/CI; 206 testes locais PASS; deploy e aceite pendentes |

A Phase 59 deve ser promovida apenas após CI integral e smoke test do Docker. Após deploy, validar a rota `/`, `/console`, `/health`, estado real do provedor e fallback. Não anunciar melhora de inteligência/modelo por ajustes de orçamento.
## 7. Critério global de conclusão

Para declarar VALIDADO_EM_PRODUCAO, exigir: ID de requisito; código/commit/PR; testes; build pertinente; deploy (se houver); verificação funcional real; teste no aparelho se Android; limitações e evidências; confirmação de preservação de dados e segredos. CI verde não prova runtime no telefone. Health 200 não prova geração. Modelo pronto não prova qualidade. UI não prova funcionalidade. Plano não prova execução.

## 8. Preservação
- Não apagar/desmontar myx-frs-data em /mnt/frs-data.
- Não publicar segredos, tokens, pareamento, prompts ou dados privados.
- Não alterar o projeto separado Discord.bot.
- Novas funcionalidades exigem branch/PR, testes e autorização para merge/deploy.
- Este PR é documental e não implanta código.

## 9. Fontes internas
README.md, PHASE30_REPORT.md, API.md, ARCHITECTURE.md, SECURITY.md, CHANGELOG.md, TEST_REPORT.md, BUILD.md, docs/EVOLUTION-ROADMAP.md e documentos históricos JARVIS GENESIS 2.0 / V9 / V19 / V50 / V500. O changelog/roadmap antigo está desatualizado frente ao main Phase30.
