# JARVIS GENESIS — Phase 71 Device Access Center

## Delivered in the Android app

Adds an operational permission panel under Settings, showing live OS state for:
- Microphone runtime permission.
- Android overlay / Mini Chat permission.
- App notification enablement and Android 13+ notification runtime permission.
- Temporary MediaProjection screen-capture session state.
- Accessibility status, explicitly marked as not requested/not active in this build.

## User-controlled actions

- Microphone and Android 13+ notification requests are started only after the user taps their action button.
- Overlay access opens the Android overlay permission screen; it does not silently start the overlay service.
- Notification controls open the app's system notification settings.
- Screen sharing delegates to the existing explicit user-consent flow and Android MediaProjection prompt; active capture can be stopped from the panel.
- The panel refreshes when returning from system settings and after permission request results.

## Safety and compatibility

- Adds no manifest permissions or accessibility service.
- Does not use hidden APIs, permission bypass, silent capture or background interaction.
- Uses the system notification status API only on Android 7.0+; Android 6.x skips that API call.
- Accessibility remains unavailable until a dedicated, user-enabled service is deliberately implemented and reviewed.

## Validation

- Patch integrity check passed (Base64 + gzip).
- Patch dry-run against Phase70 reconstructed source passed.
- GitHub Actions will perform the authoritative Kotlin compile and Debug APK build.
- Manual Moto G20 / Android 11 interaction test remains pending.

No production Railway deployment or persistent data changes are included.
