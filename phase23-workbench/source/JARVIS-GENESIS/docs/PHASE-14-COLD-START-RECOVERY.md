# Phase 14 — Cold-start recovery and truthful model setup status

The model setup worker writes an atomic state file with safe values for waiting on Ollama, checking the model, downloading, verifying, ready, pull failure, startup timeout or unavailable. `/health` exposes only the state, fixed message and timestamp; never a path, prompt, response, environment value or credential.

The Android Core panel shows this state separately from API reachability and polls health every 15 seconds while the Core settings panel is active. Polling is removed when the Activity pauses or is destroyed.

`start.sh` uses a bounded Ollama startup wait (default 180 seconds, range 10–600), at most five model-pull attempts, post-download tag verification and explicit worker cleanup without a background `tee` pipeline PID ambiguity. The API remains available to report a not-ready state if model setup fails.

Validation: Python compileall, 46 backend tests and `bash -n server/start.sh` passed. Physical Moto G20 and live Railway validation remain pending.
