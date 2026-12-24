# JARVIS GENESIS — Plano de 12 evoluções e 19 fases

**Programa:** 12 evoluções de produto (2.3 a 3.4), distribuídas em 19 fases técnicas (8 a 26). Uma entrega só é marcada como concluída depois de testes e build comprovados.

## As 12 evoluções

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
| 3.3 | 14 | Recuperação de cold-start e status de download | CI aprovado; APK 3.4 gerado |
| 3.4 | 15–26 | Visão autorizada, sessões, memória, workspace, ferramentas e release | Fase 15 implementada localmente; CI pendente |

## As 19 fases técnicas

| Fase | Entrega | Estado |
|---:|---|---|
| 8 | Saúde real da API/Ollama/modelo + reator animado | CI aprovado |
| 9 | Streaming de tokens por SSE | CI aprovado |
| 10 | Cancelamento do stream e proteção do histórico parcial | CI aprovado |
| 11 | Telemetria agregada, limitada e privada | CI aprovado |
| 12 | Fila limitada e rejeição rápida de sobrecarga | CI aprovado |
| 13 | Heartbeats de progresso em streams silenciosos | CI aprovado |
| 14 | Estado de cold-start, timeout e retry limitado | CI aprovado |
| 15 | Compartilhamento de tela com consentimento e modelo multimodal | Implementação local; CI pendente |
| 16 | Sessões de conversa independentes | Planejada |
| 17 | Busca, exportação e exclusão de sessões | Planejada |
| 18 | Memória semântica opcional e controles de exclusão | Planejada |
| 19 | Workspace isolado por projeto | Planejada |
| 20 | Registro de ferramentas com escopos mínimos | Planejada |
| 21 | Confirmação de permissões antes de ações externas | Planejada |
| 22 | Execução transacional com verificação do resultado | Planejada |
| 23 | Histórico e retomada de tarefas | Planejada |
| 24 | Conectores OAuth GitHub/Railway opcionais | Planejada |
| 25 | Workbench de desenvolvimento isolado | Planejada |
| 26 | Hardening, recuperação, APK release assinado e aceite Moto G20 | Planejada |

## Limites e segurança

- O compartilhamento de tela não concede acesso irrestrito ao celular; usa `MediaProjection` e consentimento explícito do Android.
- Quadros da tela são enviados por HTTPS, armazenados apenas em memória por 12 segundos e nunca gravados no histórico ou disco.
- Um modelo de texto não enxerga imagens. `OLLAMA_VISION_MODEL` precisa apontar para um modelo multimodal compatível e instalado.
- Streaming e heartbeats melhoram feedback, não velocidade ou capacidade do modelo. A fila limitada rejeita excesso, não cria CPU/RAM.
- CI verde não substitui teste físico no Moto G20 nem teste real no Railway.
- Não alterar `main`, Railway produção, volume `myx-frs-data` em `/mnt/frs-data` ou o projeto `Discord.bot` sem autorização explícita.
