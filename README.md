# JARVIS GENESIS — Phases 31–34 development branch

O nome oficial continua sendo **JARVIS GENESIS**.

Esta branch materializa módulos selecionados do Master Roadmap, preservando a base existente e mantendo o deploy de produção separado.

## Phase 31 — Conversas e memória remota
- Cadastro de sessões remotas por dispositivo, sem substituir IDs locais existentes.
- Listar, criar, renomear, limpar mensagens e excluir sessões autenticadas.
- Listar, criar, editar e excluir memórias remotas criptografadas.
- Aba **Memória** no Android; renomeação local e sincronização remota best-effort.

## Phase 32 — Contrato de resposta do Neural Core
- Valida respostas OpenAI-compatible mesmo quando HTTP retorna 200.
- Normaliza texto e blocos text/output_text; aceita texto de recusa.
- Rejeita conteúdo/recusa/eventos SSE malformados.
- Parser SSE multilinha/usage-only; exige [DONE] e trata EOF antecipado como stream truncado.
- Fallback local só antes do primeiro token remoto; não mistura respostas.

## Phase 33 — Diagnósticos Android
- Painel mostra sucesso/falha/cancelamento, perfil rápido/aprofundado e duração da última geração.
- Exibe espera/fila e gerações ativas/pendentes, latência média/P95 e classe de erro sanitizada.
- Não mostra prompts, respostas ou mensagens brutas de exceção; telemetria é apenas em memória.

## Phase 34 — Sincronização de identidade das sessões
- O Android registra sessões locais vazias no Core remoto com o mesmo ID.
- Sessões criadas antes do pareamento são reconciliadas depois que o dispositivo se conecta.
- Repetir o registro do mesmo ID no mesmo dispositivo é idempotente e não apaga o título existente.
- IDs fornecidos pelo cliente são validados; valores reservados e traversal são rejeitados.
- Sincroniza metadados/identidade das sessões, não transfere mensagens ou histórico entre aparelhos.

## Validação automatizada
- Phase 31 CI #164: 90 testes backend, APK e Docker — PASS.
- Phase 32 CI #173: 95 testes backend, APK e Docker — PASS.
- Phase 33 CI #179: 90 testes backend, APK e Docker — PASS; auditoria posterior encontrou cinco testes Phase32 ausentes no artefato e eles foram incluídos novamente no patch Phase34.
- Phase 34 local: compileall, 96 testes e aplicação byte a byte contra o artefato Phase33 — PASS. Patch atualizado remove método Kotlin duplicado e restaura os cinco testes Phase32 ausentes; novo CI pendente.
- Nenhum teste autenticado no Moto G20, chamada real ao TurboRouter ou deploy Railway foi feito.

## Proteção
Preserve o volume myx-frs-data em /mnt/frs-data. O projeto Discord.bot está fora do escopo. Nunca coloque tokens, API Keys, códigos de pareamento, prompts ou conteúdo privado em commits/logs.
