# Phase 47 — Claim-to-Evidence Mapping

## Implemented
- Authenticated endpoint: `POST /v1/research/{research_id}/claims/check`.
- Accepts a user claim (8–1,500 characters) and maps it to candidate sentences from pages fetched by the Core and marked `fetched_public_page`.
- Each evidence item includes stable `[S{id}]` citation, source title, URL, content SHA-256, fetch timestamp, matched terms, lexical coverage and a `candidate_context_requires_human_review` relation.
- User-added `user_added_unverified` references are excluded.
- No matching excerpt returns `insufficient_evidence`; this is not a conclusion that the claim is false.
- Results are encrypted, device/workspace-scoped, limited to 20 per workspace and flagged stale when the source set changes.
- Android adds a claim prompt, evidence list and saved latest-map panel.
- Android version 4.7.0 / versionCode 53.

## Safety and evidence limits
This phase is evidence mapping, not automatic fact-checking. Keyword overlap can miss synonyms, negation, qualifiers, temporal context and causal relationships. The app does not label a claim true or false. Each candidate passage requires human inspection in its original source and context.

## Validation
- 137 backend tests pass locally.
- 9 isolated sandbox tests pass locally.
- Python compileall passes.
- Android Gradle and Docker validation through GitHub Actions is pending.
- No physical Moto G20 acceptance test or Railway production deployment has been performed.
