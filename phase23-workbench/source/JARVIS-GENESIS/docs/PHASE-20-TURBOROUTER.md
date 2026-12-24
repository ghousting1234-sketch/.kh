# Phase 20 — TurboRouter on Android

## Android Settings
- One password-style field for the TurboRouter `sk...` API key.
- FABLE / OPUS selector.
- Connect button that checks the provider's model catalog and picks a catalog-returned model ID matching the selected family.
- Profile switch using the already stored encrypted key.
- Explicit local Ollama fallback.

## Private Core API
- `GET /v1/device/turborouter` returns provider status without credentials.
- `POST /v1/device/turborouter/connect` validates the key prefix, requests the model catalog, and stores the key only after a matching model is found.
- `POST /v1/device/turborouter/model` switches FABLE/OPUS based on the catalog.
- `POST /v1/device/turborouter/disconnect` restores local Ollama and replaces the external provider configuration with an empty API key.
- Every endpoint requires a paired device token and `X-Device-ID`. Rate limits are applied to connect/switch/disconnect.

## Credential handling
The Android app sends the key over HTTPS in the connect request, then clears the input field immediately. The backend reuses the existing AES-GCM encrypted `control_config` store. Responses, health, status, and audit events contain model metadata only, never the key.

## External compatibility gate
The provider adapter is OpenAI-compatible and expects `GET /models` and `POST /chat/completions`. `TURBOROUTER_BASE_URL` must be set to the exact base URL from TurboRouter's official documentation (HTTPS, domain or `/v1`). The integration deliberately does not guess the endpoint or claim compatibility without that documentation. Until configured, connect fails closed with HTTP 503 and leaves the current provider unchanged. Catalog validation does not call generation; actual chat may use account credits or incur charges according to TurboRouter's terms.
