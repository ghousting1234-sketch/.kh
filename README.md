# JARVIS GENESIS 2.7 — Adaptive Intelligence Engine

JARVIS GENESIS is a native Android client with a private FastAPI Core. The original Android source is reconstructed from .jarvis-payload/ and ordered changes from .jarvis-overlay/.

## Phase 7 development status

- Branch: jarvis-genesis/phase-7-adaptive-engine.
- Android app version: 2.7.0.
- Phase 5 Mini Chat and Phase 6 File Forge remain in the app.
- Adds adaptive fast/deep inference profiles, bounded queueing, a longer Android read timeout and reduced memory-search work.
- This is a development branch; Railway production and main are not changed.

## Adaptive Intelligence Engine

The Core classifies each message locally, without spending a second model call.

- Fast: direct questions use a compact context, up to 128 output tokens and a 30-second inference deadline.
- Deep: coding, debugging, analysis, planning and longer prompts use broader context, up to 768 output tokens and a 300-second inference deadline.
- Ollama keeps the configured model warm for 10 minutes after use.
- The inference slot is serialized for the current 1 GB deployment. Requests that cannot enter the bounded queue receive HTTP 429 with Retry-After instead of waiting indefinitely.
- HTTP 504 identifies generation timeout; 503 identifies provider unavailability; 502 identifies malformed model output.
- Android waits up to 390 seconds, longer than the server's deep-mode deadline.
- Memory retrieval examines up to 300 recent memory records and 200 recent user messages instead of scanning up to 15,000 records per prompt.

The deployed model remains pretrained qwen2.5:0.5b. A larger token/time budget can allow more careful and complete responses, but it does not make a small model universally superior or guarantee correctness. Model capability remains constrained by available RAM and the selected weights.

## File Forge and Mini Chat

File Forge imports only files explicitly chosen with Android's Storage Access Framework, encrypts private copies using Android Keystore AES-GCM, lists/removes individual files and exports ZIPs to a destination chosen by the user. Mini Chat retains its floating bubble and encrypted local chat log.

## Private Core

Protected requests use Authorization: Bearer <device_token> and X-Device-ID: <device_id>. The API continues to provide device pairing, revocable keys, encrypted memory/history, Ollama-backed chat, the bounded reasoning planner and text-only ZIP archive generation. File Forge does not add arbitrary server filesystem access.

## Model and integration limits

Only Ollama is implemented as an active model adapter. No weights were trained. GitHub/Railway OAuth and the Roblox Studio desktop bridge remain separate future work. A GitHub Actions success proves source tests and compilation in CI, not acceptance on the physical Moto G20 or a Railway production deployment.

## Infrastructure safety

- Preserve the myx-frs-data volume mounted at /mnt/frs-data.
- Do not modify the unrelated Discord.bot service.
- Keep main and production unchanged until Phase 7 is reviewed and merged deliberately.
- Base64/XZ is source packaging, not encryption.
