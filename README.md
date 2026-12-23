# JARVIS GENESIS 2.4 — Private Core + Neural Core 0.4

This repository contains the Android app and the private FastAPI Core. Source used by cloud builds is stored in .jarvis-payload/; ordered source changes are applied from .jarvis-overlay/.

## Actual implementation status

- Railway service web is the intended JARVIS Core service.
- The separate Discord.bot service is outside this project and has not been changed.
- Existing volume myx-frs-data stays mounted at /mnt/frs-data. JARVIS data is stored in /mnt/frs-data/jarvis. Do not delete this volume.
- Inference remains local/private through Ollama with qwen2.5:0.5b, a small pretrained open model. We have not trained a language model from scratch.
- Device pairing, revocable API keys, encrypted server memory and the Neural Core adapter/orchestration layer are implemented in the Phase 3/4 development branches.
- GitHub/Railway still require explicit OAuth. Local files require Android permission; Roblox Studio needs a bridge running on a computer with Studio.

## Security and pairing

The Core stores the one-time pairing code in JARVIS_DATA_DIR/pairing.code with restrictive file permissions. It is not printed in ordinary application logs. The Android device receives only its own JARVIS device token; the server master key is never embedded in the APK. Do not share pairing codes or device tokens.

## API routes

- GET /health
- POST /v1/auth/pair (legacy POST /v1/pair remains supported)
- GET /v1/auth/keys
- POST /v1/auth/keys
- POST /v1/auth/keys/rotate
- DELETE /v1/auth/keys/{key_id}
- POST /v1/chat
- GET /v1/neural/status
- GET /v1/memory/search?q=...
- POST /v1/memory/remember
- DELETE /v1/memory/{memory_id}
- DELETE /v1/memory
- DELETE /v1/history
- GET /v1/connectors
- GET /v1/status

## Neural Core

See NEURAL_CORE.md for modules, provider boundaries, context policy and configuration. The API still uses Ollama as the only active provider. Memory retrieval is keyword overlap, not vector search. There is no task-execution agent or connector OAuth implementation in this phase.

## Railway

The root Dockerfile extracts the app, applies the three ordered patch layers, starts Ollama and FastAPI, and exposes port 8000 with a /health check. The production model is selected for the existing 1 GB RAM limit. The model cache is in container storage and may need to be downloaded again after a fresh deploy.

The Phase 4 branch has been built and tested in GitHub Actions but has not been deployed to Railway. Do not treat a green CI run as proof of live inference or a working floating bubble on the Moto G20.

## APK

The Android workflow builds a debug APK. It is not a signed release. After CI passes, download the artifact named jarvis-genesis-phase4-debug-apk from the successful GitHub Actions run. Physical installation, pairing, voice and overlay acceptance still require testing on the target phone.
