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
- `POST /v1/device/turborouter/connect` — accepts `api_key` and `model_family` (`fable` or `opus`); configures the fixed TurboRouter endpoint without a catalog request or billable test generation.
- `POST /v1/device/turborouter/model` — switches family using the already encrypted server-side key.
- `POST /v1/device/turborouter/disconnect` — returns to local Ollama and clears the external key from active provider configuration.
- The key must start with `sk`, is sent only over HTTPS and is stored using the existing AES-GCM encrypted configuration store. It is never returned to Android or written to audit logs.
- Fixed base: `https://turborouter.net/v1`; generation uses `POST /chat/completions` with `Authorization: Bearer <API_KEY>`.
- FABLE uses `claude-fable-5`; OPUS is configured as `claude-opus-5` pending confirmation of that exact provider model ID.
- Connection does not call `GET /models` or generate a test completion. Actual online chat sends requests to the provider and may consume account credits.

## Conversation sessions and remote memory (Phase 31)

All routes below require the paired device bearer token and `X-Device-ID`. Records are scoped to the authenticated device; session message bodies and memory bodies remain encrypted at rest.

- `GET /v1/sessions?limit=50` — lists only the caller's conversation metadata and message counts.
- `POST /v1/sessions` — creates a new remote session with a server-generated opaque ID and optional title.
- `PATCH /v1/sessions/{session_id}` — renames a session owned by the caller.
- `DELETE /v1/sessions/{session_id}/messages` — clears messages while preserving session metadata.
- `DELETE /v1/sessions/{session_id}` — deletes one session and its messages. Reserved `default` and `legacy` sessions must be cleared through the messages route instead.
- Existing chat and streaming requests register the client-provided session ID automatically, so older Android session IDs continue to work.
- `GET /v1/memory?limit=50&tag=...` — lists and decrypts only the caller's saved memories.
- `PUT /v1/memory/{memory_id}` — edits one memory owned by the caller.
- Existing `POST /v1/memory/remember`, `DELETE /v1/memory/{memory_id}` and `DELETE /v1/memory` remain available.

Android Phase 31 adds the Memory tab for remote memory create/list/edit/delete, local conversation rename, and best-effort remote synchronization when a local conversation is deleted. Remote sync errors are shown to the user instead of being reported as success.

The remote session create/list API is available to clients; current Android chat requests register sessions automatically on first message. Empty local sessions created but never sent are not yet synchronized automatically. Physical Moto G20 validation is still required.

## Canonical provider response contract (Phase 32)

The OpenAI-compatible adapter (used by TurboRouter) validates provider output before the Neural Core can display or persist it:

- Non-streaming HTTP 200 responses must be JSON objects containing a non-empty `choices[0].message` and usable text. Text may be a string or supported `text`/`output_text` content parts. A textual `refusal` is accepted when ordinary content is absent.
- Empty, null, malformed, or structurally incompatible HTTP 200 bodies raise an explicit invalid-response error. An HTTP success status alone is not treated as a successful generation.
- Streaming parses Server-Sent Events, supports multiple `data:` lines per event, ignores usage-only events, and requires the terminal `data: [DONE]` marker.
- End-of-stream without `[DONE]` is treated as truncated, even after partial tokens. The stream reports an error and the incomplete exchange is not persisted.
- Local fallback may begin only before the first remote token. Once remote content has been emitted, the server never starts a second answer that could be concatenated with the partial one.
- Tool/function-call payloads are not executed. The adapter accepts visible text/refusal output only; tool execution remains a separate, permissioned roadmap item.

Malformed content-part shapes, non-string text/refusal values and invalid SSE chunks are rejected rather than silently skipped. These checks validate the adapter contract with deterministic fixtures. They do not prove that a particular TurboRouter model ID or live account is available, nor replace a physical Moto G20 test.

## Diagnostics shown in Android (Phase 33)

Authenticated `GET /v1/neural/status` includes a bounded, in-memory `telemetry` object:
- `window_size`, `successes`, `failures`, `cancellations`.
- `average_generation_ms`, `p95_generation_ms`, `last_generation_ms`.
- `last_queue_wait_ms`, `pending_generations`, `active_generations`, `max_pending_requests`.
- `last_outcome`, `last_mode`, and `last_error_type` (exception class only).

The Android status panel displays last outcome, fast/deep mode, generation duration, queue state and a sanitized exception class. It never displays prompt/answer content or raw exception text. Metrics are process-memory diagnostics, not durable analytics or a quality benchmark.

## Idempotent client session registration (Phase 34)

`POST /v1/sessions` accepts optional `session_id` from an authenticated paired device. If omitted, the server generates an opaque ID as before. If supplied, the ID must match the restricted ASCII pattern `[A-Za-z0-9_-]{1,64}` and may not be the reserved `default` or `legacy` value. Repeating the same ID for the same device is idempotent: the existing title and message count are returned without overwriting metadata. The same ID may belong to different devices without cross-device access.

The Android client registers local session IDs when creating new chats and reconciles previously created local sessions after pairing. This synchronizes session metadata/identity only; message bodies remain device-scoped and are not copied between devices.


## Projects and project-scoped memory (Phase 35)

