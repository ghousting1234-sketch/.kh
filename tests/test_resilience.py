import unittest

from genesis_foundation import (
    CircuitBreaker,
    CircuitState,
    Complexity,
    FailureKind,
    IntelligentRouter,
    ModelCapability,
    NoCapableProvider,
    ProviderCallError,
    ProviderGateway,
    ProviderTarget,
    RoutingRequest,
    TaskKind,
)


class FakeClock:
    def __init__(self, value=100.0):
        self.value = value

    def __call__(self):
        return self.value

    def advance(self, seconds):
        self.value += seconds


class CircuitBreakerTests(unittest.TestCase):
    def test_starts_closed_and_allows_requests(self):
        breaker = CircuitBreaker()
        self.assertEqual(breaker.state, CircuitState.CLOSED)
        self.assertTrue(breaker.allow_request())

    def test_opens_after_threshold_and_blocks_until_recovery_timeout(self):
        clock = FakeClock()
        breaker = CircuitBreaker(
            failure_threshold=2,
            recovery_timeout_seconds=5,
            clock=clock,
        )
        breaker.record_failure()
        self.assertEqual(breaker.state, CircuitState.CLOSED)
        breaker.record_failure()
        self.assertEqual(breaker.state, CircuitState.OPEN)
        self.assertFalse(breaker.allow_request())
        clock.advance(4.9)
        self.assertFalse(breaker.allow_request())

    def test_half_open_allows_exactly_one_probe(self):
        clock = FakeClock()
        breaker = CircuitBreaker(
            failure_threshold=1,
            recovery_timeout_seconds=3,
            clock=clock,
        )
        breaker.record_failure()
        clock.advance(3)
        self.assertTrue(breaker.allow_request())
        self.assertEqual(breaker.state, CircuitState.HALF_OPEN)
        self.assertFalse(breaker.allow_request())

    def test_successful_probe_closes_and_resets_breaker(self):
        clock = FakeClock()
        breaker = CircuitBreaker(
            failure_threshold=1,
            recovery_timeout_seconds=2,
            clock=clock,
        )
        breaker.record_failure()
        clock.advance(2)
        self.assertTrue(breaker.allow_request())
        breaker.record_success()
        self.assertEqual(breaker.state, CircuitState.CLOSED)
        self.assertEqual(breaker.failure_count, 0)
        self.assertTrue(breaker.allow_request())

    def test_failed_probe_reopens_circuit_and_restarts_cooldown(self):
        clock = FakeClock()
        breaker = CircuitBreaker(
            failure_threshold=1,
            recovery_timeout_seconds=4,
            clock=clock,
        )
        breaker.record_failure()
        clock.advance(4)
        self.assertTrue(breaker.allow_request())
        breaker.record_failure()
        self.assertEqual(breaker.state, CircuitState.OPEN)
        self.assertFalse(breaker.allow_request())
        clock.advance(4)
        self.assertTrue(breaker.allow_request())

    def test_snapshot_is_safe_status_metadata(self):
        breaker = CircuitBreaker(failure_threshold=2)
        snapshot = breaker.snapshot()
        self.assertEqual(snapshot["state"], "closed")
        self.assertEqual(snapshot["failure_threshold"], 2)
        self.assertNotIn("prompt", snapshot)
        self.assertNotIn("credential", snapshot)

    def test_invalid_configuration_is_rejected(self):
        for kwargs in (
            {"failure_threshold": 0},
            {"failure_threshold": True},
            {"recovery_timeout_seconds": 0},
            {"recovery_timeout_seconds": True},
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                CircuitBreaker(**kwargs)


class GatewayCircuitBreakerTests(unittest.TestCase):
    def test_gateway_skips_open_provider_and_uses_fallback(self):
        kinds = frozenset(TaskKind)
        clock = FakeClock()
        primary = ModelCapability(
            "local-primary", "local", kinds, estimated_latency_ms=1
        )
        fallback = ModelCapability(
            "remote-fallback", "remote", kinds, estimated_latency_ms=10
        )
        calls = {"primary": 0, "fallback": 0}

        def primary_down(**_kwargs):
            calls["primary"] += 1
            raise ProviderCallError(FailureKind.UNAVAILABLE)

        def fallback_ok(**_kwargs):
            calls["fallback"] += 1
            return {"text": "fallback answer"}

        primary_breaker = CircuitBreaker(
            failure_threshold=1,
            recovery_timeout_seconds=60,
            clock=clock,
        )
        router = IntelligentRouter([primary, fallback])
        gateway = ProviderGateway(router, [
            ProviderTarget(primary, "local-model", primary_down, primary_breaker),
            ProviderTarget(fallback, "remote-model", fallback_ok),
        ])
        request = RoutingRequest(TaskKind.CHAT, complexity=Complexity.SIMPLE)

        first = gateway.generate(request, "hello")
        self.assertEqual(first.provider, "remote-fallback")
        self.assertEqual(primary_breaker.state, CircuitState.OPEN)

        second = gateway.generate(request, "hello again")
        self.assertEqual(second.provider, "remote-fallback")
        self.assertEqual(calls, {"primary": 1, "fallback": 2})

    def test_authentication_failure_does_not_trip_circuit_or_fallback(self):
        kinds = frozenset(TaskKind)
        primary = ModelCapability("primary", "local", kinds, estimated_latency_ms=1)
        fallback = ModelCapability("fallback", "remote", kinds, estimated_latency_ms=2)
        breaker = CircuitBreaker(failure_threshold=1)
        fallback_calls = []

        def unauthorized(**_kwargs):
            raise ProviderCallError(FailureKind.AUTHENTICATION)

        router = IntelligentRouter([primary, fallback])
        gateway = ProviderGateway(router, [
            ProviderTarget(primary, "model-a", unauthorized, breaker),
            ProviderTarget(
                fallback,
                "model-b",
                lambda **kw: fallback_calls.append(True) or {"text": "no"},
            ),
        ])
        with self.assertRaises(NoCapableProvider):
            gateway.generate(
                RoutingRequest(TaskKind.CHAT, complexity=Complexity.SIMPLE), "hello"
            )
        self.assertEqual(breaker.state, CircuitState.CLOSED)
        self.assertEqual(fallback_calls, [])


if __name__ == "__main__":
    unittest.main()
