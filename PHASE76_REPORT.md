# JARVIS GENESIS — Phase 76 encrypted provider profiles

## Delivered in the reconstructed Core and web Console

- Adds an encrypted provider-profile collection stored under the existing encrypted `control_config` store; no plaintext credentials or new database table are introduced.
- Supports up to eight named profiles, each holding provider type, validated HTTPS base URL, exact model ID, optional vision settings and server-side API key.
- Adds authenticated endpoints:
  - `GET /v1/control/provider/profiles`
  - `POST /v1/control/provider/profiles`
  - `DELETE /v1/control/provider/profiles/{profile_id}`
  - `POST /v1/control/provider/profiles/{profile_id}/test`
  - `POST /v1/control/provider/profiles/{profile_id}/apply`
- List/save/test responses return only `api_key_configured`; never the API key itself.
- Updating a profile with an empty key retains its existing encrypted key.
- Deleting the active profile returns HTTP 409 until another profile is applied.
- Applying a profile performs provider diagnostics first and only switches the active Core provider when `model_ready=true`.
- Test endpoint performs diagnostics only; it does not send a prompt or run a generation.
- Adds a profile manager in the authenticated web Console: select, save/update, test, apply and delete.
- Applying a profile refreshes the active provider overview; direct manual provider configuration clears the saved-profile association.

## Security and compatibility

- API secrets are stored inside the existing AES-GCM encrypted control configuration.
- The web UI never receives saved keys when listing or selecting a profile.
- Existing active provider configuration and encrypted key remain untouched when profile readiness checks fail.
- Reuses the existing HTTPS endpoint validation and provider adapter construction.
- No Railway production deployment, credential rotation, new permissions, or data migration is performed by this PR.

## Validation

- `python -m compileall -q app tests`: passed.
- Four focused provider-profile endpoint tests: passed.
- Node `--check` on the extracted Console JavaScript: passed.
- Phase76 patch dry-run against the Phase75 reconstructed source: passed.
- The full local unittest suite was started but exceeded the local 120-second execution window; GitHub Actions is the authoritative full regression run for this branch.
- Android APK rebuild is included in the standard reconstruction workflow even though this phase changes only Core/API and web Console.
