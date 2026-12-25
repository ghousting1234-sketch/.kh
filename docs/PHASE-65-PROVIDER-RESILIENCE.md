# Phase 65 — Provider directory, resilience and recovery

## Runtime provider directory

`ProviderDirectory` registers provider targets and exposes a UI-safe status snapshot:

- `unverified`: configured but the host has not reported a health check.
- `healthy`: latest host-supplied health check succeeded.
- `unavailable`: latest host-supplied health check failed.
- `disabled`: intentionally disabled by the operator.

The directory routes only through enabled providers with a successful health check. It supports latency updates, explicit enable/disable, and requires a fresh health result after a provider is re-enabled. It exposes provider name, configured model ID, mode, latency, context limit and circuit state, never adapter internals or credentials.

The directory is in-memory. The production host must own persistence and perform actual provider health checks; this package does not pretend that configuration alone proves a provider is online.

## Circuit breaker behavior

Each `ProviderTarget` receives an independent thread-safe circuit breaker by default. The host may inject a configured breaker explicitly.

States:

- `closed`: requests are allowed.
- `open`: requests are skipped after the configured failure threshold.
- `half_open`: after the cooldown, exactly one recovery probe is permitted.
- A successful probe closes and resets the breaker.
- A failed probe reopens it and restarts the cooldown.

Defaults are three transient failures and a 30-second recovery timeout. Both can be configured per provider.

The gateway skips circuit-open providers and continues through the finite, prequalified fallback list. A provider is attempted at most once per generation. Authentication, policy and cancellation errors do not trigger fallback or count as transient circuit failures.

## Safe diagnostics

`CircuitBreaker.snapshot()` and `ProviderDirectory.snapshot()` expose status metadata only. They do not expose prompt text, model responses, adapter objects or credentials.

## Validation

Tests use an injected monotonic clock and fake adapters; they do not sleep or call a live provider. They cover health gating, enable/disable, re-verification after enabling, circuit transitions, one-probe behavior, successful recovery, failed recovery, gateway skipping, fallback reporting, and authentication fail-closed behavior.

## Integration boundary

Directory health and circuit state currently live in the server process and reset when the process restarts. The production host must perform live health checks, expose snapshots to the native Diagnostics/Provider Lab UI, persist enabled/model configuration securely, and decide whether multi-worker deployments need shared breaker state. This PR does not change production Railway configuration.
