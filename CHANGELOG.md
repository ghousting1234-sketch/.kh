## 3.2.0 — Phase 12: Bounded Inference Queue

- Adds a configurable maximum of pending requests (default 2, bounded 0–16).
- Rejects overload before creating unbounded lock waiters.
- Reports active/pending work and queue capacity through authenticated telemetry and the Core panel.
- Adds concurrency regression coverage for the active + pending capacity boundary.


## 3.3.0 — Phase 13: Streaming Progress Heartbeats

- Sends a progress SSE event every 12 seconds while waiting for the next model event.
- Android shows elapsed processing time without mixing progress into assistant response text.
- Preserves token, completion, error and user-cancellation semantics.
- Adds delayed-stream regression coverage.
