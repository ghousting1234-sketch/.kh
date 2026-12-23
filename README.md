# JARVIS GENESIS 2.6 — File Forge

JARVIS GENESIS is a native Android client with a private FastAPI Core. The original Android source is reconstructed from .jarvis-payload/ and ordered changes from .jarvis-overlay/.

## Phase 6 development status

- Branch: jarvis-genesis/phase-6-file-forge.
- Android app version: 2.6.0.
- Phase 5 base retained: bounded planner, floating Mini Chat, encrypted local chat logs and ZIP log export.
- This branch adds the local File Forge workspace; it does not deploy or change Railway production.

## File Forge

The Arquivos tab imports only files explicitly chosen with Android's Storage Access Framework.

- Up to 20 files, 2 MiB per file and 20 MiB total.
- Copies stay in the app-private filesDir/file-forge directory and are encrypted at rest with Android Keystore AES-GCM.
- The UI lists imported files and supports individual removal with confirmation.
- ZIP export opens Android's Create Document picker; the person selects the destination.
- The ZIP contains selected files and manifest.json with each name, size and SHA-256 digest.
- Names are normalized to flat entries, collisions are disambiguated and manifest.json is reserved.
- No broad storage permission, background folder scan, automatic extraction or file upload to the Core is introduced.
- Uninstalling the app also removes its private File Forge files.

## Existing private Core

Protected requests use Authorization: Bearer <device_token> and X-Device-ID: <device_id>. The private Core continues to use the Phase 3/4/5 API: device pairing, revocable keys, encrypted memory/history, Ollama-backed chat and bounded reasoning planner. The /v1/archives endpoint remains text-only for explicitly supplied UTF-8 files; File Forge does not expand server filesystem access.

## Mini Chat

The floating Mini Chat shares the Hub's encrypted local chat log. Its ZIP action exports up to 500 recent messages to Downloads/JARVIS/. File Forge is a separate local workspace for documents selected through Android's picker.

## Model and integration limits

Only the Ollama adapter is implemented; the configured model is pretrained and no weights were trained in this phase. GitHub/Railway OAuth and the Roblox Studio desktop bridge remain separate future work.

## Verification boundaries

Local source reconstruction and the existing 26-test Python suite passed after applying the Phase 6 patch. GitHub Actions is the acceptance gate for Android compilation and debug APK creation. Physical Android 11 / Moto G20 import, multi-select, removal and ZIP export still require device testing. A green CI run will not imply successful Railway production deployment.

## Infrastructure safety

- Preserve the myx-frs-data volume mounted at /mnt/frs-data.
- The unrelated Discord.bot service is outside this project and is not modified.
- Keep main and production unchanged until the Phase 6 branch is reviewed deliberately.
- Base64/XZ is source packaging, not encryption.
