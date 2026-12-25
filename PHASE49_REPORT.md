# Phase 49 — Supervised One-shot Tool Execution

## Implemented
- Adds an authenticated executor for the five fixed Phase 48 tools only. Dispatch uses explicit branches to existing internal handlers; no reflection or model/client-supplied callable.
- Execution requires prior approval using `AUTORIZAR FERRAMENTA` and a separate exact confirmation: `EXECUTAR FERRAMENTA`.
- A SQLite `BEGIN IMMEDIATE` transaction and conditional state update atomically consume the grant before the handler runs. Concurrent requests cannot execute the same authorization twice.
- Revalidates device/resource ownership, arguments, policy version, encrypted payload and canonical SHA-256 scope, and expiry immediately before consumption.
- A consumed authorization is never retried, even after a handler failure. States distinguish `executing`, `completed` and `failed`.
- Execution results are encrypted at rest, SHA-256 identified and retrievable through a device-scoped endpoint. Audit events contain metadata only.
- Android adds a second confirmation prompt, one-shot execution and result/status review.
- Android version: 4.9.0 / versionCode 55.

## Limits
- The fixed tools remain restricted to allowlisted research fetches, extractive synthesis, claim-to-evidence mapping, private memory search and project-file reading.
- Public fetch preserves the Phase 45 HTTPS allowlist, redirect refusal, response-size limits and rate limiting.
- No arbitrary shell/code execution, generic HTTP, credential access, filesystem writes, OS control, autonomous execution, retries or production deployment.

## Validation
- Local: 149 backend tests, 9 isolated sandbox tests and Python compileall — PASS.
- GitHub Actions Android Gradle, production Docker and isolated sandbox Docker/smoke test: pending.
- Physical Moto G20 acceptance test and Railway production deployment have not been performed.
