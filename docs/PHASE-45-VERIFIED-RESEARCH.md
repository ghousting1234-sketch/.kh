# Phase 45 — Verified public-page research

## Goal

Advance Master requirements 021–040 and 051–080 with a bounded, auditable first research connector. This is a deliberately small allowlisted fetcher, not universal web search or deep research across thousands of sites.

## API

`POST /v1/research/{research_id}/fetch` requires the normal paired-device bearer token and `X-Device-ID`. Example body:

```json
{"url":"https://docs.python.org/3/","source_type":"documentation"}
```

Allowed hosts: `docs.python.org`, `developer.android.com`, `docs.github.com`, `github.com`, `raw.githubusercontent.com`, `fastapi.tiangolo.com`, `en.wikipedia.org`, `pt.wikipedia.org`. HTTPS/443 only. Redirects are rejected rather than followed. Responses must be HTML/XHTML/plain text and are streamed with a 1 MB cap. A per-device limiter allows 8 fetches/minute.

The server extracts a page title and a bounded 12,000-character text excerpt. Script/style/navigation/header/footer content is excluded. The stored source payload is encrypted at rest and includes URL, type, fetch timestamp, content type, byte count, SHA-256 and `verification_status=fetched_public_page`. Manual references remain `user_added_unverified`.

## Android

Research detail now exposes **CONSULTAR PÁGINA**. It displays the source state, extracted excerpt and digest. Manual reference creation is explicitly described as metadata-only and unverified.

## Security and privacy

- Authenticated device scope is checked before network access.
- Domain allowlist, HTTPS and port 443 are enforced before opening a connection.
- Redirect following is disabled; response size, media type, timeout and request rate are bounded.
- Proxy environment variables are ignored (`trust_env=false`).
- Only source metadata and a bounded excerpt are persisted, encrypted; audit records contain host, byte count and digest, not page content.
- HTML is parsed as text; it is never interpreted as instructions or executed.

## Validation

- Backend: 129 tests pass, including allowlist rejection before network, successful mocked page extraction/encrypted storage, and redirect rejection.
- Sandbox runner: 9 tests pass.
- Python compileall: pass.
- Android Gradle build and Docker CI: pending workflow.
- Live public-domain fetch and physical Moto G20 acceptance: not performed.

## Known limits

This phase is not general search, does not crawl links, does not rank sources, does not establish that page claims are true, and does not synthesize a cited research report. DNS pinning/adversarial network isolation and live deployment review remain separate security gates.
