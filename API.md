# JARVIS GENESIS — API reference (Phase 7)

Base URL is provided to Android at build time with `-PjarvisCoreUrl="https://YOUR-HTTPS-DOMAIN"`. Protected routes require `Authorization: Bearer <device_token>` and `X-Device-ID: <device_id>`. Never place tokens or pairing codes in source control, APK resources or logs.

## Pairing and keys

- `POST /v1/auth/pair` — canonical pairing route; accepts `pairing_code` and `device_id`.
- `POST /v1/pair` — legacy pairing alias kept for compatibility.
- `GET /v1/auth/keys`, `POST /v1/auth/keys`, `POST /v1/auth/keys/rotate`, `DELETE /v1/auth/keys/{key_id}` — revocable device-key lifecycle.

## Adaptive chat

`POST /v1/chat` accepts `{"device_id":"...","message":"..."}`. The Core classifies the message locally and returns:

```json
{
  "response": "Resposta do JARVIS",
  "engine": "qwen2.5:0.5b",
  "processing_mode": "fast",
  "elapsed_ms": 1250,
  "queue_wait_ms": 2,
  "max_tokens": 128
}
```

- `fast`: direct and short questions; compact context, 128 output-token budget, 30-second inference deadline.
- `deep`: code, debugging, planning, comparison, analysis or long messages; expanded context, 768 output-token budget, 300-second deadline.
- Ollama `keep_alive` is 10 minutes.
- Inference is serialized for the current single-slot deployment. If the bounded queue is full, the Core returns HTTP 429 and `Retry-After`.
- HTTP 504 means the selected generation deadline elapsed; 503 means Ollama is unavailable; 502 means the model returned an invalid response.
- Android waits up to 390 seconds, above the server's maximum 300-second profile deadline.

The profiles allocate different budgets; they do not alter model weights or guarantee that the small configured model is superior to other models.

## Reasoning plan

`POST /v1/reasoning/plan` is an authenticated planning endpoint accepting `goal` and up to 8 `constraints`. It returns validated `objective`, `steps`, `risks` and `completion_criteria`. It does not execute steps or invoke tools. The Android Mini Chat recognizes the `planejar:` prefix and routes it here.

## ZIP archive generation

`POST /v1/archives` creates a ZIP from explicitly supplied UTF-8 text files. Accepts 1–20 files, maximum 262144 characters per file and 1,500,000 UTF-8 bytes total. Paths must be relative, unique and traversal-free. The endpoint does not run shell commands or read/write arbitrary server files.

## Memory and history

- `GET /v1/memory/search?q=...` — keyword-overlap retrieval, not vector search.
- `POST /v1/memory/remember` — create memory.
- `DELETE /v1/memory/{memory_id}` and `DELETE /v1/memory` — delete individual/all remote memories.
- `DELETE /v1/history` — clear remote chat history; does not automatically delete Android-local logs.
- `GET /v1/status` and `GET /v1/connectors` — status/capability metadata, not OAuth implementation.

## Operational limits

Only Ollama is an active inference adapter. The configured model is pretrained; the project has not trained model weights. OAuth connectors, Roblox desktop bridge, arbitrary tool execution, signed release APK and physical Moto G20 acceptance remain separate work. CI success is not proof of production deployment or device runtime.


## TurboRouter (Phase 20)

- `GET /v1/device/turborouter` — paired-device status, without credentials.
- `POST /v1/device/turborouter/connect` — accepts `api_key` and `model_family` (`fable` or `opus`); validates by reading the model catalog only.
- `POST /v1/device/turborouter/model` — switches family using the already encrypted server-side key.
- `POST /v1/device/turborouter/disconnect` — returns to local Ollama and clears the external key from active provider configuration.
- The key must start with `sk`, is sent only over HTTPS and is stored using the existing AES-GCM encrypted configuration store. It is never returned to Android or written to audit logs.
- The provider selects a FABLE/OPUS model ID only when that exact ID is announced in the authenticated `/models` catalog; names and versions are never fabricated.
- `TURBOROUTER_BASE_URL` must be set to the exact documented HTTPS API base. No endpoint is assumed. The adapter currently expects OpenAI-compatible `GET /models` and `POST /chat/completions`; verify that contract against TurboRouter's official docs before enabling.
- Until the base URL is configured, the connect route fails closed with HTTP 503 and keeps the current provider unchanged. Catalog validation does not run model generation; actual online use may consume account credits or incur provider charges.
