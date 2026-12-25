# JARVIS GENESIS — Phase 70 secure Provider Lab

## Delivered in the Android app

- Replaces the native screen's direct TurboRouter API-key field and model-family switching controls with a read-only Provider Lab.
- Shows the provider and model reported by the authenticated Brain Overview endpoint.
- Separately displays primary and local-fallback route status, readiness, active state and retry cooldown when provided by the Core.
- Adds a manual refresh action for route/health status.
- Adds a button to open the server's existing administrative Console over HTTPS.
- Removes the need to type or handle provider API credentials in this APK screen; provider credential and model changes remain on the protected server console.
- Keeps existing chat, core status, memory and other app actions in place.

## Safety and privacy

- The native screen never receives provider API keys.
- The status view is read-only and does not modify routing configuration.
- Opening the administrative Console requires the existing server-side authentication flow.
- No Android permission scopes were expanded.

## Validation

- Phase70 patch integrity check passed (Base64 decode + gzip decompression).
- `patch --dry-run` against the Phase69 reconstructed source passed.
- GitHub Actions performs the authoritative Kotlin compile, backend regression and Debug APK build.
- Physical Moto G20 / Android 11 validation remains pending.

No production Railway deployment, provider credential change, or persistent data migration is included.
