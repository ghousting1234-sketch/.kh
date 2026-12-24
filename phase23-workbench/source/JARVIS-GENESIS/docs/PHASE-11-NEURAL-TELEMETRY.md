# Phase 11 — Neural telemetry

## Metrics captured

The Core keeps a bounded ring of at most 64 completed or failed generation events in memory. It reports active generations, success/failure/cancellation counts, average and P95 generation latency, last queue wait and the last error class. Queue saturation is counted as a failed request with error class `ModelBusyError`.

## Privacy boundaries

Metrics contain no prompts, model output, device IDs, API tokens, IP addresses or database records. They are not persisted to SQLite and reset when the process restarts. The aggregate is exposed only on authenticated `GET /v1/neural/status`; the public `/health` endpoint remains unchanged.

## Android panel

After a valid pairing, the Core panel fetches `/health` and then the authenticated neural status. It shows bounded-window counts, average/P95 generation time and last queue wait. If the authenticated request fails, it reports that telemetry could not be loaded rather than displaying stale numbers.

## Validation

- Python compilation: passed.
- Backend unit tests: 42 passed.
- GitHub Actions Kotlin/Gradle build and APK publication: pending.
- Physical Moto G20 and Railway live-runtime test: pending.
