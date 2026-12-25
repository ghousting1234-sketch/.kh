# Phase 49 — Supervised one-shot tool execution

## API
- `POST /v1/tool-authorizations/{id}/execute` consumes an approved authorization and runs its exact fixed scope.
- `GET /v1/tool-authorizations/{id}/execution` returns execution state and the encrypted-at-rest result after completion.

## Authorization and execution
- Execution requires Phase 48 approval (`AUTORIZAR FERRAMENTA`) plus a separate exact phrase (`EXECUTAR FERRAMENTA`).
- The Core revalidates device/resource ownership, exact arguments, policy version, expiry, decrypted payload and scope SHA-256 before execution.
- A `BEGIN IMMEDIATE` transaction changes `approved` to `executing`, writes `execution_consumed_at`, and creates one execution-result row. A conditional update makes the grant one-shot under concurrent calls.
- The dispatcher has five explicit branches to existing internal handlers. It does not resolve model-supplied function names, run shell commands, execute arbitrary code or make arbitrary HTTP requests.
- Public fetch continues to enforce the HTTPS hostname allowlist, disable redirects, limit response size and rate-limit calls.
- Outcomes are `completed` or `failed`; even failure consumes the grant and cannot be retried. A new run requires a new authorization.
- An `executing` run older than 300 seconds is marked `failed` with a sanitized interruption code during status retrieval. It is never resumed or retried.
- Authorization retention deletes only terminal rows and their linked encrypted results; live draft, awaiting-approval, approved and executing records are preserved.
- Android sends the confirmation text unchanged, so the server's exact phrase check cannot be bypassed by client-side trimming.
- Result JSON is encrypted at rest and SHA-256 identified. Audit events do not record raw arguments, purposes, results or exception text.

## Explicit exclusions
No shell, arbitrary Python, generic HTTP, credential access, filesystem writes, OS control, autonomous or background execution, retries, or Railway production deployment.
