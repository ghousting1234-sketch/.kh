# FASE 5 — Reasoning Engine + Mini Chat

## Entregas

### Reasoning Engine
- Monta planos a partir de objetivo e restrições.
- Valida o JSON recebido do modelo com modelos Pydantic.
- Recusa respostas fora do schema.
- Marca etapas sensíveis (publicar, deploy, excluir, enviar, compartilhar, compra/pagamento, transferência e revogação) para confirmação.
- Não executa ações, não chama ferramentas e não altera o sistema.

### Mini Chat Android
- O botão de minimizar da central inicia um painel compacto de conversa em `OverlayService`.
- O painel reutiliza `ChatLogStore`, que criptografa mensagens via Android Keystore.
- A bolha pode ser movida e reabre o painel sem abrir `MainActivity`.
- Envio de mensagens e operações de arquivo ficam fora da thread principal.

### Exportação ZIP
- O botão ZIP gera localmente um arquivo com `chat-log.txt` e `manifest.json`.
- Android 10+ salva em `Downloads/JARVIS` via MediaStore.
- A API também oferece `POST /v1/archives` para compactar textos que o cliente forneceu explicitamente.
- Não há compactação arbitrária do armazenamento do telefone ou execução de comandos no servidor.

## Como vincular

O aplicativo usa `BuildConfig.JARVIS_CORE_URL` como URL base e guarda `device_token` cifrado. Na tela Ajustes, informe o código de pareamento de uso único. As rotas privadas exigem o bearer token e o cabeçalho `X-Device-ID`.

Para planejar pelo chat, digite `planejar: <objetivo>`. O app chama `POST /v1/reasoning/plan`; para chat normal, continua usando `POST /v1/chat`.

## Validação

A suíte backend cobre schema do plano, exigência de confirmação para ações sensíveis, autenticação, criação ZIP, path traversal, duplicatas e limite de tamanho. Build do APK e teste no dispositivo devem ser registrados separadamente; CI verde não significa aceite físico da sobreposição no Moto G20.


## Successor phase — File Forge 2.6

The next Android layer uses Storage Access Framework URIs, copies only explicitly selected files into an app-private AES-GCM vault, and writes ZIPs only to a user-selected destination. It does not alter the server archive endpoint or grant broad storage access. See `PHASE-6-FILE-FORGE.md`.
