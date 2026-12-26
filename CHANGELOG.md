## 4.20.0 — Phase 82 TrustedRouter migration
- Retires the dedicated TurboRouter integration and removes its exclusive API routes and Android client methods.
- Adds TrustedRouter as the official OpenAI-compatible profile preset: `https://api.trustedrouter.com/v1`, initial model `trustedrouter/cheap`, model catalog `GET /models`, and chat `POST /chat/completions`.
- Keeps API keys out of source code and APK; operators enter the key in the protected Control Center form.
- Requires a valid OpenAI-compatible catalog envelope and non-empty model IDs before the profile can be considered ready.
- Startup migration clears legacy TurboRouter active credentials and explicitly labeled TurboRouter profiles, preserves unrelated provider profiles, and leaves local Ollama active until TrustedRouter is tested and explicitly applied.
- Android app version 4.20.0 / versionCode 66.
- Local verification: compileall, 218 backend tests and Control Center JavaScript syntax — PASS. GitHub Actions CI, live TrustedRouter catalog/chat, Railway rollout and physical Moto G20 acceptance remain pending.

## 4.19.0 — Phase 59 Command Center + Engine Resilience
- Redirects the public root route to the authenticated Control Center.
- Refreshes the web console with a reference-inspired navy/cyan Reactor HUD and responsive operational cards driven by real Core telemetry.
- Exposes sanitized primary-provider reachability, local fallback readiness, inference queue/latency, failure and cooldown state.
- Adds a 45-second transient-failure circuit breaker around the remote primary provider, using an eligible local fallback during cooldown and coordinating a single retry after the window.
- Preserves explicit errors for authentication/configuration failures and never switches provider mid-stream after the first token.
- Adds a settings preset for higher context/output budgets; operator validation is still required and higher budgets may increase latency/resource use.
- Android app version is unchanged; this is a Core/API and web Control Center phase. CI and production deployment pending.
## 4.18.0 — Phase 58 Mini Chat Capture Privacy
- Applies Android FLAG_SECURE to the Mini Chat panel and bubble only while MediaProjection screen sharing is active.
- Synchronizes already-visible and newly-created overlay windows with capture state; removes the flag when sharing stops.
- Preserves Phase 57's explicit allow_remote_screen_vision consent gate.
- Secure-layer rendering varies by device; Moto G20 / Android 11 acceptance is required before claiming that the underlying app remains visible in frames.
- Android version 4.18.0 / versionCode 64. CI pending on the Phase 58 branch.
## 4.16.0 — Phase 56 Complete-turn Context Recall
- Ranks complete user/assistant exchanges rather than independent messages, so query evidence across both sides can retrieve the whole turn.
- Adds bounded selection that skips pairs which cannot fit the message budget, preserves chronology and recent context, and supports unpaired messages.
- Local validation: 188 backend tests + compileall PASS; Actions APK/Docker validation pending.

## 4.15.0 — Phase 55 Contextual History Recall
- Selects older conversation messages by relevance to the current request while preserving the latest exchange, chronology and existing message/character budgets.
- Uses Phase 54's on-device Core lexical ranker; falls back to recency when no useful match exists.
- Keeps history scoped to the already-loaded conversation and filters unsafe persisted roles.
- Local validation: 185 backend tests + compileall PASS; Actions APK/Docker validation pending.

## 4.14.0 — Phase 54 Contextual Local Memory
- Replaces simple keyword occurrence counts with local BM25-style lexical ranking, accent normalization, query coverage, and phrase matching.
- Adds small bounded freshness and explicit-fact tie preferences while preserving device/project isolation and project memory opt-in.
- No embeddings or remote memory indexing; memory ranking runs in the private Core process.
- Local validation: 182 backend tests + compileall PASS. GitHub Actions APK/Docker validation pending.

# Changelog

## 4.4.0 — Phases 40–44 finalization pack
- Phase 40: separate Python sandbox runner with bearer-token gating, allowlisted child environment, bounded file-backed output, process-group cleanup and resource limits; Core does not call or mount it.
- Phase 41: three authenticated review passes (architecture, security, verification) using the same configured Neural Core provider/model; no tool execution.
- Phase 42: saved Android TTS pitch/rate preferences and best-effort installed pt-BR voice selection; no proprietary TTS or voice cloning.
- Phase 43: local CSV/JSON profiling in Android with row/column/input caps; data is not uploaded.
- Phase 44: security response headers, authenticated API no-store, Android 4.4.0 / versionCode 50.
- Local validation: compileall, 126 Core tests and 9 sandbox tests — PASS; runner suite also passed as root and non-root during development.
- CI PR #321 (51663163035): 126 Core tests, 9 sandbox tests, Android APK, SHA-256, Core Docker, separate sandbox Docker and hardened-container smoke test — PASS. APK artifact 17798638608; source artifact 17798852987.
- APK is debug-only; no signing key/release APK or production deployment.
## Phase 39 — Project Code Forge
- Adds device-isolated project text files with encrypted content and encrypted revision snapshots.
- Adds safe path validation, UTF-8 validation, file/project quotas, content hashes and revision metadata.
- Adds optimistic concurrency using expected_revision; stale writes return 409 and never overwrite newer content.
- Adds bounded 20-revision history and unified diff retrieval.
- Extends Android Arquivos/File Forge with project selection, local SAF import, remote create/edit/save/list/delete, version history and diff viewer.
- No remote code execution, shell execution, build runner or automatic tool execution.
- Local validation: compileall and 123 backend tests — PASS. GitHub Actions PR #277 (51652925606): 123 backend tests, Android APK and production Docker build — PASS. APK artifact 17794363547; source artifact 17795122668.

