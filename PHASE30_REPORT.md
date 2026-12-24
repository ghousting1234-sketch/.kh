# JARVIS GENESIS — Phase 30 validation note

Date: 2026-12-24

## Production symptom observed

Railway runtime logs recorded remote TurboRouter `POST /v1/chat/completions` requests returning HTTP 200, followed by `ModelResponseError` for an empty or incompatible response body. The public `/v1/chat` endpoint consequently returned HTTP 502 on affected requests. The same time window also contained an Android Moto G20 request to `/v1/chat/stream`.

## Root cause

`ResilientModelProvider` only treated `ModelUnavailableError` as fallback-eligible. `ModelResponseError` was not caught, even though an empty HTTP-200 payload is a failed upstream generation and should be eligible for local contingency when no text has been emitted.

## Fix

- Non-streaming: catch `ModelResponseError` and attempt the configured local Ollama fallback.
- Streaming: catch `ModelResponseError` only before the first remote token, then use local streaming fallback.
- After any remote token has been emitted, do not restart with another provider; this prevents mixed answers.
- Preserve authentication behavior: authentication failures do not silently switch providers.

## Validation

- `python -m compileall -q server/app server/tests`: passed.
- `python -m unittest discover -s tests -v`: 86 tests passed.
- CI, production Docker build, Railway deployment, and a live authenticated chat request must be checked separately before claiming end-to-end production success.

No user prompts, generated answer bodies, API keys, or device tokens are written to logs by this change.
