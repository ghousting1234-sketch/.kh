# Phase 48 — Authorized Tool Orchestrator

## Implemented
- Versioned, closed catalog containing five read/research tools:
  - `research.fetch_public_source`
  - `research.synthesize`
  - `research.map_claim`
  - `memory.search`
  - `project.read_file`
- Unknown tools and tool classes for shell, arbitrary code, generic HTTP, credential access and filesystem writes are blocked.
- Strict argument schemas, paired-device authentication, resource ownership checks and TTL between 1 and 30 minutes.
- Each request is bound to canonical tool ID, normalized arguments, purpose and policy version through a SHA-256 scope digest.
- Authorization payloads are encrypted at rest. Limits: 20 creation requests/minute, 50 active and 100 retained per device, one use maximum.
- Approval requires exact phrase `AUTORIZAR FERRAMENTA`. Request, approval, rejection, revocation and expiry are distinct states.
- Audit events contain metadata only, never purpose, arguments, prompts or credentials.
- Android adds Ferramentas tab for catalog browsing, authorization requests, review and approval. UI and API always state that no action was executed.
- Android version: 4.8.0 / versionCode 54.

## Explicit non-capabilities
This phase does not execute tools. There is no executor endpoint, plugin call, arbitrary HTTP request, shell runner, source mutation or autonomous action. Approval records a one-use authorization only; the supervised executor is a later phase.

## Validation
- 144 backend tests pass locally.
- 9 isolated sandbox tests pass locally.
- Python compileall passes.
- GitHub Actions Android Gradle and Docker validation pending.
- No physical Moto G20 acceptance test and no Railway production deployment have been performed.
