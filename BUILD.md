# JARVIS GENESIS — Build report (Phase 5)

## Cloud build

- Development branch: `jarvis-genesis/phase-5-reasoning-mini-chat`.
- Commit: `22f0aa204461be5b646aef3cf98476cdc1b17304`.
- GitHub Actions run: https://github.com/ghousting1234-sketch/.kh/actions/runs/51244087768
- Result: **SUCCESS**.
- Android task: `:app:assembleDebug`.
- Gradle: 8.7; Java 17; Android API 34.
- Build time reported by Gradle: 29 seconds.

## Artifacts

- Artifact: `jarvis-genesis-phase5-debug-apk`.
- Artifact ID: `17625217061`.
- Artifact archive size (GitHub): 849,537 bytes.
- APK size after extraction: 857,040 bytes.
- APK SHA-256: `68c980fd3e44c9e4857db08c77751866ca57933c0ff2b4b4655f4dfccbd3bd9a`.
- Artifact link: open the successful run above, choose Artifacts, then download `jarvis-genesis-phase5-debug-apk`.

## What the workflow verified

1. Reconstructed the original source and applied the initial overlay, Phase 3, Phase 4, Phase 5 and the Phase 5 Kotlin hotfix.
2. Python compileall passed.
3. Backend unittest suite passed: 26 tests, 0 failures.
4. Android Kotlin compilation and `:app:assembleDebug` passed.
5. APK artifact and source-inspection artifact uploaded.

## Not verified

- APK installation or runtime overlay operation on the physical Moto G20 / Android 11.
- Actual remote chat/planner call against a deployed Phase 5 Core.
- Railway deployment or production migration.
- Docker image build. The Dockerfile was updated to apply Phase 5 and its hotfix, but the workflow above does not build the Docker image.
- Signed release APK. The artifact is a debug APK.

A green CI run proves the checked source compiled in the runner; it is not proof of device or production acceptance.
