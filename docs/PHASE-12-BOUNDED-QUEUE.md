# Phase 12 — Bounded inference admission

The Core admits one active model generation plus a configurable number of waiting requests (`JARVIS_MAX_PENDING_REQUESTS`, default 2, valid range 0–16). Admission is counted before the first await so simultaneous requests cannot race past the limit. Requests beyond the cap receive an explicit busy response immediately; accepted waiters retain fast/deep queue deadlines.

Authenticated neural status and the Core panel expose active and pending work plus the configured pending limit. No user prompt, output, device ID or credential is included.

This protects small single-model deployments from accumulating lock waiters and returning timeouts long after a user has lost context. The queue cap does not make the model itself faster; it rejects excess load early. Operators should tune the cap conservatively for available CPU/RAM.

Validation: Python compileall and 43 backend tests pass locally. The CI Android build, physical Moto G20 acceptance and live Railway runtime validation remain pending.
