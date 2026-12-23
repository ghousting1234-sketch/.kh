# JARVIS GENESIS — Plano de 12 evoluções e 19 fases

**Regra de status:** somente código com testes e build aprovados é concluído. PR aberta ou validação local não equivale a produção.

## Evoluções já construídas nesta sequência

| Evolução | Fase | Entrega | Evidência |
|---|---:|---|---|
| 2.8 | 8 | Saúde real do modelo + reator Canvas animado | 36 testes + CI + APK |
| 2.9 | 9 | Streaming de respostas SSE | 41 testes + CI + APK |
| 3.0 | 10 | Cancelamento de geração | CI + APK |
| 3.1 | 11 | Telemetria neural agregada e privada | 42 testes + CI + APK |
| 3.2 | 12 | Fila de inferência com limite | 43 testes + CI + APK |
| 3.3 | 13 | Heartbeats de progresso durante streaming | 44 testes locais; CI pendente |

## As 12 evoluções / 19 fases de implementação

Os próximos itens são plano, não funcionalidades prometidas como prontas. Os itens 1–6 correspondem às fases 8–13 já executadas ou em validação; os itens 7–19 são as próximas entregas:

| # | Evolução | Fase | Objetivo | Estado |
|---:|---|---:|---|---|
| 1 | Neural Health | 8 | Diagnóstico real de API/Ollama/modelo e reator animado | CI aprovado |
| 2 | Streaming | 9 | Tokens progressivos por SSE | CI aprovado |
| 3 | Streaming Controls | 10 | Cancelar geração sem gravar resposta parcial | CI aprovado |
| 4 | Neural Telemetry | 11 | Latência, fila e falhas sem conteúdo privado | CI aprovado |
| 5 | Bounded Queue | 12 | Limitar concorrência e rejeitar sobrecarga cedo | CI aprovado |
| 6 | Runtime Feedback | 13 | Heartbeat de progresso durante espera por tokens | CI pendente |
| 7 | Cold Start Recovery | 14 | Distinguir download, inicialização e inferência; recuperação com backoff | Planejada |
| 8 | Session Core | 15 | Sessões independentes e troca de conversa confiável | Planejada |
| 9 | Session Archive | 16 | Busca/exportação/remoção de históricos por sessão | Planejada |
| 10 | Semantic Memory | 17 | Memória semântica opcional com exclusão verificável | Planejada |
| 11 | Project Workspace | 18 | Workspace de projeto com inspeção seletiva e isolamento | Planejada |
| 12 | Tool Registry | 19 | Registro de ferramentas com escopos mínimos | Planejada |
| 13 | Permission Gate | 20 | Confirmação de ações externas e política de permissões | Planejada |
| 14 | Verified Execution | 21 | Execução transacional e confirmação do resultado real | Planejada |
| 15 | Task History | 22 | Histórico e retomada segura de tarefas | Planejada |
| 16 | Connectors | 23 | OAuth/conectores GitHub e Railway opcionais | Planejada |
| 17 | Developer Workbench | 24 | Gerar, testar e empacotar projetos em ambiente isolado | Planejada |
| 18 | Reliability & Privacy | 25 | Testes de bateria/rede, auditoria e hardening | Planejada |
| 19 | Release & Recovery | 26 | APK release assinado, recuperação e aceite Moto G20 | Planejada |

## Limites técnicos e proteção

- Streaming e heartbeats melhoram feedback/transportes, não velocidade ou inteligência do modelo.
- Uma fila limitada protege o serviço rejeitando excesso de solicitações; não aumenta CPU/RAM.
- Ferramentas futuras devem ter escopos mínimos, confirmação do usuário e verificação da resposta real.
- CI verde não substitui teste físico no Moto G20 nem teste de inferência em Railway.
- Não alterar `main`, Railway produção, volume `myx-frs-data` em `/mnt/frs-data` ou projeto `Discord.bot` sem autorização explícita.
- O reator nesta fase é desenhado em Canvas; imagem externa existente do JARVIS ainda não foi adicionada, pois não há arquivo de imagem original validado no branch.
