# JARVIS GENESIS — Phase 31 development branch

O nome oficial continua sendo **JARVIS GENESIS**.

Esta branch implementa a primeira etapa do Master Roadmap: gerenciamento remoto de sessões e memórias por dispositivo.

## Phase 31 — Conversas e memória remota

- Cadastro de sessões remotas por dispositivo, sem substituir os IDs locais existentes.
- Listar, criar, renomear, limpar mensagens e excluir sessões autenticadas.
- Listar, criar, editar e excluir memórias remotas criptografadas.
- Nova aba **Memória** no Android para gerenciar memórias do Núcleo.
- Renomeação local de conversas e sincronização remota best-effort ao renomear/excluir.

## Base Phase30 preservada

A Phase30 corrige respostas remotas HTTP 200 vazias ou incompatíveis com fallback local antes de qualquer token ser transmitido. Falhas de autenticação não acionam fallback silencioso.

## Validação Phase31

- Backend: 90 testes passaram localmente.
- Android Gradle CI e Docker build: pendentes.
- Deploy Railway e teste autenticado no Moto G20: não realizados nesta branch.

## Recursos protegidos

Preserve o volume persistente `myx-frs-data` em `/mnt/frs-data`. O projeto separado Discord.bot não faz parte do JARVIS e não deve ser alterado. Nunca coloque `JARVIS_CONTROL_TOKEN`, API Keys, códigos de pareamento ou tokens em commits, APKs, HTML ou logs.
