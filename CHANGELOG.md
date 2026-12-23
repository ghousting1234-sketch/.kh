# Changelog

## 3.0.0 — Phase 10: Controlled Streaming Cancellation

- Added a user-operated `Parar` control for active streaming responses.
- Disconnects the HTTP connection and interrupts the worker thread.
- Cancels active streaming generation when the Android Activity is destroyed.
- Does not persist interrupted partial output as a completed assistant turn.
- Keeps the `planejar:` structured non-streaming path compatible; its stop control is disabled.

## Phase 9 — Streaming Neural Responses

- Ollama generation streams NDJSON tokens to the authenticated FastAPI SSE endpoint.
- Android app displays answer chunks as they arrive instead of waiting for full completion.
- Keeps model queue and adaptive fast/deep budgets; planner remains compatible.
- Interrupted streams do not persist incomplete exchanges.
- Adds provider, SSE auth/contract and interrupted-stream regression tests.

## 2.8.0 — Phase 8: Neural Health + Animated Reactor

- Replaced the static reactor image in the Core screen with a native animated Canvas view, including a live processing state.
- Android checks `/health` and distinguishes API, Ollama and model readiness.
- Health requests use short timeouts; model pull retries transient startup failures.

