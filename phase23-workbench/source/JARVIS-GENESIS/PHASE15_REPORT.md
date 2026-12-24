# JARVIS GENESIS — Phase 15 verification report

**Release:** 3.4.1
**Phase:** 15 — user-consented screen vision
**Android versionCode:** 35

## Implemented

1. Added an Android `MediaProjection` flow only after in-app disclosure and Android's native system consent dialog.
2. Added a dedicated `mediaProjection` foreground service, persistent notification, and Stop actions from the UI and notification.
3. Captures downscaled JPEG frames (maximum 640 px width) every 3.5 seconds while the service is active.
4. Added authenticated `/v1/vision/frame` and `/v1/vision/stop` endpoints.
5. Server validates Base64/JPEG markers and parsed dimensions (maximum 1280 × 2400), limits uploads, and keeps only one latest frame per device in process memory for 12 seconds.
6. A user chat turn may opt in to attach the latest frame to the request. The multimodal provider handles that turn; the screenshot is not persisted in the chat history or to disk.
7. Added optional `OLLAMA_VISION_MODEL`, bounded optional model download, separate visual setup status, and a shared Ollama inference lock between text and vision providers.
8. Added Roblox/Luau and social-discussion visual-task instructions while marking all on-screen text as untrusted data.

## Local validation

- Python compileall: passed.
- Backend unit tests: **52 passed**.
- `bash -n server/start.sh`: passed.
- Patch includes Android Kotlin and manifest changes; Gradle CI pending.

## Pending / deployment gates

- GitHub Actions Android Gradle build and APK artifact.
- Physical Moto G20 install, overlay permission and MediaProjection acceptance.
- Configure `OLLAMA_VISION_MODEL` with a multimodal model appropriate for the Railway memory/CPU budget, allow the optional bounded pull to finish, and confirm `/health.vision_model_ready`.
- Live visual inference on Roblox and TikTok; no claim is made that it exceeds Opus or other commercial models.
- Railway production deploy is not included. `main`, `/mnt/frs-data`, and `Discord.bot` remain untouched.
