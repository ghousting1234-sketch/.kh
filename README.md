# JARVIS GENESIS 3.2 — Neural Runtime Reliability

JARVIS GENESIS é um app Android nativo com API privada JARVIS Core. O nome oficial permanece **JARVIS GENESIS**.

## Entregas nas fases de runtime

- **2.8 / Phase 8:** diagnóstico real de disponibilidade de API/Ollama/modelo e reator holográfico animado desenhado em Canvas nativo.
- **2.9 / Phase 9:** streaming de tokens via SSE; texto surge progressivamente no chat.
- **3.0 / Phase 10:** botão Parar cancela o fluxo de rede e não salva respostas interrompidas como concluídas.
- **3.1 / Phase 11:** telemetria privada, agregada e limitada, sem armazenar prompts, respostas, IDs ou credenciais.
- **3.2 / Phase 12:** fila de inferência com limite configurável; sobrecarga é rejeitada imediatamente em vez de acumular esperas sem limite.

## Garantias e limites

A API expõe status real do daemon e do modelo. A telemetria fica na memória do processo, em janela de 64 eventos, e somente o endpoint autenticado a expõe. O limite padrão da fila é uma geração ativa e até duas solicitações aguardando; o limite pendente pode ser configurado entre 0 e 16 via `JARVIS_MAX_PENDING_REQUESTS`.

Streaming melhora a responsividade percebida, não acelera o cálculo do modelo. Limitar a fila protege memória/latência rejeitando excesso de carga, não aumenta capacidade de CPU/RAM. A qualidade continua limitada pelo modelo configurado e pelos recursos disponíveis.

## Infraestrutura protegida

As fases atuais continuam isoladas em branches e PRs de desenvolvimento. Não modificar `main`, Railway produção, o volume `myx-frs-data` em `/mnt/frs-data` nem o projeto separado `Discord.bot` sem instrução expressa.

APKs das fases 2.8, 2.9 e 3.0 são builds debug; não são assinados para distribuição release. Teste físico no Moto G20 ainda é obrigatório.


## Phase 13 — Streaming Progress Heartbeats

The authenticated streaming endpoint emits a progress event every 12 seconds while waiting for a model event. Android updates elapsed processing status separately from generated answer text. Progress payloads contain no prompt or model output. This improves feedback and helps avoid idle intermediary timeouts, but does not speed up Ollama inference.