## Phase 38 — Task Graph and Explicit Approval Ledger
- Adds encrypted, device-scoped task plans with 1–30 steps and acyclic dependencies to earlier steps only.
- Adds project/session linking with session-project scope inheritance and mismatch rejection.
- Adds guarded state transitions: draft → awaiting_approval → approved/rejected, plus cancellation.
- Approval requires the exact phrase `APROVAR PLANO`; approval only records a decision, never invokes an executor.
- Every task step remains `not_executed`; no shell/tool/plugin/action runner is implemented.
- Adds Android Planos tab for creating, inspecting, requesting approval, approving, rejecting and cancelling plans.
- Local validation: compileall and 118 backend tests passed; CI #268 confirmed 118 tests, Android APK and production Docker build — PASS.

## Phase 37 — Research Workspace and Evidence Ledger
- Adds device-scoped research workspaces with encrypted titles/questions and source records.
- Supports manually supplied HTTPS references with source type, publication date and notes.
- Every source is server-marked `user_added_unverified`; Phase 37 performs no crawling, page fetch or claim of independent verification.
- Rejects embedded URL credentials, local hostnames and private/special IP literals.
- Project deletion detaches research workspaces but preserves them; workspace deletion removes its own references.
- Local validation: compileall and 110 backend tests passed; CI #248 confirmed 110 tests, Android APK and production Docker build — PASS.

## Phase 36 — Screen Capture Lifecycle and Frame Resilience
- Rebinds the MediaProjection VirtualDisplay/ImageReader when default display metrics change, including orientation changes.
- Throttles frame encoding to 3.5 seconds and skips frames while an upload is active to bound CPU/memory use.
- Unregisters the display listener and closes the prior ImageReader during resize/stop.
- Shows current capture resolution in the Android screen-share status label.
- CI #241: 105 backend tests, APK and Docker — PASS. Physical-device acceptance remains pending; Mini Chat pixels are still present in frames and are only semantically excluded by the vision prompt.

## Phase 35 — Project-scoped Memory and Opt-in Context
- Adds per-device projects and additive project references on sessions and memories.
- Enables project memory only with explicit per-project opt-in; disabled projects do not contribute project memories or cross-session recall.
- Adds memory types fact/preference/decision/requirement/task and project CRUD/assignment routes.
- Chat, streaming and reasoning plans inherit project scope from the active session.
- Explicit remember requests inside project sessions are saved to that project; deleting a project removes scoped memories and unlinks sessions while preserving message history.
- Adds migration, encryption, project/device isolation, opt-in and session-context regression tests.
- Local validation: 105 backend tests passed; CI #224 confirmed 105 tests, Android APK and production Docker build — PASS.

## Phase 34 — Idempotent Remote Session Sync (coverage and Kotlin fixes under retest)
- Remote session creation accepts a client session ID with strict safe-character validation and reserved-ID protection.
- Repeated registration is idempotent within a device; different devices remain isolated.
- Android registers empty local sessions immediately and reconciles local session IDs after pairing, including sessions created before pairing.
- Message history is not copied across devices; this phase synchronizes session identity/metadata only.

## Phase 33 — In-App Neural Diagnostics
- Android status panel now shows last generation outcome, fast/deep profile, generation time, sanitized error class, active work and queue state.
- Expanded telemetry regression assertions for last outcome, mode and exception class while retaining content-free metrics.
- Metrics remain bounded to process memory; no prompts, answers or raw exception text are exposed.

## Phase 32 — Canonical Provider Response Contract
- Validates OpenAI-compatible HTTP 200 payloads, choices, message shape, text parts and refusal text before accepting a response.
- Parses SSE data events including multi-line payloads and usage-only chunks; requires the terminal `[DONE]` marker.
- Rejects truncated streams; existing resilient routing only falls back before the first remote token, preventing mixed answers.
- Added malformed/null/empty payload, multimodal text-part, refusal, usage-only, truncated and malformed-stream regressions.
- Local validation: 95 backend tests passed; GitHub CI build pending.



## Phase 31 — Conversation Sessions and Remote Memory (CI pending)
- Added per-device conversation metadata with a migration backfill from existing encrypted messages.
- Added authenticated session listing, creation, rename, per-session message clearing and deletion.
- Added per-device remote memory listing and editing; retained remember/delete support.
- Added the Android Memory tab and best-effort session rename/delete synchronization.
- Local validation: 90 backend tests passed. Android/production validation remains pending.

## 3.4.0 — Phase 14: Cold-start Recovery
- Added atomic model startup states for Ollama wait, model check, download, verification, ready and failures.
- `/health` exposes setup progress separately from API availability and model readiness.
- Bounded Ollama startup wait and model pull retries, followed by exact model-tag verification.
- Android Settings panel polls health every 15 seconds while visible and stops polling when paused.
- Health requests use a dedicated worker; model setup no longer relies on a background `tee` pipeline PID.
- Added safe-state and downloading-model health regression tests.

## 3.3.0 — Phase 13: Streaming Progress Heartbeats
- Sends progress SSE events every 12 seconds while waiting for model events.
- Android shows elapsed processing separately from answer text.

## 3.2.0 — Phase 12: Bounded Inference Queue
- Configurable pending queue cap; rejects overload promptly and exposes safe queue counters.

## 3.1.0 — Phase 11: Neural Telemetry
- Bounded in-memory success/failure/cancel and latency metrics without conversation content.

## 3.0.0 — Phase 10: Stream Cancellation
- User cancellation closes active streaming request; incomplete exchanges are not persisted.

## 2.9.0 — Phase 9: Streaming Responses
- Added authenticated SSE chat endpoint and incremental Android display.

## 2.8.0 — Phase 8: Neural Health + Animated Reactor
- Real API/Ollama/model readiness indicators and native Canvas reactor animation.
