# JARVIS GENESIS Core — API privada

Esta API atende ao app Android JARVIS GENESIS. O modelo configurado pelo operador roda via Ollama; o app não incorpora credenciais de provedor externo.

## Autenticação

As rotas privadas exigem `Authorization: Bearer <device_token>` e `X-Device-ID: <device_id>`. O token é emitido por pareamento e o servidor armazena somente o HMAC. O app protege o token com Android Keystore.

- `POST /v1/auth/pair` — rota canônica de pareamento.
- `POST /v1/pair` — compatibilidade com Android 2.4.
- `GET /v1/auth/keys`, `POST /v1/auth/keys`, `POST /v1/auth/keys/rotate`, `DELETE /v1/auth/keys/{key_id}` — ciclo de vida de chaves.

O código de pareamento é de uso único, guardado em `pairing.code` com permissão restrita e não deve ser publicado. Um operador autorizado obtém o código conforme o mecanismo de implantação privado do serviço; nunca cole tokens/códigos em issues públicas.

## Motor adaptativo — Phase 7

`POST /v1/chat` classifica cada solicitação localmente sem uma chamada extra ao modelo:

- `fast`: perguntas diretas, até 128 tokens, histórico reduzido, 30 s para inferência.
- `deep`: análises, código, depuração, planejamento e mensagens longas, até 768 tokens, contexto completo, 300 s para inferência.

A resposta inclui `processing_mode`, `elapsed_ms`, `queue_wait_ms` e `max_tokens`. O Ollama mantém o modelo carregado por 10 minutos. Como a instância utiliza um único slot de inferência, chamadas são serializadas; a fila tem prazo limitado e retorna HTTP 429 + `Retry-After` quando saturada. Timeout de geração é HTTP 504, indisponibilidade é HTTP 503 e resposta malformada é HTTP 502.

O cliente Android aguarda até 390 s, acima do teto de 300 s do modo aprofundado. Aumentar o orçamento permite respostas mais extensas e cuidadosas, mas não muda os pesos do modelo nem garante superioridade sobre outros modelos.

## Rotas de conversação e raciocínio

- `POST /v1/chat` — conversa normal, com histórico e memória contextual limitados.
- `GET /v1/neural/status` — status autenticado do provedor e capacidades.
- `POST /v1/reasoning/plan` — recebe `goal` e `constraints`, chama o modelo, valida a resposta como `TaskPlan` e retorna etapas verificáveis. **Não executa ações nem acessa ferramentas.**
- `GET /v1/status` — status do dispositivo e contagens.

Exemplo:

```http
POST /v1/reasoning/plan
Authorization: Bearer <device_token>
X-Device-ID: <device_id>
Content-Type: application/json

{"goal":"organizar um projeto Android","constraints":["não alterar main"]}
```

## Arquivos ZIP

`POST /v1/archives` recebe uma lista de arquivos de texto explícitos e retorna `application/zip`. Limites atuais: 1–20 arquivos, até 262.144 caracteres por arquivo e até 1.500.000 bytes UTF-8 no total. Caminhos absolutos, `..`, nomes duplicados e caminhos inválidos são rejeitados. O ZIP é criado em memória; não há shell, escrita arbitrária no sistema de arquivos, nem leitura automática do disco.

O botão `ZIP` do Mini Chat Android exporta o histórico local criptografado para um ZIP legível, sob ação explícita do usuário. Isso é separado da rota genérica de criação de arquivos ZIP no servidor.

## Memória e histórico

- `GET /v1/memory/search?q=...`
- `POST /v1/memory/remember`
- `DELETE /v1/memory/{memory_id}`
- `DELETE /v1/memory`
- `DELETE /v1/history`

A memória atual usa correspondência textual por palavras-chave, não busca vetorial. Excluir o histórico remoto não apaga automaticamente o banco local Android.

## Provedor e limites

Somente o adaptador Ollama está ativo. O modelo é pré-treinado; o projeto não treinou os pesos. Qualidade e latência dependem do modelo configurado e dos recursos disponíveis. GitHub/Railway exigem OAuth real; Roblox Studio exige uma ponte em desktop.


## Control Center — Phase 16

The private administration interface is served at `/console`. It is a separate control plane from Android device authentication.

- Configure `JARVIS_CONTROL_TOKEN` as a Railway secret variable with at least 32 random characters. Without it, `/v1/control/*` fails closed with HTTP 503.
- Authenticate in the browser with `Authorization: Bearer <JARVIS_CONTROL_TOKEN>`. The token stays in page memory only and is cleared on logout/refresh.
- `/v1/control/overview` reports safe health and telemetry fields; it never returns provider keys.
- `PUT /v1/control/settings` validates and immediately applies bounded runtime parameters. Settings are AES-GCM encrypted in `control_config` within the existing SQLite database.
- `POST /v1/control/provider/test` checks `GET /models` only; it does not run model inference.
- `PUT /v1/control/provider` only activates a provider after its exact model ID appears in the provider catalog. The external API key is encrypted with the existing `master.key` and never returned to clients.
- Remote providers use OpenAI Chat Completions format, streaming SSE and optional `image_url` input. Model-specific multimodal support must be verified before enabling visual interpretation; listing a model is not proof of image capability.
- Switching to a remote provider may incur charges billed by that provider. It is never enabled automatically.

Supported runtime controls include temperature, context and history budgets, fast/deep timeout limits, bounded pending queue, output-token budgets and workload-classification thresholds. All values are server-validated.