All routes require the paired device bearer token and `X-Device-ID`. Project IDs and their records are scoped to the authenticated device.

- `GET /v1/projects?limit=100` — list projects, memory opt-in state, linked-session count and project-memory count.
- `POST /v1/projects` — create a project with `name`, optional `project_id`, and `memory_enabled` (defaults to `false`).
- `PATCH /v1/projects/{project_id}` — update its name and/or explicitly enable or disable contextual project memory.
- `DELETE /v1/projects/{project_id}` — delete project-scoped memories and unlink its conversations. Encrypted chat history and device-global memories are preserved.
- `PUT /v1/sessions/{session_id}/project` — attach a session to a project using `{"project_id":"..."}`; send JSON null to return it to global scope.
- `GET /v1/memory?project_id=...&kind=...&tag=...` — filter saved memories by project/type/tag.
- `POST /v1/memory/remember` accepts optional `project_id` and `kind`.
- `PUT /v1/memory/{memory_id}` edits the record and can change its `project_id`/ `kind`; omitted fields preserve existing values, explicit null project_id moves the record to global scope.
- `GET /v1/memory/search?q=...&project_id=...` retrieves global memories and, only when opted in, memories scoped to the selected project.

Memory `kind` is one of `fact`, `preference`, `decision`, `requirement` or `task`. Existing memories migrate additively as global `fact` records. Message and memory bodies remain encrypted at rest.

Each project defaults to `memory_enabled=false`. With it disabled, project memories and cross-session project recall are not injected into the model; the active session's ordinary transcript still works. With it enabled, the Core may retrieve project memories and prior user turns from conversations linked to the same project. Global memories remain available in either mode. Explicit remember requests within a project session are saved in that project. Disabling memory pauses retrieval without deleting records. Chat, streaming and reasoning plans derive their project scope from the active session metadata.


## Research workspaces and evidence ledger (Phase 37)

All routes require the paired device bearer token and `X-Device-ID`. Workspaces and source records are scoped to the authenticated device. Workspace titles/questions and source metadata (title, URL, publication date, notes and type) are encrypted at rest.

- `GET /v1/research?limit=50&project_id=...` — list this device's research workspaces. Optional `project_id` filters to a project owned by this device.
- `POST /v1/research` — create a workspace with `title`, `question` and optional `project_id`.
- `GET /v1/research/{research_id}` — read one workspace and its source ledger.
- `POST /v1/research/{research_id}/sources` — add a manually supplied reference with `title`, public HTTPS `url`, optional ISO `published_at`, `notes` and `source_type` (`primary`, `secondary`, `official`, `academic`, `news`, `documentation`, `other`).
- `DELETE /v1/research/{research_id}/sources/{source_id}` — remove one reference.
- `DELETE /v1/research/{research_id}` — delete the workspace and its references.

**Evidence trust boundary:** Phase 37 does not crawl, open, scrape or independently verify supplied URLs. Every new reference is server-marked `verification_status=user_added_unverified`; this field cannot be chosen by the client. The UI must keep that status visible and must not present a manually supplied source as a page consulted by JARVIS. HTTPS URL validation rejects embedded credentials, local hostnames and private/special IP literals, but is input validation only, not proof that a host is trustworthy or the page content is genuine. A future search connector must fetch the page, record retrieval time and evidence, and only then be allowed to mark a source verified.

If a linked project is deleted, its research workspaces are preserved but detached from the deleted project. Deleting a research workspace removes only its own source records. Audit logs record IDs and source type only; they do not contain source URLs, notes or research questions.


## Task plans and supervised approval (Phase 38)

All routes below require the paired device bearer token and `X-Device-ID`. Plans are scoped to the authenticated device; an optional project/session must belong to that device. If a session is linked to a project, a plan created against that session inherits the same project scope and cannot override it.

- `GET /v1/task-plans?limit=50&project_id=...` — list plan metadata for this device.
- `POST /v1/task-plans` — create a draft with `title`, `objective`, 1–30 `steps`, and optional `project_id`/`session_id`. Each step has `title`, optional `details` and `depends_on` (zero-based prior step indices only).
- `GET /v1/task-plans/{plan_id}` — read the encrypted plan payload for the paired device. Each step is reported as `status=not_executed`.
- `POST /v1/task-plans/{plan_id}/request-approval` — move `draft` to `awaiting_approval`.
- `POST /v1/task-plans/{plan_id}/approve` — requires the exact confirmation phrase `APROVAR PLANO`; records approval metadata and moves to `approved`.
- `POST /v1/task-plans/{plan_id}/reject` — reject a plan awaiting approval.
- `POST /v1/task-plans/{plan_id}/cancel` — cancel a non-terminal plan.

State transitions are guarded in the database to prevent concurrent or repeated state changes. Dependencies must be unique non-negative strict integers pointing only to earlier steps; this construction makes the plan graph acyclic. Plan payloads are encrypted at rest, and audit events contain IDs/state/count only.

**Execution boundary:** Phase 38 is a planner/approval ledger, not an executor. There is no shell, plugin, tool, HTTP-action or Android automation runner attached to these plans. Approving a plan only records approval; API responses always report `execution_started=false`, and every step remains `not_executed`. External/destructive actions require a separately implemented and permissioned executor in a future phase.
