# JARVIS GENESIS — Architecture (Phase 4 Neural Core)

Snapshot: Phase 4 development branch. Base repository: ghousting1234-sketch/.kh. Development branch: jarvis-genesis/phase-4-neural-core. Android package: com.jarvis.genesis, version 2.4.0.

## Source packaging

The root repository stores the original source archive as XZ data split across .jarvis-payload/part-00.b64 through part-15.b64. Root Dockerfile and GitHub Actions reconstruct the archive and apply, in order:
1. .jarvis-overlay/updates.patch.xz — initial source overlay.
2. .jarvis-overlay/phase3.patch.xz.b64 — private API hardening.
3. .jarvis-overlay/phase4.patch.xz.b64 — modular Neural Core.

Base64/XZ packaging is not encryption or source protection. The repository is public.

## Android app

The app remains the native Kotlin 2.4.0 implementation:
- MainActivity: Hub with Núcleo, Ajustes and Conversa; reactor visual; user-initiated voice input and text-to-speech.
- OverlayService: user-started foreground overlay bubble using WindowManager and TYPE_APPLICATION_OVERLAY.
- CoreApiClient: existing /health, /v1/pair and /v1/chat calls.
- ChatLogStore and SecretStore: AES-GCM local storage backed by Android Keystore.

The Android source was not changed in Phase 4. The app still uses legacy /v1/pair, which remains supported. Android key management and remote history deletion UI are not connected. Physical Moto G20 overlay/chat validation is still pending.

## Private Core API

The backend is FastAPI with SQLite storage and AES-GCM message/memory encryption. Phase 3 added revocable device keys, persistent rate limits, metadata audit events, and separate server-side memory/history deletion.

Phase 4 separates model interaction into app/neural:
- config.py validates inference/context settings.
- providers.py defines the provider protocol, normalized replies and typed provider errors; OllamaProvider implements the protocol.
- context.py bounds history and memory context and prevents persisted roles other than user/assistant from entering the model context. Retrieved memory is JSON-quoted and labeled as untrusted data.
- core.py coordinates retrieval, provider inference and successful-turn persistence.
- main.py wires the module into FastAPI and exposes authenticated GET /v1/neural/status.

POST /v1/chat remains backward compatible. GET /health now delegates to the same provider health check. Model connection/HTTP errors return 503; malformed/empty provider replies return 502. Failed model calls do not persist a completed chat turn.

## Current model and resources

Only Ollama is implemented as an inference adapter. Production Docker keeps qwen2.5:0.5b, a small pretrained open model, on the existing service. It is not a model trained from scratch. The existing Railway service is limited to approximately 1 vCPU and 1 GB RAM, so response quality and speed remain constrained.

Production Neural Core defaults: 4096 context tokens, 16 history messages, 16000 history characters and 4000 memory characters. Each can be tuned with JARVIS_* environment settings.

## Deployment scope

- Railway project: soothing-cooperation.
- Production service: web.
- Healthcheck: /health.
- Existing persistent volume myx-frs-data mounted at /mnt/frs-data.
- JARVIS data path: /mnt/frs-data/jarvis.
- Separate Discord.bot project/service remain outside this branch.
- Phase 4 is a development branch tested by CI; it has not been merged into main or deployed to Railway.

## Still target-state, not implemented

A second real model provider, vector/semantic memory, conversation sessions/export, task planning, tool execution, Forge, Guardian, GitHub/Railway OAuth, Roblox desktop bridge, Android remote key management, signed release APK and physical-device acceptance remain future work.
