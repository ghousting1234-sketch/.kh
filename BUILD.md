# JARVIS GENESIS — Build process

## Current cloud workflow

The active workflow is .github/workflows/android-apk.yml at the repository root. It checks out the code, sets up Java 17 and Python 3.12, installs Android platform 34/build-tools 34.0.0, reconstructs the XZ/Base64 source archive, applies the patch, installs server requirements, runs Python compileall and unittest discovery, runs assembleDebug, and uploads app-debug.apk.

## Last verified build

- Workflow run: https://github.com/ghousting1234-sketch/.kh/actions/runs/51211890045
- Commit: 46fbc96484dd54411efeef1e51050a43d6db7eb8
- Result: success.
- Backend tests: 4 passed.
- Android task: :app:assembleDebug succeeded.
- Artifact: jarvis-genesis-2.4-connected-apk.

## Limitations

- This is a debug APK, not a signed release APK.
- The reconstructed source has no Gradle Wrapper (gradlew and gradle/wrapper). Build reproducibility depends on the hosted runner's Gradle installation.
- Four Python tests run; there are no Android unit, UI or instrumentation tests.
- Build success does not prove installation, pairing, model inference or overlay behavior on a physical device.
- The Core URL is compiled into BuildConfig. It is a public endpoint, not an API secret.

## Required release pipeline

Pin Gradle with a checked-in wrapper; run backend and Android tests; use protected signing secrets; build assembleRelease; verify APK signature and package; publish only after all checks pass.