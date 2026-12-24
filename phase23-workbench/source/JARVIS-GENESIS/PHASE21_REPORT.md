# JARVIS GENESIS — Phase 21: Device pairing visibility and control slider

## Implemented in source
- Restored the Android device-pairing card at the top of Settings, directly below core status, instead of leaving the pairing input below the TurboRouter controls.
- Kept the existing one-time pairing code flow and device-token exchange; the app does not generate or expose the administrative pairing code. The code is generated from Control Center > Security and entered in the Android app.
- Added a vertical cyan Slider on the right edge of the left control panel. It displays the current scroll position and can be dragged to navigate the active tab.
- Wrapped the complete tab content in a shared scroll viewport so settings buttons, pairing controls, and File Forge entries remain reachable on smaller screens.
- Removed the nested File Forge scroll area to avoid competing scroll containers.
- Advanced Android app version to 3.6.1 (versionCode 38).

## Preserved behavior
- Existing server pairing route, one-time code validation, device token storage and rate limiting remain unchanged.
- Existing TurboRouter single-key FABLE/OPUS selector and encrypted server-side key storage remain unchanged.
- Conversation history, local encrypted data and persistent Railway volume are not modified.

## Validation
- Python bytecode compilation passed.
- All 72 existing backend unit tests passed, including single-use pairing-code and device-authentication tests.
- Android source compilation and APK generation are delegated to the repository's GitHub Actions workflow; they are not claimed complete until that run reports success.
