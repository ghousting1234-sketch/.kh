# JARVIS GENESIS — API reference (Phase 5)

Base URL is provided to Android at build time with `-PjarvisCoreUrl="https://YOUR-HTTPS-DOMAIN"`. Protected routes require `Authorization: Bearer <device_token>` and `X-Device-ID: <device_id>`. Never place tokens or pairing codes in source control, APK resources or logs.

## Pairing and keys

- `POST /v1/auth/pair` — canonical pairing route; accepts `pairing_code` and `device_id`.
- `POST /v1/pair` — legacy pairing alias kept for Android 2.4 compatibility.
- `GET /v1/auth/keys`, `POST /v1/auth/keys`, `POST /v1/auth/keys/rotate`, `DELETE /v1/auth/keys/{key_id}` — revocable device-key lifecycle. Raw keys are only returned when created.

## Chat and reasoning

- `POST /v1/chat` — protected standard chat. Request: `{"device_id":"...","message":"..."}`. Conversation history and retrieved memory are bounded before inference.
- `GET /v1/neural/status` — protected readiness, provider and supported capability list. It does not expose secrets.
- `POST /v1/reasoning/plan` — protected planning endpoint. Request:
  ```json
  {
    "goal": "Organizar um projeto Android e verificar se o APK compila",
    "constraints": ["Não alterar a branch main"]
  }
  ```
  `goal` is 4–6000 characters. Up to 8 constraints are accepted, each up to 500 characters and 3000 characters total. Returns `objective`, up to 8 `steps` with `title`, `action`, `verification`, `requires_confirmation`, plus `risks` and `completion_criteria`. The server validates the model response with Pydantic. Consequential steps are flagged for confirmation. The planner never executes steps or invokes tools.
- The Android Mini Chat recognizes the prefix `planejar:` and routes that message to `/v1/reasoning/plan`; ordinary messages continue to `/v1/chat`.

## ZIP archive generation

- `POST /v1/archives` — protected endpoint that creates a ZIP from explicitly supplied UTF-8 text files. Request:
  ```json
  {
    "files": [
      {"path": "docs/README.txt", "content": "Texto do arquivo"},
      {"path": "src/example.py", "content": "print('Olá')"}
    ]
  }
  ```
  Accepts 1–20 files, maximum 262144 characters per file and 1,500,000 UTF-8 bytes total. Paths must be relative, unique and traversal-free. Response is `application/zip`, named `jarvis-export.zip`, with `X-Archive-SHA256` and `Cache-Control: no-store`. Archive data is assembled in memory; the endpoint does not run shell commands or read/write arbitrary server files.
- The Android panel's `ZIP` button separately exports up to 500 recent local chat messages as `chat-log.txt` plus `manifest.json` in `Downloads/JARVIS/`. It is not a phone-wide folder compressor. Exported ZIP is readable text; protect it.

## Memory and history

- `GET /v1/memory/search?q=...` — keyword-overlap retrieval, not vector search.
- `POST /v1/memory/remember` — create memory.
- `DELETE /v1/memory/{memory_id}` and `DELETE /v1/memory` — delete individual/all remote memories.
- `DELETE /v1/history` — clear remote chat history; does not automatically delete Android-local logs.
- `GET /v1/status` — device and storage counts.
- `GET /v1/connectors` — capability/status registry; this is not OAuth implementation.

## Operational limits

Only Ollama is implemented as a real model adapter. The configured model is pretrained; the project has not trained model weights. OAuth connectors, Roblox desktop bridge, arbitrary tool execution, file-picker archive import, signed release APK and physical Moto G20 acceptance are separate work. A green CI build does not prove production deployment or device runtime behavior.
