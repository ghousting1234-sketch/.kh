# Phase 86 — OpenRouter gateway

- Adiciona preset OpenRouter no Control Center com endpoint oficial OpenAI-compatible `https://openrouter.ai/api/v1` e roteador inicial `openrouter/auto`.
- Reutiliza o adaptador OpenAI-compatible já existente para catálogo `/models`, chat `/chat/completions`, streaming e entrada multimodal suportada pelo modelo escolhido.
- Inclui `X-Title: JARVIS GENESIS` nas chamadas OpenRouter.
- Chave permanece no Control Center autenticado e no armazenamento criptografado do Core; não é gravada no APK ou repositório.
- Não ativa o perfil automaticamente: salvar, consultar catálogo, escolher ID existente, testar e aplicar são ações explícitas.
- Ollama permanece como fallback local. Nenhum teste live com credencial real foi realizado.
- Android 4.22.0 / versionCode 68.
- Validação local: 236 testes backend aprovados, incluindo dois testes específicos de contrato OpenRouter. CI/APK/Docker e teste físico Moto G20 pendentes.
