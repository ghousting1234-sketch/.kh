# JARVIS GENESIS — Architecture (as built)

Snapshot: 22 December 2026 (BRT). Base: ghousting1234-sketch/.kh, main. App: com.jarvis.genesis, version 2.4.0.

This document records the code that exists today. Planned features are not described as completed.

## Repository and source layout

The root repository stores source as an XZ archive split across .jarvis-payload/part-00.b64 through part-15.b64. The root Dockerfile and GitHub Actions workflow concatenate/decode those parts, extract the archive and apply .jarvis-overlay/updates.patch.xz. The reconstructed project contains app/ (Kotlin Android), server/ (FastAPI and Ollama supervisor), and docs/EVOLUTION-ROADMAP.md. A nested Android workflow also exists inside the reconstructed source; the active workflow is the root .github/workflows/android-apk.yml.

Base64/XZ is packaging, not encryption or source protection. It does not make public repository contents private.

## Android

Package: com.jarvis.genesis. Minimum SDK 23, target SDK 34, version 2.4.0.

- MainActivity: Hub UI, Núcleo/Ajustes tabs, conversation panel, allowlisted local shortcuts, voice capture and pairing UI.
- OverlayService: user-started foreground service that creates and moves the floating bubble.
- CoreApiClient: HTTPS requests for pairing, chat and health.
- ChatLogStore: local SQLite message history encrypted with AES-GCM and Android Keystore.
- SecretStore: encrypted device-token storage using Android Keystore.

The UI includes the dark navy/cyan palette, reactor image, microphone indicator and conversation panel. Voice capture starts only after user interaction.

The manifest declares SYSTEM_ALERT_WINDOW, FOREGROUND_SERVICE and FOREGROUND_SERVICE_SPECIAL_USE; OverlayService is non-exported. The APK structure is present, but behavior has not been validated on a physical Moto G20.

Current gaps: no history search, JSON export, sessions or per-message deletion; local clear does not clear server history; status refresh does not call the existing health() client method; overlay position is not persisted; notification has no stop action; no boot restoration; no Android automated tests; current pipeline builds debug only.

## Private Core

The backend is concentrated in one module, server/app/main.py. It implements pairing, bearer-token verification, SQLite storage, server-side AES-GCM encryption, keyword-overlap memory retrieval, direct Ollama chat requests and eight API routes.

The root production Dockerfile sets OLLAMA_MODEL=qwen2.5:0.5b. This is a small open model, not trained from scratch. It is constrained by the current Railway allocation of approximately 1 vCPU and 1 GB RAM.

The memory retriever uses keyword overlap, not vector embeddings or semantic search. There is no task planner, autonomous tool executor or Forge implementation in this source snapshot.

## Current connectors

The API registry marks GitHub and Railway as authorization_required, files as permission_required, and Roblox Studio as bridge_required. These are status declarations, not working OAuth connectors or a desktop bridge. Android local shortcuts are limited to Chrome, WhatsApp, YouTube, Roblox, Settings and Play Store. No arbitrary shell or Accessibility Service is exposed.

## Deployment

- Railway project: soothing-cooperation.
- Service: web; root Dockerfile; public target port 8000; healthcheck /health.
- Persistent volume: myx-frs-data mounted at /mnt/frs-data.
- JARVIS data directory: /mnt/frs-data/jarvis.
- Resource limit: 1 vCPU and 1 GB RAM.
- The separate Discord.bot service belongs to another Railway project and was not modified.

Railway environment status reported web online during audit. A live HTTP health request and model inference were not independently verified. The current volume mount does not include /root/.ollama, so the model cache may be redownloaded after container replacement.

A secondary server/Dockerfile has different defaults (qwen2.5:3b and /data) from the root production Dockerfile. Railway is configured to use the root Dockerfile; reconcile the secondary file to prevent accidental deployment with mismatched settings.

## Target architecture

The requested end-state remains: Android UI/voice/overlay; API gateway and device-key lifecycle; model adapter and context manager; controlled memory; Orchestrator and Guardian; real GitHub/Railway/Android/Roblox bridge connectors; Forge workspace; automated tests and signed release pipeline. These are target modules, not features claimed to exist in 2.4.