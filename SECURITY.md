# JARVIS GENESIS — Security review (Phase 3 backend)

## Protections present in the current backend

- Cryptographically random device keys; raw values are returned only during pairing or key creation/rotation.
- HMAC-SHA256 token digests in SQLite; the raw token is not stored by the server.
- Multiple keys per device with listing, rotation and revocation.
- Legacy token migration into the revocable device_keys table on database initialization.
- AES-GCM encryption for server-side message and memory bodies.
- Persistent SQLite rate limits for pairing and authenticated device requests.
- Metadata-only audit events for key and memory lifecycle operations.
- Pairing code is stored in a private file with mode 0600 and is no longer written to application logs.
- Android-side local data still uses Android Keystore and AES-GCM in the current app source.

## Current backend limits and follow-up work

- Pairing file retrieval requires access to the persistent volume at /mnt/frs-data/jarvis/pairing.code. An owner-controlled web enrollment flow is not yet implemented.
- The SQLite rate limiter is suitable for the current single-service/single-replica deployment. Multi-replica deployments should move rate limits and device state to a shared transactional store.
- A pairing operation is single-use in the current app process. Multi-worker atomic enrollment and distributed replay protection still need a shared transaction/lock.
- Device key management is API-only in this phase; Android settings does not yet display, rotate or revoke keys.
- Local Android history deletion is still separate from server-side DELETE /v1/history and DELETE /v1/memory.
- Memory retrieval is keyword-overlap based. Retrieved messages/memories still need stronger trust isolation and a prompt-injection evaluation suite.
- GitHub and Railway OAuth integrations are not implemented. The connector registry honestly reports authorization_required.
- The APK pipeline currently builds debug APKs. No signed release pipeline exists yet.

## Operational safety

- Do not commit pairing codes, device keys, master.key, OAuth credentials or Railway secrets.
- The public repository's Base64/XZ packaging is not encryption.
- Do not run a destructive database migration or clear the existing volume. The current schema upgrade only adds tables and migrates existing device token hashes into the new device_keys table.
- The Discord.bot Railway project and myx-frs-data volume remain outside this branch's change scope.

## Next hardening gates

1. Add an owner-controlled enrollment screen/endpoint and explicit device management UI.
2. Add cross-process/replica transactional pairing protection.
3. Add a shared rate-limit store before scaling horizontally.
4. Connect Android local and remote history/memory deletion with clear user confirmation.
5. Add adversarial prompt-injection tests and retrieval boundaries.
6. Configure and test a signed Android release build.
7. Validate all network and overlay flows on the physical Moto G20.
