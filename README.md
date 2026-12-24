# JARVIS GENESIS — Phase 31–32 development branch

O nome oficial continua sendo **JARVIS GENESIS**.

Esta branch começa a materializar o Master Roadmap em módulos testáveis, preservando a base existente e mantendo o deploy de produção separado.

## Phase 31 — Conversas e memória remota

- Cadastro de sessões remotas por dispositivo, sem substituir os IDs locais existentes.
- Listar, criar, renomear, limpar mensagens e excluir sessões autenticadas.
- Listar, criar, editar e excluir memórias remotas criptografadas.
- Nova aba **Memória** no Android para gerenciar memórias do Núcleo.
- Renomeação local de conversas e sincronização remota best-effort ao renomear/excluir.

## Phase 32 — Contrato de resposta do Neural Core

- Normalização de texto em respostas OpenAI-compatible, incluindo blocos textuais de conteúdo multimodal e mensagens de recusa.
- Rejeição explícita de HTTP 200 com JSON ausente, vazio ou incompatível.
- Parser SSE que trata eventos multi-linha e eventos de uso sem escolhas.
- Streaming só é considerado concluído após o marcador [DONE]; EOF antecipado invalida a resposta.
- Fallback local permanece restrito a falhas antes do primeiro token remoto; respostas parciais não são misturadas nem persistidas.

## Validação automatizada

- Backend: 95 testes passaram localmente após Phase 32.
- Compilação do APK e imagem Docker: Phase 31 passou no GitHub Actions; Phase 32 aguardando novo CI.
- Deploy Railway e teste autenticado no Moto G20: não realizados nesta branch.

## Recursos protegidos

Preserve o volume persistente myx-frs-data em /mnt/frs-data. O projeto separado Discord.bot não faz parte do JARVIS e não deve ser alterado. Nunca coloque JARVIS_CONTROL_TOKEN, API Keys, códigos de pareamento ou tokens em commits, APKs, HTML ou logs.
