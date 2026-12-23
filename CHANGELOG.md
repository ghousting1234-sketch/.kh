# Changelog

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
