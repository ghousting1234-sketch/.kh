# Phase 10 — Controlled streaming cancellation

## Behavior

- Ordinary streaming chat exposes a user-operated **Parar** control while a generation is active.
- The control disconnects the active HTTP stream and interrupts the worker thread; the Android screen shows an explicit cancellation state.
- The FastAPI streaming response observes the disconnected client, unwinds the provider iterator and releases the single inference lock.
- Partial text remains visible in the current transcript as an interrupted draft, but is not added to the persistent completed conversation history.
- The control is disabled on `planejar:` because the planning API still uses its validated non-streaming request/response contract.
- Destroying the Activity cancels an active stream rather than leaving generation running invisibly.

## Safety and resource bounds

Cancellation is user initiated. It only terminates the current request; it does not cancel other users' work, change model files or affect the persistent volume. The inference lock is released in the backend generator's `finally` path. The existing request timeout and bounded inference queue remain active.

## Validation

- Source diff is limited to `CoreApiClient.kt`, `MainActivity.kt`, version metadata and documentation.
- Backend behavior remains covered by the 41 passing Phase 9 tests.
- Kotlin/Gradle compilation and Phase 10 APK publication are delegated to the GitHub Actions workflow.
- Physical Moto G20 acceptance is pending.
