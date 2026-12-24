# JARVIS GENESIS — Phases 31–35 development branch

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
- Phase 35: 105 testes backend passaram no CI #212; Kotlin encontrou três erros na UI. Hotfix separado aplicado; CI reteste #222 pendente para APK/Docker.
- Teste físico Moto G20, chamada live TurboRouter e deploy Railway: não realizados.

## Recursos protegidos
Preserve o volume myx-frs-data em /mnt/frs-data. O projeto separado Discord.bot não faz parte do JARVIS e não deve ser alterado. Nunca coloque tokens, API Keys, códigos de pareamento, prompts ou conteúdo privado em commits/logs.
