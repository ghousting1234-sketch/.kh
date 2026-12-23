# Changelog

## Phase 3 — Private API hardening (development branch)

Implemented in the backend patch:
- Canonical POST /v1/auth/pair route while preserving POST /v1/pair compatibility for APK 2.4.
- Per-device API key records with create/list/rotate/revoke operations.
- Revocation checks on every authenticated request.
- One-time migration of existing device tokens into the revocable key table.
- Persistent SQLite rate limiting for pairing and per-device API requests.
- Pairing code is no longer printed in logs.
- Metadata-only audit records for key and memory lifecycle operations.
- Individual memory deletion and separate all-memory / chat-history deletion routes.
- Seven backend tests covering the new lifecycle and deletion behavior.

## Existing Android 2.4 capabilities

- Native Kotlin Hub with Núcleo, Ajustes and Conversa.
- Reactor image and navy/cyan theme.
- User-initiated speech recognition and text-to-speech.
- User-started floating bubble foreground service.
- Local conversation storage encrypted with Android Keystore.
- JARVIS-owned FastAPI Core, Ollama adapter and encrypted server-side memory.
- GitHub Actions debug APK pipeline.

## Still not implemented

- Android UI for API key management and remote deletion.
- Owner-controlled pairing-code retrieval flow.
- Distributed rate limiting/atomic pairing for multiple server replicas.
- Semantic memory/embeddings and conversation sessions/export.
- GitHub/Railway OAuth connectors and Roblox Studio desktop bridge.
- Task planner, controlled tool executor, Forge and Guardian.
- Overlay restoration/stop action and real Moto G20 acceptance test.
- Signed release APK.
