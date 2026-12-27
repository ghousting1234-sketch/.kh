# JARVIS GENESIS — Phase 81 Provider Check Timeline

## Delivered in Core and authenticated Console

- Extends the Phase79 encrypted provider-profile health record with a bounded `check_history` timeline.
- Stores the latest 20 checks per saved profile; older entries are pruned on every write.
- Each entry contains UTC timestamp, model ID, reachable/readiness flags, allowlisted status code and a constrained check kind (`profile` or `candidate`).
- Existing `last_check` and `last_candidate_check` fields remain available for fast current-state display.
- Profile list responses return the latest 20 sanitized events, newest first.
- Console renders a chronological list for the selected profile using DOM text nodes, not HTML interpolation.
- Empty profiles show an explicit no-history message; switching to the new-profile form clears the previous timeline.

## Security and limits

- Timeline stays inside the existing encrypted provider-profile configuration.
- Retention is hard-capped at 20 entries per profile (maximum eight profiles).
- No prompts, completions, raw exception strings, upstream bodies, URLs, API keys or other credentials are recorded.
- Status values are allowlisted; check kinds are reduced to `profile` or `candidate`.
- No new database table, Android permission or production deployment.

## Validation

- Phase81 focused tests pass: history cap, newest-first ordering, safe kind/status fields, and secret/raw-error non-disclosure.
- Phase80 fleet scan and Phase79 persistence regressions also pass in the implementation workspace.
- Python compileall and Node `--check`: pass.
- Phase81 patch dry-run against exact reconstructed Phase80 source: pass.
- GitHub Actions will perform the full backend regression, Android Debug APK build and Docker checks.
