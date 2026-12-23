# JARVIS GENESIS — Installation notes for 2.4 debug build

These instructions describe the current artifact, not a confirmed device test.

## Download

Open the successful GitHub Actions run:
https://github.com/ghousting1234-sketch/.kh/actions/runs/51211890045

Open Artifacts and download jarvis-genesis-2.4-connected-apk. Extract the ZIP and locate app-debug.apk.

## Android 11 / Moto G20

1. Open app-debug.apk on the phone.
2. When Android asks, allow the file manager/browser used to install unknown apps.
3. Complete installation and open JARVIS GENESIS.
4. The declared minimum SDK is 23, so Android 11 is within its compatibility range.

## First setup

- Open Ajustes and enter the one-time enrollment code from protected Railway service logs. Never share that code in chat, screenshots or public channels.
- The endpoint is compiled into this build as https://web-production-995f3f24.up.railway.app.
- Tap the microphone indicator to start voice recognition; grant microphone permission when requested.
- Tap the − button to start the floating bubble. If Android opens overlay settings, enable Permitir sobreposição for JARVIS, return to the app and tap − again.

The app uses Android's available speech-recognition and text-to-speech services. It does not intend to record continuously in the background.

## Known limitations

The artifact is debug-only. The status button does not yet perform a live health request. Remote chat requires successful pairing and a ready model. No physical Moto G20 test has confirmed the overlay or remote chat.