# JARVIS GENESIS 3.5.0 — Phase 16: Control Center & Provider Gateway

**Phase:** 16 — private Control Center, runtime configuration and provider gateway
**Backend:** FastAPI 0.7.0

## Included

- Added responsive `/console` operations dashboard with overview, telemetry, neural settings, provider configuration and security guidance.
- Added separate administrative Bearer authentication via `JARVIS_CONTROL_TOKEN` (minimum 32 characters), constant-time comparison and persistent per-IP rate limits. Missing/weak admin configuration fails closed with HTTP 503.
- Added bounded, validated runtime controls for temperature, context/history budgets, fast/deep timeouts, queue capacity, token budgets and workload-routing thresholds.
- Runtime settings are applied to the live `NeuralCore` and `ReasoningEngine` and persisted in SQLite as AES-GCM ciphertext using the existing persistent master key.
- Added OpenAI Chat Completions-compatible provider supporting text, SSE streaming and consented JPEG image messages. It uses the existing shared inference lock.
- Provider credentials are encrypted at rest and never returned by APIs or inserted into the browser page. The browser keeps the admin token only in memory.
- Added a provider-catalog connectivity test that performs `GET /models`; it does not run a generation or send a prompt.
- External provider use is opt-in. No external API key is generated, requested, or activated by default.
- Added strict HTTPS/host/port/path validation for external endpoints and blocked obvious localhost/private-IP destinations.
- Public health and private neural status now identify the active provider rather than hard-coding Ollama.

## Safety and operational boundaries

- Set `JARVIS_CONTROL_TOKEN` as a Railway secret variable before opening the administrative API. Do not put it in Git, APK assets, HTML, logs, or public issues.
- External model APIs can incur third-party usage charges. The panel warns the operator and does not activate a remote provider until the operator submits a working endpoint, exact model ID and key, passes the catalog check, and chooses Save & Apply.
- A catalog check confirms the exact model ID is listed. It cannot prove that a given remote model accepts image input; multimodal capability must be confirmed with the provider's documentation/model specification before enabling vision.
- Runtime queue, token and context controls remain bounded. Values cannot raise the current Railway memory cap.
- No Android permission, screen-capture behavior, device key, pairing flow, persistent data volume, or Discord.bot service is changed by this phase.

## Local validation

- `python -m compileall -q app tests`: passed.
- `python -m unittest discover -s tests -v`: **63 tests passed**.
- Test coverage includes admin fail-closed auth, constant-time token gate path, safe parameter bounds, encrypted secret storage, no secret disclosure, provider model discovery, image-message mapping and SSE token streaming.
- No production deploy or external API call is claimed by this report.

## Deployment configuration still required

Create a private Railway variable named `JARVIS_CONTROL_TOKEN` with a high-entropy value (at least 32 characters). Keep it in Railway's sealed variable store. The Control Center is served at `/console` after the phase is merged and deployed.
