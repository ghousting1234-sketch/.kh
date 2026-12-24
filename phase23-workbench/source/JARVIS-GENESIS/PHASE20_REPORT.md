# JARVIS GENESIS — Phase 20: TurboRouter mobile integration

## Implemented in source
- Native Android Settings controls accept one TurboRouter API key, choose FABLE/OPUS, connect, switch profile, inspect safe status, and return to local Ollama.
- Device-authenticated Core routes store credentials only in the existing AES-GCM encrypted server configuration. The raw key is never returned, logged, embedded in the APK, or stored in Android preferences.
- Connect checks the authenticated model catalog only; it does not run a generation. Model IDs are selected from the catalog, not guessed.
- Existing chat and streaming services use the active provider; local Ollama remains an explicit fallback.
- Version advanced from 3.5.1 (36) to 3.6.0 (37).

## Validation gate
The live TurboRouter base URL and API contract have not been confirmed from official documentation. `TURBOROUTER_BASE_URL` is therefore required and intentionally not guessed. The adapter currently expects OpenAI-compatible `GET /models` and `POST /chat/completions`. If official docs show a different contract, its adapter must be adjusted before live activation.

## Safety
- Missing endpoint configuration fails closed without saving the submitted key.
- Invalid key prefix or missing FABLE/OPUS catalog entry also leaves the previous provider active.
- Local fallback replaces the remote provider configuration and clears the stored external key.
- Existing history, persistent volume, Railway service identity and the unrelated Discord.bot project are untouched by this patch.
