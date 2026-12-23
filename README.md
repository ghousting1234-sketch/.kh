# JARVIS GENESIS 2.9 — Streaming Neural Responses

JARVIS GENESIS is a native Android client with a private FastAPI Core. Source is reconstructed from `.jarvis-payload/` and ordered changes from `.jarvis-overlay/`.

## Phase 9 development branch

- Branch: `jarvis-genesis/phase-9-streaming-responses`.
- Android app version: `2.9.0`.
- Continues Phase 8 neural-health diagnostics and animated Canvas reactor.
- Streams model output from Ollama through an authenticated FastAPI Server-Sent Events endpoint to the Android chat UI.
- Keeps adaptive fast/deep profiles, generation budgets, bounded queueing and validated planning compatibility.
- Partial responses are never persisted as completed chat turns.
- Changes remain isolated from `main` and Railway production pending review.

## Streaming behavior

The app starts displaying text as soon as Ollama emits chunks, rather than waiting for a single complete JSON response. The endpoint emits metadata, token and terminal/error events. Planning requests retain their existing structured response path.

Streaming improves perceived responsiveness and reduces the time the UI appears idle during generation. It does not make the model calculate faster, increase the knowledge in its weights, eliminate cold starts or guarantee recovery from a stalled provider. The selected workload's total deadline remains enforced.

## Validation status

The Phase 9 source overlay replays cleanly against the Phase 8 snapshot. Python compile checks and 41 backend unit tests pass locally. GitHub Actions must still verify the Android Kotlin/Gradle build and publish the Phase 9 APK. Physical Moto G20 testing and Railway deployment remain pending.

## Infrastructure safety

- Preserve the `myx-frs-data` volume mounted at `/mnt/frs-data`.
- Do not modify the unrelated `Discord.bot` service.
- Keep `main` and Railway production unchanged until the development phases are reviewed and deliberately merged/deployed.
