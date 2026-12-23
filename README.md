# JARVIS GENESIS 2.5 — Reasoning Engine + Mini Chat

JARVIS GENESIS is a native Android client with a private FastAPI Core. The original app source is reconstructed from `.jarvis-payload/` and ordered changes from `.jarvis-overlay/`.

## Phase 5 development status

This branch adds a bounded reasoning planner, a floating mini-chat panel, encrypted local chat-log reuse and ZIP export. The planner produces a verifiable plan; it does not execute steps or run arbitrary shell commands.

- Branch: `jarvis-genesis/phase-5-reasoning-mini-chat`.
- Android app version: 2.5.0.
- Existing package: `com.jarvis.genesis`.
- The current model adapter remains Ollama with the configured pretrained model (production Docker default: `qwen2.5:0.5b`). No new model weights were trained.
- GitHub and Railway OAuth connectors are not implemented by this phase.
- Roblox Studio still needs a bridge on a computer running Studio.

## Mini Chat overlay

1. Open JARVIS GENESIS and grant **Permitir sobreposição** when Android requests it.
2. Tap the minimize control. It starts the overlay service and moves the hub to the background; it does not reopen the hub.
3. The compact panel displays the same local conversation log used by the app.
4. Tap `−` inside the panel to collapse it into a movable `J` bubble. Tap the bubble to reopen the panel.
5. Use `ZIP` to export up to 500 recent local messages to `Downloads/JARVIS/`. The archive contains `chat-log.txt` and `manifest.json`. Tap `×` to close the overlay service.

The local chat database is encrypted at rest using the existing Android Keystore-backed store. An exported ZIP is ordinary readable text; keep it private. The ZIP button exports chat logs only, not arbitrary folders from the phone.

## Private API routes

Protected requests require:

- `Authorization: Bearer <device_token>`
- `X-Device-ID: <device_id>`

### Reasoning plan

`POST /v1/reasoning/plan`

Request:
```json
{
  "goal": "Organizar um projeto Android e verificar se o APK compila",
  "constraints": ["Não alterar a branch main", "Executar os testes antes de gerar o APK"]
}
```

The response contains `objective`, ordered `steps` (`title`, `action`, `verification`, `requires_confirmation`), `risks` and `completion_criteria`. The route only proposes a plan. Deployment, publishing, deletion, sending and similar consequential actions are marked as requiring user confirmation and are never executed by the planner.

In the Mini Chat, start a message with `planejar:`, for example:
```text
planejar: organizar um projeto Android e verificar se o APK compila
```

### ZIP archive API

`POST /v1/archives` accepts 1–20 UTF-8 text files (up to 1.5 MB total) and returns a ZIP response with an `X-Archive-SHA256` header.

Request:
```json
{
  "files": [
    {"path": "docs/README.txt", "content": "Texto do arquivo"},
    {"path": "src/example.py", "content": "print('Olá')"}
  ]
}
```

Absolute paths, traversal paths, backslashes, duplicate paths and oversized inputs are rejected. The endpoint creates the archive in memory and does not write arbitrary files to the server filesystem. Use the API if another authorized client needs a ZIP of generated text files; the Android `ZIP` control exports the local chat log.

## Link the Android app to your Core

Set the Core URL through the Gradle build property; do not embed device tokens or pairing codes in source control:

```bash
gradle --no-daemon -p . assembleDebug -PjarvisCoreUrl="https://SEU-DOMINIO-HTTPS"
```

The Android client uses `BuildConfig.JARVIS_CORE_URL`, pairs the device through the existing pairing screen and stores its device token in the app's protected secret store. The core must be deployed with the Phase 3, 4 and 5 patches before the new planner route is available.

## Build and verification

The GitHub Actions workflow reconstructs source, applies the three previous phases and the Phase 5 patch parts in numeric order, runs Python compile/tests, builds a debug APK and uploads the artifact `jarvis-genesis-phase5-debug-apk`.

A green CI build does not prove the overlay works on every phone. Physical Android 11 / Moto G20 install, runtime overlay permission and actual remote API pairing still require device acceptance testing. The root Docker image build and Railway deployment also remain separate validations; this development branch is not production deployment.

## Data and infrastructure safety

- Do not delete the existing `myx-frs-data` volume; JARVIS data remains under `/mnt/frs-data/jarvis`.
- The unrelated `Discord.bot` service is outside this project and is not modified.
- Keep `main` unchanged until the branch is reviewed and merged deliberately.
- Base64/XZ source packaging is not encryption.
