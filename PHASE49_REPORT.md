# Phase 49 — Supervised One-shot Tool Execution

## Implemented
- Adds an authenticated executor for the five fixed Phase 48 tools only. Dispatch uses explicit branches to existing internal handlers; no reflection, model-supplied callable, shell, arbitrary code, generic HTTP, credentials or filesystem writes.
- Execution requires a prior approval and a second exact phrase: `EXECUTAR FERRAMENTA`.
- A SQLite `BEGIN IMMEDIATE` transaction and conditional state update atomically consume the grant before the handler runs. Parallel requests cannot execute the same authorization twice.
- Revalidates device/resource ownership, exact arguments, policy version, expiry, encrypted payload and canonical SHA-256 scope before consumption.
- A consumed authorization is never retried, even after handler failure. States distinguish `executing`, `completed` and `failed`.
- Executions interrupted for more than 300 seconds are marked `failed` on status retrieval; they are not retried and the authorization remains consumed.
- Retention prunes only terminal authorizations and deletes their associated encrypted result rows; active, approved and executing authorizations are preserved.
- Execution results are encrypted at rest, SHA-256 identified and retrievable through a device-scoped endpoint. Audit events contain metadata only.
- Android adds a second confirmation prompt, one-shot execution and result/status review. Confirmation text is sent without trimming, preserving exact-match enforcement.
- Android version: 4.9.0 / versionCode 55.

## Limits
- The fixed tools remain restricted to allowlisted research fetches, extractive synthesis, claim-to-evidence mapping, private memory search and project-file reading.
- Public fetch preserves the Phase 45 HTTPS allowlist, redirect refusal, response-size limits and rate limiting.
- No arbitrary shell/code execution, generic HTTP, credential access, filesystem writes, OS control, autonomous execution, retry or production deployment.

## Validation
- Local: 151 backend tests, 9 isolated sandbox tests and Python compileall — PASS.
- Phase49 overlay and follow-up hardening patch both apply cleanly to the Phase48 source — PASS.
- GitHub Actions Android Gradle, Core Docker and isolated sandbox Docker/smoke test: pending.
- Physical Moto G20 acceptance test and Railway production deployment have not been performed.
