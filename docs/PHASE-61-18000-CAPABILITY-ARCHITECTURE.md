# JARVIS GENESIS — 18,000 Capability Program
## Phase 61 — API, intelligence, Android command center and capability architecture

Status: architecture/backlog specification. This document does not claim that the 18,000 capability combinations are already implemented.

## Product objective
Build one coherent Android-first assistant whose native app and web console share the JARVIS GENESIS identity and expose the same truthful engine state. Priorities: reliable API routing, model/provider independence, planning and memory, permissioned Android control, voice, vision, observability, and safe recovery.

## How the 18,000 capability space is defined
The catalog is a structured product space: 30 domains × 20 capability primitives × 30 execution patterns = 18,000 possible capability compositions. A composition is a candidate feature specification, not automatically a separately shippable feature. Each must be implemented, tested, permissioned, and documented before being marked available.

### 30 domains
1. Conversation and dialogue
2. Reasoning and problem solving
3. Task planning
4. Long-term memory
5. Short-term context
6. Personal knowledge base
7. Web research
8. Source verification
9. Document understanding
10. File management
11. Code understanding
12. Code generation
13. Debugging and testing
14. Android navigation
15. Android settings assistance
16. App-to-app workflows
17. Notifications and reminders
18. Calendar and scheduling
19. Voice input
20. Speech output
21. Wake phrase and hands-free mode
22. Screen understanding
23. Image understanding
24. Accessibility assistance
25. Agent orchestration
26. Provider/model routing
27. Security and privacy
28. Diagnostics and observability
29. Personalization and profiles
30. Offline/local operation

### 20 capability primitives
1. Detect intent
2. Extract entities
3. Resolve references
4. Ask for missing information
5. Build a plan
6. Decompose a task
7. Rank options
8. Retrieve context
9. Summarize evidence
10. Generate an action proposal
11. Request permission
12. Execute an approved action
13. Verify the result
14. Recover from failure
15. Explain the result
16. Save a reusable preference
17. Create an artifact
18. Compare alternatives
19. Monitor a state
20. Hand off to a specialized agent

### 30 execution patterns
1. One-shot
2. Multi-step
3. Interactive
4. Background
5. Scheduled
6. Event-triggered
7. User-confirmed
8. Read-only
9. Draft-only
10. Reversible
11. Transactional
12. Batch
13. Streaming
14. Incremental
15. Offline-first
16. Online-first
17. Local-only
18. Hybrid local/remote
19. Retry with backoff
20. Circuit-breaker guarded
21. Fallback model
22. Parallel independent subtasks
23. Sequential dependent subtasks
24. Human approval checkpoint
25. Evidence-required
26. Time-bounded
27. Resource-bounded
28. Privacy-restricted
29. Audited
30. Self-checking

## Core engineering tracks

### A. API and provider gateway — P0
- Implement a provider-neutral interface (OpenAI-compatible where possible).
- Configure providers through server-side secrets; never embed API keys in the APK.
- Support per-provider model catalogs, capabilities, context limits, pricing metadata, health, latency and error classes.
- Route by task capability (text, vision, tool calling, structured output, long context), not by marketing name.
- Add explicit primary, secondary, local and disabled states.
- Use timeouts, bounded retries, exponential backoff, circuit breaker, request IDs and cancellation.
- Do not retry authentication, invalid-request, policy, or quota errors as if they were transient.
- Preserve provider error details in redacted diagnostics.
- Add a model capability test before enabling a model in production.
- Do not claim free unlimited access. Free tiers have quotas and providers can change availability.

### B. Provider candidates
- OpenRouter: https://openrouter.ai — multi-provider gateway; free models may have rate limits and availability changes.
- Google AI Studio: https://aistudio.google.com — Gemini API experimentation with published quotas.
- Groq: https://console.groq.com — fast inference API with plan-dependent limits.
- Hugging Face: https://huggingface.co — model ecosystem and inference options with usage limits.
- Ollama: https://ollama.com — local model runtime; hardware capacity and memory determine practical model size.
Provider selection must be validated against the actual model catalog, terms, region, latency, rate limits and the app's required features. Never hard-code unverified model labels such as future or unofficial model versions.

