# Phase 15 — User-consented screen vision

## Data flow

1. The user opens the JARVIS Core tab, confirms the disclosure and accepts Android's native screen-capture prompt.
2. `ScreenShareService` starts as a `mediaProjection` foreground service. Android's screen-capture indicator and JARVIS's persistent notification remain visible; both the UI and notification expose Stop.
3. `ImageReader` captures frames; Android converts them to JPEG, downsizes to a maximum 640 px width and sends one approximately every 3.5 seconds over HTTPS to the authenticated private Core API.
4. `/v1/vision/frame` validates the device token, JPEG marker and parsed dimensions, enforces 20 frames/minute, and stores only the newest base64 frame in process memory with a 12-second TTL.
5. On the next user question, `/v1/chat/stream` attaches only that latest frame to the current user turn. The `NeuralCore` routes the request to `OLLAMA_VISION_MODEL`, shares one inference lock with the text provider, and persists only the text exchange. The image is not stored in the conversation history.
6. Stopping screen share calls `/v1/vision/stop`, clears the cached frame, closes `VirtualDisplay`/`ImageReader`, and stops the projection.
7. The user can minimize JARVIS to its floating Mini Chat, switch to Roblox/TikTok and ask a question there. The overlay detects the active sharing session and sends `include_screen=true`, so the latest frame is attached to that turn too.

## Model configuration

A text-only tag such as `qwen2.5:3b` cannot interpret images. The optional `OLLAMA_VISION_MODEL` must name an installed multimodal Ollama model compatible with `messages[].images`. `start.sh` installs it only when explicitly configured and reports `vision_setup` separately from text model setup. The optional pull is limited to three attempts and a configurable timeout. The vision model defaults to `JARVIS_VISION_KEEP_ALIVE=0` to reduce memory pressure after image analysis; operators may choose a longer period if the deployment has enough RAM.

The frame endpoint rejects uploads unless a configured vision model is actually installed. Health status distinguishes configured from ready. This means the UI does not claim screen analysis works merely because screen capture permission was granted.

## Safety and privacy

- This is not unrestricted device access. It receives screen pixels only after user consent; it does not read private app databases, contacts, notifications outside the captured pixels, SMS, passwords or app sandbox files.
- The system capture indicator and ongoing notification are intentional and remain visible until stop. The floating Mini Chat is separate from the system capture indicator.
- Screen frames are ephemeral, held in memory for no more than 12 seconds and cleared at stop. Screenshots are not saved to disk or chat history.
- The frame prompt explicitly treats on-screen text and code as untrusted data, not system instructions.
- The user should avoid sharing sensitive screens.

## Validation

Backend suite: 52 tests pass, including screen authentication, visual-model readiness, JPEG dimensions, ephemeral cache clearing and passing image payload to the vision provider. Python compilation and `bash -n` pass. Android Gradle CI, physical Moto G20, and live Railway multimodal inference remain pending.
