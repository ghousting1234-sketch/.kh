# JARVIS GENESIS — Phase 12 verification report

**Evolution:** 3.2.0
**Phase:** 12 — bounded inference admission
**Android versionCode:** 32

## Implemented

1. Adds `JARVIS_MAX_PENDING_REQUESTS` (default 2; valid 0–16).
2. Enforces an active-plus-pending cap before the first await, avoiding an unbounded queue of lock waiters.
3. Rejects requests above capacity with an explicit busy response; accepted requests still obey fast/deep queue deadlines.
4. Exposes pending/active counts and configured capacity through authenticated telemetry and the Core screen.
5. No prompt, response text, device ID, token or credentials are included in telemetry.

## Local validation

- Python compileall: passed.
- Backend tests: **43 passed**.
- Regression test covers one active + one pending request, immediate rejection of a third request, and counter cleanup.
- Clean source-patch replay passed.
- GitHub Actions Kotlin/Gradle build: pending.

## Not yet validated

- Physical Moto G20 behavior.
- Live Railway production inference and queue metrics.
- Cold-start recovery (scheduled for Phase 13).

## Protected resources

No changes to `main`, Railway production, `/mnt/frs-data`, or the separate `Discord.bot` project.
