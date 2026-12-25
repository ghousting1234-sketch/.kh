# JARVIS GENESIS — Phase 79 Provider Health History

## Implemented in Core and authenticated Console

- Persists the latest saved-profile diagnostics and latest candidate-model diagnostics inside the existing encrypted `provider_profiles` value stored by the Core.
- Adds only a small summary: UTC timestamp, model ID, reachability, readiness and a constrained status code.
- Saved profile tests update `last_check`; candidate model checks update `last_candidate_check`.
- Applying a profile refreshes its health record before the readiness gate; an unsuccessful check leaves the active provider untouched.
- Profile list responses expose those safe fields only, never the API key or raw diagnostics.
- Console profile selector shows `pronto`, `verificar` or `não testado`, and the selected profile detail shows the latest check time/model and candidate result.
- After a test, the Console refreshes the profile list so the saved summary is immediately visible.

## Security and failure handling

- Health records reuse the already encrypted server-side provider profile store; no new table or plaintext credential field is created.
- Status strings are allowlisted to known provider diagnostic codes. Unexpected text is replaced with `unknown` before persistence and display.
- No prompt, completion, response body, exception detail, URL, API key or other provider secret is retained in health history.
- Candidate checks remain non-generative and do not modify the saved or active model.

## Validation

- Python `compileall`: pass.
- Three focused tests pass: saved profile check persistence, candidate check separation/read-only behavior, and model catalog secret non-disclosure.
- Node `--check` for the updated Console script: pass.
- Phase79 patch dry-run against the exact Phase78 reconstructed source: pass.
- GitHub Actions will run the full backend regression, APK build and Docker checks.

No production Railway deployment, persistent database migration, credential rotation, or Android permission change is included.
