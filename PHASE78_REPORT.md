# JARVIS GENESIS — Phase 78 candidate model readiness check

## Delivered

- Adds authenticated endpoint:
  - `POST /v1/control/provider/profiles/{profile_id}/models/test`
- Accepts a candidate model ID from the profile catalog and constructs a temporary provider configuration for that ID.
- Runs the provider's non-generative diagnostics method to verify provider reachability and model availability.
- Returns readiness/status only; it does not return credentials, change the saved model, modify the active provider, or execute inference.
- Adds a “Testar modelo escolhido” action beside the model selector in the authenticated Console.
- Model selection fills the existing profile model field; save/update remains a separate explicit action.
- Failed/cancelled checks leave the saved and active routes untouched.

## Security and limits

- Existing administrative bearer authentication and dedicated per-IP rate limit.
- Candidate ID is validated and bounded to 160 characters.
- Diagnostics calls only provider model/catalog availability checks; no prompt, completion or tokens are requested.
- The profile's existing encrypted key remains server-side and is used only to authenticate the diagnostics request.

## Validation

- Python compileall passed.
- Five focused tests passed individually: candidate check auth/read-only/no-persist, saved profile catalog auth/secret non-disclosure, Ollama catalog normalization, malformed catalog handling, and Ollama HTTP/auth error handling.
- Node `--check` passed for updated Console JavaScript.
- Phase78 patch dry-run against Phase77 source passed.
- GitHub Actions will run complete backend regression, Android Debug APK build and Docker checks.
