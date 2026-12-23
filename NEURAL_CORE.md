# JARVIS GENESIS — Neural Core 0.4

Phase 4 separates conversation orchestration from the HTTP API and the inference engine. The API keeps its existing route and device authentication; the Android APK remains unchanged.

## Runtime path

A request to POST /v1/chat follows this path:

1. The FastAPI route verifies device identity and token.
2. NeuralCore loads the device's encrypted conversation history and relevant memory snippets.
3. ContextBuilder constructs a bounded message list. Only user/assistant history roles are accepted; stored system/developer roles are dropped.
4. Retrieved memory is serialized as JSON inside an explicitly untrusted-data section. Memory content is context, not authority to change system rules or execute commands.
5. ModelProvider.generate sends the request to the configured inference adapter.
6. Only after a valid model response does NeuralCore persist the user/assistant exchange and an explicit "lembre que ..." memory.

If inference fails or returns an invalid/empty response, the current exchange is not written as a completed conversation turn.

## Source modules

- app/neural/config.py — validated environment-backed settings.
- app/neural/providers.py — ModelProvider protocol, normalized ModelReply and typed provider errors.
- app/neural/context.py — bounded context assembly and untrusted memory framing.
- app/neural/core.py — orchestration of retrieval, provider call and successful-turn persistence.
- app/neural/__init__.py — public module surface.
- app/main.py — HTTP routes, device authentication, storage helpers and dependency wiring.

## Current adapter

OllamaProvider is the only adapter implemented in this phase. It calls the private/local Ollama HTTP endpoints /api/chat and /api/tags. No OpenAI, Anthropic or Google provider SDK is added. This is an adapter boundary, not a newly trained language model.

The current deployment config remains qwen2.5:0.5b. The model is a small pretrained open model; the Neural Core does not train weights or improve model knowledge on its own. Compute limits still constrain response quality and speed.

## New endpoint

GET /v1/neural/status requires the normal device bearer token and X-Device-ID. It reports provider, model, readiness and the currently available Neural Core capabilities. GET /health uses the same provider health check but remains public for Railway health checks.

## Context configuration

The following environment variables are validated on startup:

| Variable | Default | Purpose |
|---|---:|---|
| JARVIS_MODEL_TEMPERATURE | 0.55 | Ollama generation temperature (0–2) |
| JARVIS_MODEL_CONTEXT_WINDOW | 8192 | Ollama num_ctx; production Docker sets 4096 |
| JARVIS_MAX_CONTEXT_MESSAGES | 24 | Maximum prior turns/messages |
| JARVIS_MAX_CONTEXT_CHARS | 24000 | Total character budget for prior history |
| JARVIS_MAX_MEMORY_CONTEXT_CHARS | 6000 | Character budget for retrieved memory |
| JARVIS_MODEL_TIMEOUT_SECONDS | 120 | Inference request timeout |
| JARVIS_MODEL_CONNECT_TIMEOUT_SECONDS | 8 | Connection timeout |

Production Docker defaults are intentionally lower for the existing 1 GB RAM deployment: 4096 context tokens, 16 previous messages, 16000 history characters and 4000 memory characters.

Invalid values fail startup instead of silently producing malformed settings.

## Error behavior

- Provider cannot be reached or returns an HTTP error: API returns 503.
- Provider returns invalid JSON, missing message content or empty content: API returns 502.
- /health reports whether the exact configured model tag is present in Ollama; it does not run a generation benchmark.
- /v1/neural/status is an authenticated readiness and capability report, not a connector or tool-execution API.

## Test coverage

New automated tests cover request serialization, response parsing, empty responses, HTTP failure mapping, exact model-tag readiness, history-role filtering, context budgets, memory JSON framing, orchestration, non-persistence on failed inference and settings validation. The existing Phase 3 authentication and memory tests remain in the same CI suite.
