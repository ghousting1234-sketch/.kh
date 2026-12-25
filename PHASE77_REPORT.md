# JARVIS GENESIS — Phase 77 live provider model catalog

## Delivered

- Adds an authenticated Core endpoint for model discovery from a saved provider profile:
  - `GET /v1/control/provider/profiles/{profile_id}/models`
- Uses the saved profile's server-side credentials; the browser never receives or re-submits the API key for discovery.
- OpenAI-compatible profiles query the provider's `/models` catalog.
- Ollama profiles query `/api/tags` and return installed model names/tags.
- Normalizes, sorts and deduplicates model IDs, limits results to 500, and rejects malformed/unavailable catalogs with safe errors.
- Adds a “Buscar modelos” action and a model selector to the authenticated web Console.
- Selecting a model fills the existing model field; the user must save the profile to persist the selection.
- Model discovery performs no inference, sends no prompt and consumes no generation tokens.

## Security and limits

- Endpoint requires the existing administrative bearer token and is rate-limited.
- Saved keys remain inside the existing encrypted Core configuration; the response contains model IDs only.
- Untrusted model identifiers are rendered with DOM option text, not interpolated HTML.
- No new Android permission, production credential change or data migration is included.

## Validation

- Python compileall passed.
- Four focused tests passed: Ollama sorted/deduplicated catalog, malformed Ollama payload, authentication/HTTP failure handling, and authenticated profile catalog endpoint with secret non-disclosure.
- Node `--check` passed for the updated Console JavaScript.
- Phase77 patch dry-run against the Phase76 reconstructed source passed.
- GitHub Actions performs the full regression suite, APK build and Docker checks.
