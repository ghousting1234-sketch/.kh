# Phase 64 — Live provider HTTP adapters

## Added adapters

### OpenAI-compatible gateway

`OpenAICompatibleAdapter` sends a non-streaming chat completion request to:

`{base_url}/chat/completions`

It accepts an explicitly supplied HTTPS endpoint, server-side API key and exact model ID. The API key is injected into the adapter at runtime and sent only as a Bearer header. It is not placed in an Android resource, source file, response object or log.

Example server-side wiring:

```python
from genesis_foundation import (
    OpenAICompatibleAdapter,
    ProviderTarget,
    ModelCapability,
    TaskKind,
)

remote = ModelCapability(
    provider="openrouter",
    mode="remote",
    supported_kinds=frozenset({
        TaskKind.CHAT, TaskKind.REASONING, TaskKind.RESEARCH,
        TaskKind.CODING, TaskKind.DATA,
    }),
    modalities=frozenset({"text"}),
    max_context_tokens=32768,  # Set from verified model metadata, not guessed.
)
adapter = OpenAICompatibleAdapter(
    base_url="https://openrouter.ai/api/v1",
    api_key=server_secret,
)
target = ProviderTarget(remote, configured_model_id, adapter)
```

The model ID, context size, task support and API key must come from the operator's actual provider configuration/catalog. The example context size is illustrative and must be replaced with verified metadata before production use.

### Ollama

`OllamaChatAdapter` sends non-streaming chat requests to `/api/chat`, accepts a local loopback HTTP endpoint or a configured HTTPS endpoint, and returns only validated text. A remote plaintext HTTP endpoint is rejected unless the host explicitly opts into that risk.

## Reliability and privacy behavior

- Explicit timeouts and bounded response-body size.
- HTTP status mapped into typed failure classes: authentication, rate limit, timeout, unavailable, or invalid response.
- Rejects malformed JSON, empty content and incompatible response shapes.
- Supports text content parts and visible refusal text from OpenAI-compatible responses.
- Does not log prompts, completions, authorization headers, or raw provider error bodies.
- Credentials are constructor-injected by the server host. This package does not read credentials from the APK, files, or environment.
- No live key, model ID, account or provider quota is included in this PR.

## Verification

The fake-transport tests verify request paths, JSON payloads, authorization header placement, output parsing, malformed bodies, status mapping, timeouts, connection failures, size caps and URL security rules.

These tests prove adapter behavior against deterministic fixtures. They do not prove that an operator's live key/model is valid or that a production backend is wired to this package.
