# Phase 13 — Streaming progress heartbeats

The SSE endpoint emits a small `progress` event every 12 seconds while the model has not produced its next token. Token and terminal events keep their existing shape. The Android client handles progress separately from answer text and updates the processing timer/status on screen.

This keeps the client informed during slow first-token or inter-token periods and reduces idle timeouts in intermediaries that close silent streaming connections. It does not change the Ollama inference deadline, model weights or compute performance.

The progress event contains only elapsed milliseconds and a fixed status message; it never echoes prompt or model output. Client cancellation continues to cancel the iterator and release the inference slot.

Validation: regression test verifies a progress event is emitted during a delayed token stream and that the original meta/token/done event sequence remains intact.
