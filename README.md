# JARVIS GENESIS 2.8 — Neural Health & Animated Reactor

JARVIS GENESIS is a native Android client with a private FastAPI Core. Source is reconstructed from `.jarvis-payload/` and ordered changes from `.jarvis-overlay/`.

## Phase 8 development branch

- Branch: `jarvis-genesis/phase-8-neural-health-reactor`.
- Android app version: `2.8.0`.
- Continues Phase 7 adaptive fast/deep inference, Phase 6 File Forge and Phase 5 Mini Chat.
- Replaces the static Core-screen reactor with a native animated Canvas renderer.
- Corrects the false-positive AI status: pairing is not the same thing as model readiness.
- Changes remain isolated from `main` and Railway production until reviewed and deliberately deployed.

## Engine readiness

The Android app checks `/health` and displays the API, Ollama daemon and configured model states separately. The backend reports `ollama_unreachable`, `model_not_installed` or `ready` instead of collapsing them into one misleading online/offline label. Health requests have a short timeout; chat generation has its own longer timeout.

The configured Ollama model remains bounded by its actual weights and deployment resources. Longer timeouts or token budgets do not independently improve model knowledge, quality or speed. The current production inference timeout requires runtime telemetry to diagnose; this phase does not claim it has been eliminated.

## Validation status

The Phase 8 patch was replayed against the Phase 7 source snapshot. Python compile checks, 36 unit tests and shell syntax validation passed locally. Android APK compilation is delegated to the GitHub Actions workflow. Physical Moto G20 validation and Railway deployment remain pending.

## Infrastructure safety

- Preserve the `myx-frs-data` volume mounted at `/mnt/frs-data`.
- Do not modify the unrelated `Discord.bot` service.
- Keep `main` and production unchanged until Phase 8 is reviewed and deliberately merged/deployed.
