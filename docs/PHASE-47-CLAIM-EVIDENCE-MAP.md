# Phase 47 — Claim-to-Evidence Mapping

## API
`POST /v1/research/{research_id}/claims/check`

Request JSON:
`{"claim": "A statement to map against the consulted sources."}`

The claim must be 8–1,500 characters. The endpoint only examines source excerpts previously fetched by this Core and marked `fetched_public_page`. Manually supplied references marked `user_added_unverified` are never used.

Each candidate item contains:
- `[S{id}]` citation and source ID;
- title and URL;
- content SHA-256 and fetch timestamp;
- matched terms and lexical coverage;
- relation `candidate_context_requires_human_review`.

Statuses are `candidate_evidence_found` and `insufficient_evidence`. There is deliberately no `true`, `false`, `verified` or `contradicted` status. Missing a lexical match does not imply that a claim is false.

## Persistence and authorization
Maps are encrypted at rest, isolated by authenticated device and workspace, limited to the latest 20 per workspace, and marked stale if the source set changes. Audit events contain IDs, counts, status and source snapshot hash, not the claim or excerpt text.

## Method limitations
The matcher uses deterministic keyword overlap and sentence extraction. It is not semantic inference, does not understand every negation/qualifier or causal relation, and cannot judge a source's truthfulness, quality or freshness. Human review against the original source context is mandatory.
