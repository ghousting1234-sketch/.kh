# JARVIS GENESIS — Plano de 12 evoluções e 19 fases

**Contagem do programa:** 12 evoluções (versões 2.3 a 3.4), distribuídas em 19 fases técnicas (8 a 26). Cada fase só passa a concluída com código, testes e build comprovados.

## 12 evoluções
| Evolução | Fases | Tema | Estado atual |
|---|---:|---|---|
| 2.3 | 1–2 | Hub Android, histórico local protegido e pareamento | Base existente |
| 2.4 | 3–4 | API privada e núcleo neural modular | Implementada na branch de desenvolvimento |
| 2.5 | 5–6 | Reasoning, Mini Chat e File Forge | Implementada na branch de desenvolvimento |
| 2.6 | 7 | Classificação adaptativa rápida/aprofundada | Implementada na branch de desenvolvimento |
| 2.7 | 8 | Saúde real do modelo e reator Canvas animado | CI aprovado; APK gerado |
| 2.8 | 9 | Streaming progressivo via SSE | CI aprovado; APK gerado |
| 2.9 | 10 | Cancelamento controlado da geração | CI aprovado; APK gerado |
| 3.0 | 11 | Telemetria privada de inferência | CI aprovado; APK gerado |
| 3.1 | 12 | Fila de inferência limitada | CI aprovado; APK gerado |
| 3.2 | 13 | Heartbeats durante espera por tokens | CI aprovado; APK gerado |
| 3.3 | 14 | Recuperação de cold-start e status de download | Implementação local; CI pendente |
| 3.4 | 15–19 | Sessões, memória, workspace, ferramentas autorizadas e release | Planejada |

## 19 fases técnicas
| Fase | Entrega | Estado |
|---:|---|---|
| 8 | Saúde real API/Ollama/modelo + reator animado | CI aprovado |
| 9 | Streaming de tokens SSE | CI aprovado |
| 10 | Cancelamento do stream e proteção do histórico | CI aprovado |
| 11 | Telemetria agregada e privada | CI aprovado |
| 12 | Fila limitada e rejeição rápida de sobrecarga | CI aprovado |
| 13 | Heartbeats de progresso em streams silenciosos | CI aprovado |
| 14 | Estado cold-start, timeout de inicialização e retry limitado | Implementação local; CI pendente |
| 15 | Sessões de conversa independentes | Planejada |
| 16 | Arquivo, busca, exportação e exclusão de sessões | Planejada |
| 17 | Memória semântica opcional com controles de exclusão | Planejada |
| 18 | Workspace isolado por projeto | Planejada |
| 19 | Registro de ferramentas com escopos mínimos | Planejada |

As próximas fases complementares — autorização, execução verificada, tarefas, conectores, workbench e release — serão implementadas dentro do marco 3.4, sem serem apresentadas como já prontas.

## Limites e segurança
- Streaming e heartbeats melhoram visibilidade e transporte; não aumentam velocidade ou inteligência do modelo.
- Uma fila limitada protege o serviço rejeitando carga excedente; não cria CPU/RAM.
- Ferramentas externas futuras exigem escopos mínimos, confirmação explícita e verificação do resultado real.
- CI verde não substitui teste físico no Moto G20 nem verificação de inferência em Railway.
- Não alterar `main`, Railway produção, volume `myx-frs-data` em `/mnt/frs-data` ou o projeto `Discord.bot` sem autorização explícita.
- O reator da fase 8 é desenhado em Canvas. Não há uma imagem externa original do JARVIS incorporada como arquivo até existir um arquivo-fonte validado.
