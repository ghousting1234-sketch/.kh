# JARVIS GENESIS — Phase 82: TrustedRouter migration

## Decision
TrustedRouter replaces TurboRouter as the sole official remote provider target. The legacy TurboRouter-specific API is retired; local Ollama remains the safe fallback.

## Profile defaults
- Label: `TrustedRouter`
- Adapter: `openai_compatible`
- Base URL: `https://api.trustedrouter.com/v1`
- Initial model: `trustedrouter/cheap`
- Catalog: `GET /models`
- Chat: `POST /chat/completions`
- Authentication: `Authorization: Bearer <key>`

The API key is entered only in the authenticated Control Center and stored through the existing encrypted provider-profile configuration. It must never be committed, packaged into the APK, or written to logs.

## Activation gate
A profile is not ready merely because its base URL was entered. The operator must fetch the live catalog, confirm the exact model ID, run the non-generative readiness test and a real chat generation, then explicitly apply the profile. Until then, local Ollama remains active.

## Legacy migration
At Core startup, a detected active TurboRouter configuration is disabled and its old key cleared; explicitly TurboRouter-labeled saved profiles are removed. Unrelated saved profiles are preserved. The migration is idempotent.

## Verification and remaining acceptance
Local tests cover strict catalog parsing, legacy migration, profile preset, and retirement of old routes. CI must rebuild Android and Core Docker from the phase overlay. A live TrustedRouter key is required to verify the real catalog and chat endpoint. Physical Moto G20 / Android 11 acceptance remains separate.
