# JARVIS GENESIS — Phase 80 Provider Fleet Health Scan

## Delivered in Core and authenticated Console

- Adds authenticated endpoint `POST /v1/control/provider/profiles/test-all`.
- Reads the existing encrypted set of saved profiles and tests at most eight profiles sequentially.
- Calls only each provider adapter's non-generative `diagnostics()` method; it never sends prompts or starts inference.
- Persists each result to that profile's existing `last_check` history using the Phase79 safe metadata allowlist.
- Returns a bounded result list with profile ID/label, model ID, reachability, readiness and a constrained status code.
- Returns ready/tested totals so the Console can show one fleet summary.
- Adds a “Testar todos os perfis” button to the Provider Profiles panel.
- Refreshes the list after the scan so each profile's saved health badge and latest check detail update immediately.
- The active provider route is not modified by the fleet scan.

## Security and limits

- Requires the existing administrative Bearer token.
- Dedicated rate limit: two fleet scans per client IP per minute.
- Scan is sequential and capped at eight profiles, avoiding unbounded concurrent upstream probes.
- Exceptions become the safe `provider_unreachable` state; no raw exception, upstream body, prompt or credential is persisted or returned.
- Only the existing encrypted profile store is updated; no new database schema or Android permission.

## Validation

- Full backend regression in the implementation workspace: 221 tests passed.
- Dedicated scan tests pass: auth required, exactly bounded number of saved profiles scanned, status summaries persisted, no generation method invoked, active route unchanged and secrets absent from result/list output.
- Python compileall: passed.
- Node `--check` for updated Console JavaScript: passed.
- Phase80 patch dry-run against the reconstructed Phase79 source: passed.
- GitHub Actions will run the full reconstructed backend regression, Android Debug APK build and Docker checks.

No production Railway deployment, provider credential rotation or persistent data migration is included.
