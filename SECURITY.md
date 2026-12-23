# JARVIS GENESIS — Security review

This documents protections and risks present in the current 2.4 source.

## Protections present

- Device tokens are generated with Python secrets; the raw token is returned at enrollment.
- Server stores an HMAC-SHA256 token digest using a random 32-byte master key.
- The master key is created with restrictive file permissions and stored under JARVIS_DATA_DIR.
- Server messages and memories use AES-GCM.
- Android message bodies and device credentials use AES-GCM keys in Android Keystore.
- Microphone capture is user initiated.
- OverlayService is declared exported=false.
- Android cleartext traffic is disabled.
- Local shortcuts are allowlisted; no arbitrary shell executor exists.

## Findings to fix

### Pairing secrets are logged
The server logs JARVIS_FIRST_PAIRING_CODE at first boot and JARVIS_NEXT_PAIRING_CODE after each successful pairing. Anyone with access to service logs may be able to enroll a device during the validity window. Replace this with an owner-controlled, short-lived enrollment flow and redact secrets from routine logs.

### No key rotation or revocation
Pairing issues a device token, but there are no routes to list, rotate or revoke existing device credentials. A lost device cannot currently be remotely revoked through the API.

### Pairing rate limit is process-local
The six-attempt/ten-minute limiter is an in-memory dictionary. It resets at restart and is not shared between replicas. Chat and memory routes have no general rate limiter.

### Local and server deletion differ
Android clear-history only deletes local messages. Server-side messages and memories remain until DELETE /v1/memory is called. The app does not call this endpoint or clearly explain the difference.

### Retrieved content is not strongly isolated
Retrieved messages/memories are inserted into model context. The prompt labels them as data, but there is no separate trust boundary or prompt-injection evaluation suite.

### Database and key share a volume
AES-GCM protects database contents at rest, but the key and database are in the same persistent data directory. Backups and volume access must be protected.

### Release hardening
The published APK is a debug build and is marked debuggable. No protected release-signing pipeline exists.

## Operational notes

The repository is public. Base64/XZ packaging is not encryption and must never be used to conceal secrets. Do not commit pairing codes, tokens, private keys, OAuth credentials or Railway secrets. The Discord.bot service and myx-frs-data volume remain outside this change scope.

## Security gates

1. Remove pairing secrets from normal logs and CI output.
2. Add durable rate limiting and replay/concurrency tests.
3. Add per-device key rotation and revocation.
4. Add session-aware history/memory deletion and clear local/server semantics.
5. Add prompt-injection and retrieval-boundary tests.
6. Produce a signed release APK.
7. Validate pairing, chat, overlay and permissions on the physical target device.