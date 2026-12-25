# Phase 59 — Command Center HUD + Neural Engine Resilience

## HTTP
- `GET /` redirects to `/console` with HTTP 307.
- `/console` remains protected by the existing admin authentication flow.
- `/health` and authenticated `/v1/control/overview` expose sanitized diagnostics only.

## Control Center
- Navy/cyan Reactor HUD visual identity, responsive layout, navigation and operational cards.
- All operational states and metrics must be bound to Core response data; no fabricated agent counts, provider counts or utilization values.
- The page must preserve the existing authentication/session boundary and must not expose admin/device tokens in rendered diagnostics or logs.

## Neural provider resilience
- Transient primary-provider connection and invalid-response errors open a 45-second cooldown.
- While open, a configured/eligible local fallback is used without repeated primary connection attempts.
- A single coordinated post-cooldown probe is allowed. Success resets the circuit; a new transient failure reopens it.
- Authentication and invalid-configuration errors are not silently treated as provider outages or masked by fallback.
- Streaming cannot switch provider after the first remote token has been sent.
- Safe diagnostics report reachability/cooldown/fallback state but never include credentials, prompts or generated content.

## Performance settings
The “Potência ampliada” preset fills existing form controls with a higher context/output budget. It is not auto-applied; the operator must validate and submit. Higher budgets can increase latency and memory usage. It does not modify model weights or guarantee a smarter model.

## Acceptance
1. GET / returns 307 to /console, and a browser can see the existing Control Center authentication screen.
2. Authenticated overview renders the live provider/fallback/cooldown fields without fabricated metrics.
3. With the primary provider transiently unavailable and a local fallback ready, repeated requests during cooldown avoid repeated remote probes.
4. A successful primary probe after cooldown clears the circuit.
5. Auth/config errors remain explicit.
6. Streaming does not change providers after output starts.
7. Backend and Docker CI pass; then verify live Railway deployment and Moto G20 visual behavior separately.
