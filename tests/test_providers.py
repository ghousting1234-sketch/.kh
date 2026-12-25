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
        def unauthorized(**_kwargs):
            raise ProviderCallError(FailureKind.AUTHENTICATION)
        gateway = ProviderGateway(self.router, [
            ProviderTarget(self.local, "local-model", unauthorized),
            ProviderTarget(self.remote, "remote-model", lambda **kw: {"text": "must not run"}),
        ])
        with self.assertRaises(Exception):
            gateway.generate(
                RoutingRequest(TaskKind.CHAT, complexity=Complexity.SIMPLE), "hello"
            )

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


if __name__ == "__main__":
    unittest.main()
