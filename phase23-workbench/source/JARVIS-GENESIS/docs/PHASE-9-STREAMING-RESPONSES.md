# Phase 9 — Streaming Neural Responses

## Implemented in development source

- Ollama `/api/chat` is called with `stream: true` for streaming requests.
- The provider parses NDJSON chunks and yields text as soon as Ollama emits it.
- Fast/deep workload classification, context limits, token budgets, queue limits and the shared inference lock remain active.
- FastAPI exposes an authenticated `POST /v1/chat/stream` endpoint using Server-Sent Events.
- The Android client reads SSE on its worker thread and updates the current assistant response incrementally.
- Planning requests keep their validated JSON workflow and continue using the existing non-streaming response path.
- Partial output is never saved as a completed exchange. History persistence occurs only after a successful terminal `done` event.
- Timeout, provider, busy-queue and malformed-stream failures are returned as explicit SSE error events.

## Validation

- Provider NDJSON chunk tests pass.
- SSE endpoint authentication and event contract tests pass.
- Interrupted generation test confirms partial text is not persisted.
- Full backend test suite: 41 tests pass.
- Android Kotlin compilation remains subject to the Phase 9 GitHub Actions build.

## Limits

Streaming improves perceived responsiveness and can prevent a long, otherwise successful generation from appearing silent. It does not make the model compute faster, eliminate cold-start delay, or guarantee that a stalled Ollama process will recover. The configured per-read timeout and server generation deadline still apply.