### C. Intelligence engine — P0
- Separate intent classification, planner, executor, verifier and response composer.
- Maintain typed task state and explicit tool contracts.
- Add bounded planning depth, token/time budgets and cancellation.
- Add retrieval-augmented memory with provenance, recency and user-controlled deletion.
- Distinguish facts, guesses, tool outputs and stale cache entries.
- Require evidence for claims about device state or completed actions.
- Use deterministic code paths for settings, permissions and safety-critical operations.
- Add regression suites for hallucination-prone tool results, malformed responses, partial streams and provider outages.

### D. Android command center — P0
- Bring the web console visual language into native Android views: navy surfaces, cyan accents, Reactor centerpiece, subtle motion and compact telemetry.
- Native screens: Home/Reactor, Chat, Brain, Memory, Agents, Voice, Vision, Automations, Provider Lab, Diagnostics, Permissions, Settings.
- Responsive layout for Moto G20-class screens; avoid desktop-only density.
- Draggable Mini Chat with accessible touch targets, snap-to-edge, persisted position and explicit close/minimize.
- Never hide Android system permission prompts or bypass user consent.
- Device actions must use supported Android APIs, AccessibilityService only with clear user enablement, MediaProjection with active consent, and notification listener only after explicit grant.
- Provide a visible action log, stop button, confirmation for consequential actions and undo where feasible.

### E. Memory and context — P0
- Working context, episodic memory, user-approved preferences, project memory and retrieval index.
- Source, timestamp, confidence, sensitivity and expiry metadata.
- Deduplicate, summarize and detect contradictions.
- Never store credentials, tokens or sensitive data in plain text.
- Provide inspect, export and delete controls; deletion must propagate to derived indexes and caches.

### F. Voice and multimodal — P1
- Streaming speech recognition and synthesis with interruption.
- User-selectable voice and speech rate; cache only with consent.
- Wake phrase must have an obvious listening indicator and local/off switch.
- Screen/image understanding must default to local processing where configured; remote transmission requires explicit per-session consent.
- Keep the Mini Chat excluded from capture where Android supports secure-window behavior; disclose that some devices may show a black region rather than reveal the background.

### G. Reliability and security — P0
- Typed API schemas, input validation, auth, rate limiting and request-size limits.
- Secret redaction, encrypted transport, least privilege and dependency scanning.
- Health/readiness endpoints with truthful component status.
- Structured logs, correlation IDs, crash reports with privacy controls.
- Unit, integration, contract, UI and Android instrumentation tests.
- Canary deployment and rollback plan; never mutate persistent production data as part of an unreviewed feature branch.

## Delivery order
1. Phase 60: native Android Reactor/Command Center foundation (PR #67; review CI before merge).
2. Phase 61: provider gateway abstraction, OpenRouter adapter, local Ollama adapter, model capability registry and provider diagnostics.
3. Phase 62: planner/executor/verifier orchestration with bounded budgets and cancellation.
4. Phase 63: memory/context service with provenance, retention and deletion.
5. Phase 64: Android permissions broker and auditable action executor.
6. Phase 65: native Brain dashboard and settings wired to live backend state.
7. Phase 66: voice/vision consent flows and streaming stability.
8. Phase 67: reliability, observability, offline behavior and device regression.

## Definition of done for every capability
- Requirement and user-visible behavior documented.
- Permission and privacy impact documented.
- API/schema contract defined.
- Unit and integration tests added.
- Android UI state and failure state represented.
- Logs redact secrets and personal content.
- Failure, timeout, cancellation and recovery tested.
- Feature status derived from real runtime state.
- No placeholder presented as a working feature.

## Explicit non-goals
- No promise of free unlimited access to proprietary frontier models.
- No API key embedded in Android assets, source or APK.
- No silent control of the phone, permission bypass, hidden capture or background surveillance.
- No fabricated model identities, benchmark results, telemetry or device test results.
- No production deployment until CI, security review and rollback checks pass.
