# Changelog

## Phase 9 — Streaming Neural Responses

- Ollama generation streams NDJSON chunks from `/api/chat`.
- Added an authenticated FastAPI `POST /v1/chat/stream` endpoint using Server-Sent Events.
- Android chat shows each text chunk as it arrives.
- Preserves adaptive fast/deep selection, timeout budgets, queue bounds and planning compatibility.
- Interrupted streams are not stored as completed exchanges.
- Adds provider, endpoint authentication, SSE event and interrupted-stream regression tests.

## Phase 8 — Neural health diagnostics + animated reactor

- Replaced the Core screen's static reactor display with a native animated Canvas renderer and active-generation state.
- Added accurate API/Ollama/model readiness indicators; device pairing no longer implies inference availability.
- Added separate `provider_reachable` and `model_installed` status in `/health` and `/v1/neural/status`.
- Added bounded retries for first-boot model downloads.
- Added regression tests for missing-model and provider-unreachable states.

## Phase 4 — Modular Neural Core

Implemented in the Phase 4 backend patch:
- Split inference provider, context assembly and request orchestration into dedicated modules.
- Added the ModelProvider protocol and normalized ModelReply.
- Added the OllamaProvider adapter with explicit health, timeout, HTTP error and response validation.
- Added validated environment configuration for model temperature, context window, history/memory bounds and timeouts.
- Added bounded context assembly; persisted system/developer roles are excluded.
- Encoded retrieved memory snippets as quoted data and explicitly marked them untrusted, not instructions.
- Added authenticated GET /v1/neural/status.
- Preserved POST /v1/chat and legacy Android pairing compatibility.
- Only persist completed chat turns after valid inference.
- Added provider, context, orchestration and settings tests while preserving all Phase 3 tests.

## Phase 3 — Private API hardening

- Device API key listing, creation, rotation and revocation.
- Persistent SQLite rate limiting.
- Metadata-only audit events and no pairing-code logging.
- Individual memory deletion and separate memory/history clearing.

## Still not implemented

- A separately trained language model or a second provider adapter.
- Semantic/vector memory and conversation session/export features.
- General tool executor with scoped permissions and confirmation.
- Real GitHub/Railway OAuth connectors and Roblox Studio desktop bridge.
- Overlay recovery and physical Moto G20 acceptance.
- Signed release APK.
