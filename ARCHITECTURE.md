# JARVIS GENESIS — Architecture (Phase 5)

Snapshot: `jarvis-genesis/phase-5-reasoning-mini-chat`. Android package: `com.jarvis.genesis`, app version 2.5.0. This remains a development branch; it has not been merged to `main` or deployed to Railway.

## Source reconstruction

The repository stores the original Android/FastAPI source archive in `.jarvis-payload/`. The build applies these layers in order:

1. `.jarvis-overlay/updates.patch.xz` — initial source overlay.
2. `.jarvis-overlay/phase3.patch.xz.b64` — private API and key lifecycle.
3. `.jarvis-overlay/phase4.patch.xz.b64` — modular Neural Core.
4. The sorted `.jarvis-overlay/phase5.patch.xz.b64.part-*` files — reasoning, archive API and Android Mini Chat.

Base64/XZ is packaging, not encryption. The repository is public; do not store private tokens or pairing codes in it.

## Android client

- `MainActivity` continues to host the full Hub.
- Existing `OverlayService` now opens the compact chatbot panel when the Hub's minimize control is tapped, then moves the Hub to the background.
- The panel reads/writes the same `ChatLogStore`, backed by Android Keystore encryption.
- Its `−` action collapses to a draggable `J` bubble. Tapping the bubble reopens the panel, not `MainActivity`.
- The panel sends ordinary messages through `CoreApiClient`; messages beginning with `planejar:` use `POST /v1/reasoning/plan`.
- The panel's `ZIP` action exports up to 500 recent local messages into `Downloads/JARVIS/` with `chat-log.txt` and `manifest.json`. The exported archive is readable text and should be treated as private.
- Version is 2.5.0. The code was compiled by GitHub Actions only after the current Phase 5 workflow completes; actual physical overlay behavior still needs device acceptance.

## Private Core

FastAPI continues to use the device bearer token and `X-Device-ID` for protected routes. Phase 3 key management and Phase 4 Neural Core remain in place.

### Reasoning Engine

`app/neural/reasoning.py` defines Pydantic `TaskPlan` and `PlanStep` models and a `ReasoningEngine` that uses the configured `ModelProvider` and bounded `ContextBuilder`. The model response must validate against the schema. Consequential steps (publish/deploy/delete/send/share/purchase/payment/transfer/revocation, etc.) are marked as requiring confirmation.

The planner is advisory only: it does not run commands, call external tools, change files or perform deployment. No autonomous executor is introduced by this phase.

### Archive endpoint

`POST /v1/archives` accepts 1–20 UTF-8 text files explicitly included in the request, checks relative safe unique paths, limits individual and total payload size, and creates the ZIP in memory. It does not scan directories, read arbitrary files, run shell commands or write arbitrary paths on the server. The route records metadata (count, size and digest), not file content, in the audit event.

### Runtime and model

Only Ollama is implemented as an inference adapter. The existing Docker configuration selects pretrained `qwen2.5:0.5b`; no model was trained from scratch. On the existing resource limit, output quality and speed are constrained. The API must be deployed with Phase 5 before the new reasoning and archive routes are available remotely.

## Infrastructure boundaries

- Target Railway project: `soothing-cooperation`, service `web`.
- Existing persistent volume `myx-frs-data` mounted at `/mnt/frs-data`; JARVIS data remains under `/mnt/frs-data/jarvis`.
- The unrelated `Discord.bot` project/service is not part of this code path and is not modified.
- No changes are made to `main`, production or the Railway service by building this development branch.
- Docker image build, Railway deployment, remote pairing and physical Moto G20 testing are not inferred from an Android CI pass.

## Still future work

Vector memory, better model/provider options, scoped tool executor with explicit permission, OAuth integrations, file-picker import of arbitrary phone files, voice upgrades, signed release APK and device acceptance remain future milestones.
