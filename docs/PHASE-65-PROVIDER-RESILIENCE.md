# Phase 65 — Provider resilience and circuit breaker

## Runtime behavior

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

`CircuitBreaker.snapshot()` exposes only state, failure count, threshold, recovery timeout and whether a probe is in flight. It does not expose prompt text, model responses or credentials.

## Validation

Tests use an injected monotonic clock; they do not sleep or call a live provider. They cover open/half-open/closed transitions, one-probe behavior, successful recovery, failed recovery, invalid configuration, gateway skipping, fallback reporting, and authentication fail-closed behavior.

## Integration boundary

Circuit state currently lives in the server process and resets when the process restarts. The host must expose sanitized snapshots to the native Diagnostics/Provider Lab UI and decide whether multi-worker deployments need shared breaker state. This PR does not change production Railway configuration.
