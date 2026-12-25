# JARVIS GENESIS — MASTER ROADMAP

**Versão:** 1.1 · **Data:** 25/12/2026  
**Estado observado:** main integrada até Phase 57; CI #572 SUCCESS. Phase 58 em branch/PR; sem aceite físico ou novo deploy de produção.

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
| main | Phases 53–57 integradas, commit 531b48e | PR #64 mesclada |
| CI integrada | SUCCESS | Run 51755155768, run #572 |
| Backend | 203 testes aprovados | Etapa de regressão da CI |
| Runner isolado | 9 testes aprovados | Etapa de teste da CI; não substitui auditoria adversarial de produção |
| Android | APK Debug gerado | Artefato 17835933354, 1.072.642 bytes; não assinado como release |
| Docker | Core e runner construídos | Smoke test do runner endurecido passou na CI |
| PRs abertas | 0 no momento da integração | PR #64 é a integração já mesclada |

### Android, voz e visão
- Phase 57: Android 4.17.0 / versionCode 63, consentimento remoto de tela desligado por padrão e validação do Core em chat/streaming.
- Phase 58 em andamento: FLAG_SECURE aplicado apenas ao painel/bolha do Mini Chat enquanto a captura está ativa; remoção ao encerrar.
- FLAG_SECURE impede que o conteúdo da janela segura seja capturado, mas o fabricante pode representar a camada protegida como preta. Não é prova de que os pixels do aplicativo por trás do Mini Chat aparecerão no quadro.
- Teste físico no Moto G20 / Android 11 continua obrigatório para MediaProjection, overlay, rotação, teclado, áudio e ciclo de vida.
- Voz proprietária distinta ainda não está comprovada como TTS integrado.

### Inteligência e produção
- Phases 54–56 adicionam recuperação lexical local de memória e histórico; não equivalem a embeddings ou entendimento semântico completo.
- Phase 53 adiciona roteamento local-first para marcadores sensíveis conhecidos; o classificador é lexical e não detecta todo dado privado.
- O provedor online depende de endpoint, credenciais e modelo reais; CI não comprova chamada live autenticada com TurboRouter.
- O sandbox permanece serviço separado; CI smoke test não substitui implantação isolada e testes adversariais.

### Ainda não comprovado como concluído
Aceite físico completo no Moto G20; transparência garantida da área atrás do Mini Chat durante captura; TTS proprietário; pesquisa web irrestrita; OAuth GitHub; agentes independentes; sandbox pronto para produção; APK release assinado; chamada live autenticada com TurboRouter; deploy Railway de Phase 57/58.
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
| 31–39 | Conversas, memória por projeto, captura resiliente, registro de pesquisa, task graph e Code Forge | Implementadas nas linhas de desenvolvimento; limites descritos nos relatórios |
| 40–44 | Sandbox separado, revisão por passes, perfil de voz, Data Lab local e hardening | CI histórica aprovada; sandbox ainda requer aceite adversarial e deploy separado |
| 45–52 | Pesquisa allowlist, síntese citada, mapa de evidências, catálogo de ferramentas, execução supervisionada, workflows, endpoint e Command Center | Integradas ao pipeline de reconstrução e validadas pelas execuções registradas |
| 53–57 | Cérebro, privacidade local-first, recuperação contextual, recuperação por turno completo e consentimento multimodal | Integradas em main; CI #572 SUCCESS |
| 58 | Proteção de captura da janela do Mini Chat com FLAG_SECURE | Em desenvolvimento na branch jarvis-genesis/phase58-overlay-capture-privacy; CI e teste físico pendentes |

A próxima prioridade é confirmar o comportamento real da camada segura no Moto G20. Se o Android mostrar uma região preta em vez de revelar o aplicativo subjacente, registrar essa limitação e avaliar outra abordagem sem prometer captura invisível ou remover indicadores de consentimento.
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
