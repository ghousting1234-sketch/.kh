# JARVIS GENESIS — Phase 37 validation report

**Branch:** `jarvis-genesis/phase-31-conversations-memory`
**Scope:** device-scoped research workspaces and a conservative evidence ledger.

## Delivered
- Adds `research_workspaces` and `research_sources` using additive SQLite schema creation.
- Workspace titles/questions and source metadata (title, URL, publication date, notes and type) are encrypted at rest.
- Authenticated, per-device endpoints list/create/read/delete workspaces and add/delete source records.
- Optional project association is validated against the authenticated device. Deleting a project unlinks, but preserves, research workspaces and their sources.
- Source URL validation accepts HTTPS only and rejects embedded user credentials, local hostnames and private/special IP literals.
- Every source is marked by the server as `user_added_unverified`. The field is not client-controlled.
- This phase does not fetch, scrape or crawl any URL. The UI and API make no claim that JARVIS consulted or verified manually supplied pages.
- Audit events contain only workspace/source IDs and source type, never URLs, questions or notes.
- Android adds a Pesquisa tab to create workspaces, attach manually supplied references, inspect metadata/status and remove records.

## Local validation

| Check | Result |
|---|---|
| Python `compileall` | PASS |
| Backend unittest discovery | PASS — 110 tests |
| Workspace/source ciphertext-at-rest regression | PASS |
| Device isolation regression | PASS |
| URL/date validation regression | PASS |
| Workspace/project deletion semantics | PASS |
| Android Gradle build | Pending GitHub Actions |
| Production Docker build | Pending GitHub Actions |
| Moto G20 physical acceptance | Not performed |

## Explicit limits
- Manually added sources remain unverified until a future connector actually fetches and records the page.
- HTTPS URL validation is not proof of source authenticity or page contents.
- Search across public sites, extraction, retrieval timestamps, claim-to-source verification and citation generation are not implemented in this phase.
- No production migration, deployment, persistent volume operation or credential change was performed.
