# JARVIS GENESIS — Architecture (Phase 3 source)

Snapshot: 22 December 2026 (BRT). Base repository: ghousting1234-sketch/.kh. Development branch: jarvis-genesis/phase-3-private-api. Android package: com.jarvis.genesis, version 2.4.0.

## Source packaging

The root repository stores the original source archive as XZ data split across .jarvis-payload/part-00.b64 through part-15.b64. The root Dockerfile and GitHub Actions workflow reconstruct this source and apply two patches in order:
1. .jarvis-overlay/updates.patch.xz — existing source overlay.
2. .jarvis-overlay/phase3.patch.xz.b64 — private API hardening changes.

The Base64/XZ packaging is not encryption or source protection. The repository is public.

## Android app

The app remains the native Kotlin 2.4.0 implementation:
- MainActivity: Hub with Núcleo, Ajustes and Conversa panels; reactor visual; user-initiated speech input and text-to-speech.
- OverlayService: user-started foreground overlay bubble using WindowManager and TYPE_APPLICATION_OVERLAY.
- CoreApiClient: existing /health, /v1/pair and /v1/chat calls.
- ChatLogStore and SecretStore: AES-GCM local storage backed by Android Keystore.

The app was not changed in Phase 3. It still uses legacy /v1/pair, which remains supported. Android key management and remote history deletion UI are not connected yet. Physical Moto G20 overlay/chat validation is still pending.

## Private Core API

The backend remains a FastAPI service in server/app/main.py, with a local Ollama adapter, SQLite storage and AES-GCM message/memory encryption.

Phase 3 adds:
- A canonical POST /v1/auth/pair route while preserving POST /v1/pair for Android 2.4 compatibility.
- A device_keys table that stores HMAC token digests, not raw API keys.
- Per-device key listing, creation, rotation and revocation.
- A migration that transfers existing devices.token_hash values into device_keys on database initialization, preserving existing enrollments.
- SQLite-backed rate_limits for pairing attempts and authenticated per-device requests.
- Metadata-only audit_events for key/memory lifecycle operations.
- Pairing code is no longer printed in app logs; it is kept in pairing.code with restrictive file permissions.
- Individual memory deletion and separate DELETE /v1/memory vs DELETE /v1/history semantics.

Current default limits are five active keys per device and 120 authenticated requests per minute. Pairing allows six attempts per ten-minute window per source address. Limits are configurable with environment variables.

The rate limiter is persisted in SQLite and suited to the current single-service deployment. A distributed store and cross-worker atomic pairing are still needed before horizontal scaling.

## Current model

The production Dockerfile configures Ollama with qwen2.5:0.5b. This is an open model adapter, not a model trained from scratch. Railway currently allocates around 1 vCPU and 1 GB RAM, which constrains inference quality and speed.

## Deployment scope

- Railway project: soothing-cooperation.
- Production service: web.
- Healthcheck: /health.
- Existing persistent volume myx-frs-data mounted at /mnt/frs-data.
- JARVIS data path: /mnt/frs-data/jarvis.
- Separate Discord.bot project and service remain outside this branch.
- This Phase 3 branch was tested in GitHub Actions but has not been merged to main or deployed to Railway.

## Still target-state, not implemented

Real GitHub/Railway OAuth connectors, Roblox desktop bridge, semantic memory, sessions/export, task planning, controlled tool execution, Forge, Guardian, Android remote key management, release signing and physical-device acceptance remain future work.
