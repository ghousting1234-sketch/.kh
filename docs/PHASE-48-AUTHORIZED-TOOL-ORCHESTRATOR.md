# Phase 48 — Authorized Tool Orchestrator

## API
- `GET /v1/tools/catalog`
- `GET /v1/tool-authorizations`
- `POST /v1/tool-authorizations`
- `GET /v1/tool-authorizations/{id}`
- `POST /v1/tool-authorizations/{id}/request-approval`
- `POST /v1/tool-authorizations/{id}/approve`
- `POST /v1/tool-authorizations/{id}/reject`
- `POST /v1/tool-authorizations/{id}/revoke`

## Fixed catalog
Catalog version 1.0 contains only:
`research.fetch_public_source`, `research.synthesize`, `research.map_claim`, `memory.search`, `project.read_file`.
Every entry is approval-gated and marked `execution_available=false`. Unknown IDs and dangerous classes (shell, arbitrary code, generic HTTP, credential access, filesystem write) are rejected.

## Scope binding
The API validates exact argument keys and types, paired-device identity, research/project ownership and URL restrictions. Each request stores a SHA-256 digest over canonical tool ID, normalized arguments, purpose and policy version. Payload is encrypted at rest. TTL is constrained to 1–30 minutes, with one use maximum and per-device creation/retention quotas.

## Approval and state
Approval requires the exact phrase `AUTORIZAR FERRAMENTA`. Approve, reject, revoke and expiry are separately represented. An approval is not execution. Every response carries `execution_available=false` and `execution_started=false`; the phase contains no executor endpoint.

## Audit and limits
Audit records include identifiers, state transitions and scope digest, but omit raw arguments, purpose, prompts and secrets. No external plugin or service is invoked. Execution, retry and result capture are explicitly deferred to a later supervised-execution phase.
