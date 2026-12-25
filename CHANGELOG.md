## 4.9.0 — Phase 49 Supervised Tool Execution
- Executes only the five fixed Phase 48 tools after the separate exact phrase `EXECUTAR FERRAMENTA`; the earlier `AUTORIZAR FERRAMENTA` approval alone never executes them.
- Atomically consumes approved authorizations, revalidates device/resource scope and prevents concurrent duplicate execution.
- Encrypts execution results at rest and exposes bounded, device-scoped status/result retrieval.
- Marks abandoned executions as failed after 300 seconds without retry; terminal retention removes linked encrypted result rows while preserving active authorizations.
- Adds Android execution confirmation and result viewer; exact confirmation is preserved without client-side trimming. Arbitrary code, shell, generic HTTP, secrets and filesystem writes remain blocked.
- Local validation: 151 backend tests + 9 sandbox tests and compileall PASS; Phase49 patches dry-run/apply PASS. GitHub Actions run #51724685964: source reconstruction, backend/sandbox tests, APK, Core Docker, sandbox Docker and container smoke test — PASS. APK SHA-256: `b709197621d5330c4c2798d44f8dc6c126b2b6c4679b9796a931797074511c40`.

## 4.8.0 — Phase 48 Authorized Tool Orchestrator
- Adds a versioned fixed allowlist of five research/memory/project read tools.
- Validates exact argument shapes, device/resource ownership, expiry and per-device quotas.
- Binds each request to canonical tool ID, normalized arguments, purpose and policy version through SHA-256; encrypted payload at rest.
- Approval requires exact phrase `AUTORIZAR FERRAMENTA`; reject, revoke and expiry are distinct states; one-use only.
- Adds metadata-only audit events and explicit non-execution responses. No external executor is present in this phase.
- Adds Android Ferramentas tab for catalog, request, review and approval; app version 4.8.0 / versionCode 54.
- Local validation: 144 backend tests + 9 sandbox tests and compileall PASS. GitHub Actions run #51721244424: Android debug APK, Core Docker, sandbox Docker and hardened-container smoke test — PASS.

## 4.7.0 — Phase 47 Claim-to-Evidence Mapping
- Adds authenticated `POST /v1/research/{id}/claims/check` to map a user claim to candidate sentences from Core-fetched public pages.
- Adds stable [S{id}] citations, source URLs, SHA-256 digests, fetch timestamps, matched terms and lexical coverage.
- Excludes manually supplied unverified sources; no matching excerpt returns `insufficient_evidence`, not a false verdict.
- Stores encrypted device/workspace-scoped maps, caps retention at 20 and marks maps stale when the source set changes.
- Adds Android claim input and evidence review UI; all candidate evidence requires human review and no truth/falsity verdict is produced.
- Android version 4.7.0 / versionCode 53.
- Local validation: 137 backend tests + 9 sandbox tests and compileall PASS; CI build pending.

# Changelog

## 4.6.0 — Phase 46 Research Synthesis (corrected source integration)
- Adds authenticated `POST /v1/research/{id}/synthesize` with deterministic sentence extraction from Core-fetched public pages only.
- Adds stable [S{id}] citations, source URLs, SHA-256 digests, fetch timestamps and matched terms; manually entered unverified sources are excluded.
- Returns `insufficient_evidence` when no matching fetched excerpt exists; it is not a verdict that a claim is false.
- Stores encrypted device/workspace-scoped reports, caps retention at 20 and flags stale reports when the source set changes.
- Adds Android synthesis action and citation display; bumps version to 4.6.0 / versionCode 52.
- Local validation: 133 backend tests + 9 sandbox tests, compileall PASS. Corrected GitHub Actions validation pending.


## 4.4.0 — Phases 40–44 finalization pack
- Phase 40: adds a separate, bounded Python sandbox runner with process-group timeout cleanup, bearer-token gating, per-process resource limits and a dedicated Docker image. Requires a separately hardened runtime deployment; not wired to Core or production.
- Phase 41: adds three authenticated review passes (architecture, security, verification) using the same configured Neural Core provider/model; no tool execution.
- Phase 42: adds saved Android TTS pitch/rate preferences and selects installed pt-BR voices when available; no proprietary TTS or voice cloning.
- Phase 43: adds local CSV/JSON profiling in Android with row/column/input caps; data is not uploaded.
- Phase 44: adds security response headers, authenticated API no-store, Android version 4.4.0 / versionCode 50.
- Local validation: Core compileall and 126 backend tests PASS; sandbox compileall and 8 tests PASS, including process-descendant termination.
- CI pending for 31–44 reconstruction, APK, main Docker and dedicated sandbox image. Debug APK only; no release signing or production deploy.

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
