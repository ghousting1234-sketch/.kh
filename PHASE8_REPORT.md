# JARVIS GENESIS — Phase 8 verification report

**Branch:** `jarvis-genesis/phase-8-neural-health-reactor`  
**App version:** `2.8.0` (`versionCode 28`)

## Implemented in this branch

1. Android no longer treats a paired device as proof that the AI model is operational. It calls `/health` and reports API availability, Ollama reachability, model installation and model readiness separately.
2. The Core tab now draws a real-time reactor with Android Canvas: rotating rings, orbiting nodes, a pulsing central core and a faster processing animation. It no longer displays the old static reactor image.
3. `/health` and authenticated `/v1/neural/status` now expose provider/model readiness diagnostics without returning credentials, paths or other secrets.
4. Model download during startup retries transient failures (up to five attempts, configurable with `JARVIS_MODEL_PULL_ATTEMPTS`). The API remains available to report a not-ready state if the model is still missing.
5. Android health checks use a short connection/read timeout independent of the long chat-generation timeout.
6. Added regression coverage for provider reachability, missing models and accurate public health state.

## Local validation completed

- Python `compileall`: passed.
- Python unit tests: **36 passed**.
- `bash -n server/start.sh`: passed.
- Overlay reconstruction and application to a clean Phase 7 source snapshot: passed.

## Still awaiting validation

- GitHub Actions must compile the Android APK after this branch is pushed.
- The APK has not been tested on a physical Moto G20.
- Railway production has not been deployed or modified.
- Current live inference latency/read-timeout cause remains unverified: the connected Railway account does not grant the member/viewer role needed for its environment variables or metrics. A model timeout is not fixed merely by increasing a timeout value.
- No external JARVIS/Marvel image file is bundled in this phase. The running reactor is original native UI drawing; this avoids claiming that an online image was downloaded when no verifiable image-file source was available in this session.

## Protected resources

No changes to `main`, Railway production, the `/mnt/frs-data` persistent volume, or the separate `Discord.bot` project.
