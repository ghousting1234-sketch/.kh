import unittest

from genesis_foundation import (
    Complexity, FailureKind, IntelligentRouter, ModelCapability,
    RoutingRequest, Sensitivity, TaskKind,
)
from genesis_foundation.providers import (
    ProviderCallError, ProviderGateway, ProviderTarget,
)


class ProviderGatewayTests(unittest.TestCase):
    def setUp(self):
        kinds = frozenset(TaskKind)
        self.local = ModelCapability("local", "local", kinds, max_context_tokens=4096)
        self.remote = ModelCapability("remote", "remote", kinds, max_context_tokens=8192)
        self.router = IntelligentRouter([self.local, self.remote])

    def test_success_uses_selected_adapter(self):
        gateway = ProviderGateway(self.router, [
            ProviderTarget(self.local, "local-model", lambda **kw: {"text": " local answer "}),
            ProviderTarget(self.remote, "remote-model", lambda **kw: {"text": "remote answer"}),
        ])
        result = gateway.generate(
            RoutingRequest(TaskKind.CHAT, complexity=Complexity.SIMPLE), "hello"
        )
        self.assertEqual(result.text, "local answer")
        self.assertEqual(result.provider, "local")
        self.assertFalse(result.fallback_used)

    def test_recoverable_failure_uses_prequalified_fallback(self):
        def unavailable(**_kwargs):
            raise ProviderCallError(FailureKind.UNAVAILABLE)
        gateway = ProviderGateway(self.router, [
            ProviderTarget(self.local, "local-model", unavailable),
            ProviderTarget(self.remote, "remote-model", lambda **kw: {"text": "remote ok"}),
        ])
        result = gateway.generate(
            RoutingRequest(TaskKind.CHAT, complexity=Complexity.SIMPLE), "hello"
        )
        self.assertEqual(result.provider, "remote")
        self.assertEqual(result.attempts, 2)
        self.assertTrue(result.fallback_used)

    def test_authentication_failure_does_not_fallback(self):
        called = []
        def unauthorized(**_kwargs):
            raise ProviderCallError(FailureKind.AUTHENTICATION)
        gateway = ProviderGateway(self.router, [
            ProviderTarget(self.local, "local-model", unauthorized),
            ProviderTarget(self.remote, "remote-model", lambda **kw: called.append(True) or {"text": "must not run"}),
        ])
        with self.assertRaises(Exception):
            gateway.generate(
                RoutingRequest(TaskKind.CHAT, complexity=Complexity.SIMPLE), "hello"
            )
        self.assertEqual(called, [])

    def test_empty_success_body_is_invalid_and_can_fallback(self):
        gateway = ProviderGateway(self.router, [
            ProviderTarget(self.local, "local-model", lambda **kw: {"text": ""}),
            ProviderTarget(self.remote, "remote-model", lambda **kw: {"text": "valid"}),
        ])
        result = gateway.generate(
            RoutingRequest(TaskKind.CHAT, complexity=Complexity.SIMPLE), "hello"
        )
        self.assertEqual(result.text, "valid")
        self.assertTrue(result.fallback_used)

    def test_secret_request_never_calls_remote(self):
        called = []
        gateway = ProviderGateway(self.router, [
            ProviderTarget(self.local, "local-model", lambda **kw: {"text": "private"}),
            ProviderTarget(self.remote, "remote-model", lambda **kw: called.append(True) or {"text": "leak"}),
        ])
        result = gateway.generate(
            RoutingRequest(TaskKind.CHAT, sensitivity=Sensitivity.SECRET), "private"
        )
        self.assertEqual(result.provider, "local")
        self.assertEqual(called, [])

    def test_prompt_must_not_be_empty(self):
        gateway = ProviderGateway(self.router, [
            ProviderTarget(self.local, "local-model", lambda **kw: {"text": "ok"}),
        ])
        with self.assertRaises(ValueError):
            gateway.generate(RoutingRequest(TaskKind.CHAT), " ")

    def test_duplicate_provider_targets_are_rejected(self):
        with self.assertRaises(ValueError):
            ProviderGateway(self.router, [
                ProviderTarget(self.local, "one", lambda **kw: {"text": "1"}),
                ProviderTarget(self.local, "two", lambda **kw: {"text": "2"}),
            ])

    def test_fallback_candidates_are_attempted_once_in_finite_order(self):
        kinds = frozenset(TaskKind)
        primary = ModelCapability("local-primary", "local", kinds, estimated_latency_ms=1)
        secondary = ModelCapability("local-secondary", "local", kinds, estimated_latency_ms=2)
        remote = ModelCapability("remote", "remote", kinds, estimated_latency_ms=3)
        calls = {"primary": 0, "secondary": 0, "remote": 0}

        def fail_primary(**_kwargs):
            calls["primary"] += 1
            raise ProviderCallError(FailureKind.UNAVAILABLE)

        def fail_secondary(**_kwargs):
            calls["secondary"] += 1
            raise ProviderCallError(FailureKind.UNAVAILABLE)

        def succeed_remote(**_kwargs):
            calls["remote"] += 1
            return {"text": "recovered"}

        router = IntelligentRouter([primary, secondary, remote])
        gateway = ProviderGateway(router, [
            ProviderTarget(primary, "p1", fail_primary),
            ProviderTarget(secondary, "p2", fail_secondary),
            ProviderTarget(remote, "p3", succeed_remote),
        ])
        result = gateway.generate(
            RoutingRequest(TaskKind.CHAT, complexity=Complexity.SIMPLE), "hello"
        )
        self.assertEqual(result.text, "recovered")
        self.assertEqual(result.provider, "remote")
        self.assertEqual(result.attempts, 3)
        self.assertEqual(calls, {"primary": 1, "secondary": 1, "remote": 1})

    def test_all_recoverable_failures_stop_after_each_candidate_once(self):
        kinds = frozenset(TaskKind)
        primary = ModelCapability("p1", "local", kinds, estimated_latency_ms=1)
        fallback = ModelCapability("p2", "remote", kinds, estimated_latency_ms=2)
        calls = {"p1": 0, "p2": 0}

        def fail(name):
            def adapter(**_kwargs):
                calls[name] += 1
                raise ProviderCallError(FailureKind.UNAVAILABLE)
            return adapter

        router = IntelligentRouter([primary, fallback])
        gateway = ProviderGateway(router, [
            ProviderTarget(primary, "m1", fail("p1")),
            ProviderTarget(fallback, "m2", fail("p2")),
        ])
        with self.assertRaises(Exception):
            gateway.generate(
                RoutingRequest(TaskKind.CHAT, complexity=Complexity.SIMPLE), "hello"
            )
        self.assertEqual(calls, {"p1": 1, "p2": 1})


if __name__ == "__main__":
    unittest.main()
