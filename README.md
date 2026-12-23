# JARVIS GENESIS 3.0 — Neural Health, Streaming & Cancellation

Projeto Android nativo com API privada JARVIS Core. O nome e a identidade do produto permanecem **JARVIS GENESIS**.

## Phase 10 development branch

- Branch: `jarvis-genesis/phase-10-stream-cancellation`.
- Android app version: `3.0.0`.
- Includes the Phase 8 truthful model health and animated Canvas reactor.
- Includes Phase 9 incremental SSE chat.
- Adds user-controlled cancellation of a live streaming generation.
- Stops the active HTTP connection and interrupts the worker thread.
- Does not persist interrupted partial output as a completed assistant turn.
- The structured `planejar:` workflow is non-streaming and therefore has no fake cancel button.
- All changes remain isolated from `main` and Railway production pending review.

## Cancellation semantics

During an ordinary streaming reply, the send button changes to `Parar`. Pressing it disconnects the active connection and interrupts the request worker. The API streaming iterator unwinds and releases the inference lock. The user may still see already rendered partial text in the current screen, but it is not written to persistent history as a finished response. Leaving/destroying the Activity also cancels a live stream.

## Validation

The backend regression suite remained at 41 passing tests from Phase 9. Phase 10 adds Android connection/thread cancellation and is awaiting GitHub Actions Kotlin/Gradle compilation and APK generation. Physical Moto G20 acceptance and Railway production inference testing remain pending.

## Infrastructure safety

- Preserve `myx-frs-data` mounted at `/mnt/frs-data`.
- Do not modify the separate `Discord.bot` service.
- Keep `main` and Railway production unchanged until development PRs are reviewed and deliberately merged/deployed.

See `docs/PHASE-10-CONTROLLED-CANCELLATION.md` for details.
