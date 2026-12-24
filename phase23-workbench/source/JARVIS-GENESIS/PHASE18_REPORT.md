# JARVIS GENESIS 3.5.1 — Phase 18 integrated visual identity

## Implemented in source

- Reuses the existing `app/src/main/res/drawable/reactor_core.webp`; no missing or newly generated image file is assumed.
- Applies it as Android launcher icon and launch background.
- Adds a darkened artwork background to the Hub so native cards and controls remain readable.
- Replaces the text-only header mark with the project artwork.
- Makes the main minimize action and Mini Chat minimize action image-backed while retaining the minus glyph.
- Replaces the plain `J` floating launcher with a clipped reactor-image bubble that remains draggable and opens the Mini Chat on tap.
- Android app version is 3.5.1 (versionCode 36).

## Private API and screen vision

- The Android app continues to call the JARVIS-owned FastAPI base URL; device bearer tokens remain separate from the admin control token.
- The backend already implements `/v1/vision/frame`, `/v1/vision/stop`, `/v1/chat` with `include_screen`, independent visual readiness and image-provider support.
- Candidate Ollama visual tag for the 1 GB Railway deployment: `smolvlm:256m`; configured with a single loaded model and `JARVIS_VISION_KEEP_ALIVE=0` to avoid keeping the visual model resident.
- The candidate download and actual image inference are not considered complete until Railway health reports `vision_model_ready=true` and a consented Android screen-share chat is exercised.

## Acceptance status

- Source edits completed locally.
- Android Kotlin/XML build: pending CI verification.
- Docker image build: pending CI verification.
- Railway model pull/readiness: pending deployment and live health check.
- Physical Moto G20 overlay, launcher icon and screen-share acceptance: not performed.

No changes are made to the volume `myx-frs-data` or the separate `Discord.bot` project.
