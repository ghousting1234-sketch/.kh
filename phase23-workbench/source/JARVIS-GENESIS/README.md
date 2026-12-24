# JARVIS GENESIS 3.5.1 — Android visual integration + private Core

JARVIS GENESIS is a native Android application backed by its own FastAPI service and Ollama inference. The existing `reactor_core.webp` visual is reused for the launcher icon, launch screen, app background, header mark, minimize action and floating Mini Chat bubble. No new external image or paid image provider is required for this integration.

## Current production Core

- Base URL: `https://web-production-995f3f24.up.railway.app`
- Control Center: `/console`
- Health: `/health`
- OpenAPI documentation: `/docs`
- Admin configuration is protected by `JARVIS_CONTROL_TOKEN`; device API routes use the separate per-device bearer token and `X-Device-ID`.
- Provider and multimodal configuration are managed through Control Center. Provider keys remain server-side and are never embedded in the APK.

## Android 3.5.1 visual pass

- App icon and launch artwork use the existing reactor image.
- Main Hub uses the reactor image as a darkened background rather than replacing the existing native panels.
- The minimize action is image-backed and keeps the `−` affordance visible.
- Mini Chat has a matching image mark, image-backed minimize action and a draggable image bubble that reopens the chat.
- Existing user-consented MediaProjection screen sharing remains opt-in and requires a real, ready multimodal model.

## Vision configuration

The text model cannot interpret images by itself. Set `OLLAMA_VISION_MODEL` to a supported multimodal Ollama tag; the startup worker downloads it, reports a separate setup state, and keeps at most one model loaded. The current Railway memory limit is 1 GB, so the lightweight `smolvlm:256m` profile is selected for validation with `OLLAMA_MAX_LOADED_MODELS=1`, `OLLAMA_NUM_PARALLEL=1` and `JARVIS_VISION_KEEP_ALIVE=0`. A successful download is not the same as a successful image-inference test; `/health` and a real consented screen-share request must be checked.

## Protected resources

Preserve the persistent volume `myx-frs-data` mounted at `/mnt/frs-data`. The separate Railway project `Discord.bot` is not part of JARVIS GENESIS and must not be altered. Never commit API keys, pairing codes, device tokens or the control token.
