# JARVIS GENESIS 3.4 — Cold-start Recovery

Projeto Android nativo com API privada FastAPI. A identidade oficial permanece **JARVIS GENESIS**.

## Fase 14 — recuperação de inicialização
- A inicialização do Core registra estados atômicos de espera do Ollama, verificação, download, validação e falha.
- `/health` diferencia disponibilidade da API de prontidão real do modelo.
- Espera de inicialização e retries do download são limitados.
- O app atualiza automaticamente o estado a cada 15 segundos enquanto o painel Settings está visível.
- O executor de health é separado do executor de chat para não ficar atrás de uma geração demorada.

## Builds e validação
- Fases 8–13 têm CI e APK debug publicados.
- Fase 14: 46 testes backend, compilação Python e sintaxe do inicializador aprovados localmente; GitHub Actions Android build pendente.
- Teste físico no Moto G20 e teste live de inferência no Railway continuam pendentes.
- APKs atuais são builds debug, sem assinatura release.

Não há deploy de produção nesta branch. Preserve o volume `myx-frs-data` em `/mnt/frs-data`; não altere `main` nem o projeto separado `Discord.bot`.
