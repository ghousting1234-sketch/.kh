# JARVIS GENESIS — Phases 31–33 development branch

O nome oficial continua sendo **JARVIS GENESIS**.

Esta branch materializa módulos selecionados do Master Roadmap, preservando a base existente e mantendo o deploy de produção separado.

## Phase 31 — Conversas e memória remota

- Cadastro de sessões remotas por dispositivo, sem substituir os IDs locais existentes.
- Listar, criar, renomear, limpar mensagens e excluir sessões autenticadas.
- Listar, criar, editar e excluir memórias remotas criptografadas.
- Nova aba **Memória** no Android para gerenciar memórias do Núcleo.
- Renomeação local de conversas e sincronização remota best-effort ao renomear/excluir.

## Phase 32 — Contrato de resposta do Neural Core

- Normalização de respostas textuais e de blocos text/output_text de payloads multimodais; suporte a texto de recusa.
- Rejeição explícita de HTTP 200 com JSON ausente, vazio ou incompatível.
- Partes de texto, campos de recusa e eventos SSE malformados são rejeitados, não ignorados silenciosamente.
- Parser SSE com suporte a eventos data multilinha e usage-only; exige [DONE] para concluir.
- EOF antecipado invalida o stream; fallback local só pode começar antes do primeiro token remoto.

## Phase 33 — Diagnóstico de geração no Android

- Painel mostra resultado da última geração, perfil rápido/aprofundado, duração e classe técnica da falha.
- Mostra gerações ativas/pendentes e estado da fila junto das métricas média/P95.
- Texto de prompt/resposta e mensagens brutas de exceção não são exibidos na telemetria.
- A telemetria segue limitada em memória e não é apresentada como analytics persistente.

## Validação automatizada

- Phase 31 CI #164: 90 testes backend, APK debug e imagem Docker — PASS.
- Phase 32 CI #173: 95 testes backend, APK debug e imagem Docker — PASS.
- Phase 33: 95 testes backend locais PASS; APK/Docker aguardando novo CI.
- Deploy Railway e teste autenticado no Moto G20: não realizados nesta branch.

## Recursos protegidos

Preserve o volume persistente myx-frs-data em /mnt/frs-data. O projeto separado Discord.bot não faz parte do JARVIS e não deve ser alterado. Nunca coloque JARVIS_CONTROL_TOKEN, API Keys, códigos de pareamento ou tokens em commits, APKs, HTML ou logs.
