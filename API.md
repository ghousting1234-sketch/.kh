# JARVIS GENESIS — API reference (current implementation)

Base URL compiled into the current Android build: https://web-production-995f3f24.up.railway.app

This page documents only routes found in server/app/main.py.

## Authentication

Protected routes use Authorization: Bearer <device_token> and X-Device-ID: <device_id>. The server stores an HMAC digest of each token. Pairing returns the token once; Android stores it encrypted with Android Keystore.

## Implemented routes

- GET /health — unauthenticated health response. Checks whether the configured model appears in Ollama's model list. Presence in the list is not proof that generation works.
- POST /v1/pair — request JSON: pairing_code and device_id. Returns device_token, device_id and a message. Pairing code rotates after successful enrollment. Default device limit is four.
- POST /v1/chat — protected. Request JSON: device_id and message. Returns response and engine. Calls Ollama /api/chat without streaming.
- GET /v1/memory/search?q=... — protected. Returns items and count. Search is keyword overlap, not semantic vector retrieval.
- POST /v1/memory/remember — protected. Request JSON: content and optional tag. Stores encrypted memory.
- DELETE /v1/memory — protected. Deletes server-side messages and memories for that device. It does not clear Android's local SQLite history.
- GET /v1/connectors — protected. Reports integration states. GitHub/Railway need authorization; files need device permission; Roblox Studio needs a desktop bridge.
- GET /v1/status — protected. Returns device identifier, engine and stored message/memory counts.

## Missing requested routes

The requested POST /v1/auth/pair and POST /v1/auth/keys do not exist; Android currently calls POST /v1/pair. Key listing, rotation and revocation are also absent. Individual memory deletion, sessions, history export, connector OAuth and tool-execution endpoints are not implemented.

The current device token is a JARVIS-issued credential. It is not an OpenAI/Anthropic/Google provider key.