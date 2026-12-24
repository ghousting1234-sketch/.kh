# JARVIS GENESIS 2.7 — Adaptive Intelligence Engine

## Objetivo

Eliminar o perfil único de inferência que fazia perguntas curtas e tarefas complexas disputarem o mesmo orçamento de contexto e tempo. A classificação é determinística e local; não gasta uma chamada adicional ao modelo.

## Perfis

| Perfil | Quando usar | Contexto | Tokens máximos | Timeout de inferência |
|---|---|---:|---:|---:|
| fast | dúvidas diretas e curtas | até 2.048 tokens; 4 mensagens recentes; 800 chars de memória | 128 | 30 s |
| deep | análise, código, depuração, planejamento, comparação, mensagens longas | janela configurada (4.096 no deploy atual); histórico/memória completos dentro dos limites | 768 | 300 s |

O modo deep adiciona instruções para checar premissas, restrições, coerência e verificações, sem expor raciocínio privado passo a passo.

## Correções de timeout e saturação

- Android `readTimeout`: 390 s, maior que o limite máximo do Core.
- Core: fast 30 s; deep 300 s.
- Ollama: `keep_alive=10m` para evitar descarregamento imediato do modelo.
- Um slot de inferência é protegido por lock compartilhado no provider; requests em fila têm limite e recebem HTTP 429 + `Retry-After` em vez de acumular indefinidamente.
- HTTP 504 indica timeout do modelo; 503 indica serviço indisponível; 502 indica resposta inválida.
- O Core informa `processing_mode`, `elapsed_ms`, `queue_wait_ms` e `max_tokens` em `/v1/chat`.

## Otimização de contexto

A busca por memórias deixa de descriptografar até 5.000 memórias + 10.000 mensagens em cada chamada. Agora examina até 300 memórias e 200 mensagens recentes do usuário; o histórico conversacional normal continua sendo carregado pelo limite de contexto.

## Limitações

O deploy atual continua usando `qwen2.5:0.5b` pré-treinado e 1 GB de RAM. O orçamento deep permite mais contexto e uma resposta maior, mas não transforma o modelo pequeno em um modelo universalmente superior nem garante precisão. Uma versão futura pode avaliar um modelo melhor somente após medir memória e latência no recurso disponível.

## Testes

A suíte backend passa com 31 testes, incluindo classificação fast/deep, budgets, fila saturada, timeout do Ollama e regressões de API, pareamento, memória e ZIP.

## Pendências de aceitação

- GitHub Actions compilar o APK debug após reconstruir todas as fases.
- Validar Docker image do Core separadamente.
- Instalar e exercitar perguntas rápidas, análise profunda e fila no Moto G20 / Android 11.
- Não implantar na produção sem uma validação separada do contêiner e aprovação explícita.
