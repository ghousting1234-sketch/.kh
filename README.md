# JARVIS GENESIS 2.4 — Core privado

Este repositório é a implementação Android + o servidor privado do JARVIS GENESIS. O pacote-fonte usado no build fica em `.jarvis-payload/`; a camada de alterações fica em `.jarvis-overlay/`.

## Estado real desta implantação
- O serviço Railway existente `web` será reutilizado como JARVIS CORE.
- O serviço separado `Discord.bot` não faz parte deste projeto e não foi alterado.
- O volume anterior `myx-frs-data` permanece montado em `/mnt/frs-data`; as novas chaves, conversas e memórias do JARVIS ficam em `/mnt/frs-data/jarvis`. Não apagar esse volume.
- O modelo local inicial é `qwen2.5:0.5b` via Ollama, por limite de memória de 1 GB nesta conta. É um modelo aberto pré-treinado, não um modelo treinado do zero por nós.
- API, autenticação de dispositivos, geração de tokens e memória criptografada são componentes próprios do JARVIS.
- GitHub e Railway ainda exigem OAuth explícito. Files usa permissões Android; integração Roblox Studio requer uma ponte num computador com Studio.

## Segurança e pareamento
No primeiro boot, o Core cria a chave-mestra em `JARVIS_DATA_DIR/master.key` e um código de pareamento único. O código aparece nos logs como `JARVIS_FIRST_PAIRING_CODE`. Depois que um aparelho é vinculado, o código é girado. O APK recebe apenas o token daquele aparelho; a chave-mestra nunca é embutida no APK.

Não compartilhe o código de pareamento nem os tokens. Se perder o código, consulte os logs recentes do serviço Railway para obter o próximo código.

## Rotas
- `GET /health`
- `POST /v1/pair`
- `POST /v1/chat`
- `GET /v1/memory/search?q=...`
- `POST /v1/memory/remember`
- `DELETE /v1/memory`
- `GET /v1/connectors`
- `GET /v1/status`

## Deploy Railway
O Dockerfile da raiz instala o backend, inicia Ollama e a API FastAPI. O serviço usa a porta `8000`, healthcheck em `/health`, e armazena os dados do JARVIS em `/mnt/frs-data/jarvis`. O modelo fica no armazenamento efêmero do contêiner para não consumir o volume antigo de 500 MB; um novo deploy pode precisar baixar o modelo novamente.

A conta está no plano trial/free; a configuração atual não ativa upgrade pago. O limite máximo de memória permitido para esse serviço é 1 GB. O modelo 0.5B é menor e mais leve, mas suas respostas podem ser menos capazes que modelos grandes.

## APK conectado
O workflow compila o APK com o endereço HTTPS real `https://web-production-995f3f24.up.railway.app`. Depois que o Core ficar online, instale o artefato mais recente chamado `jarvis-genesis-2.4-connected-apk`.

## Privacidade
Conversas e memórias do servidor usam AES-GCM com chave persistida. O app guarda o token de dispositivo no Android Keystore. A voz é capturada apenas quando iniciada pelo usuário. O JARVIS não afirma ter executado comandos em conectores sem uma operação real autorizada e confirmada.
