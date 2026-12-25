import unittest

from genesis_foundation import (
    Complexity,
    IntelligentRouter,
    ModelCapability,
    NoCapableProvider,
    ProviderDirectory,
    ProviderTarget,
    RoutingRequest,
    TaskKind,
)


class ProviderDirectoryTests(unittest.TestCase):
    def setUp(self):
        kinds = frozenset({TaskKind.CHAT, TaskKind.REASONING})
        self.local = ModelCapability(
            "ollama", "local", kinds, modalities=frozenset({"text"}),
            max_context_tokens=4096, estimated_latency_ms=700,
        )
        self.remote = ModelCapability(
            "openrouter", "remote", kinds, modalities=frozenset({"text"}),
            max_context_tokens=8192, estimated_latency_ms=900,
        )
        self.calls = []
        self.directory = ProviderDirectory()
        self.directory.register(ProviderTarget(
            self.local,
            "local-model-id",
            lambda **kw: self.calls.append("local") or {"text": "local response"},
        ))
        self.directory.register(ProviderTarget(
            self.remote,
            "remote-model-id",
            lambda **kw: self.calls.append("remote") or {"text": "remote response"},
        ))

    def test_registered_provider_is_unverified_until_host_reports_health(self):
        states = self.directory.snapshot()
        self.assertEqual([item["status"] for item in states], ["unverified", "unverified"])
        with self.assertRaises(NoCapableProvider):
            self.directory.generate(
                RoutingRequest(TaskKind.CHAT, complexity=Complexity.SIMPLE), "hello"
            )
        self.assertEqual(self.calls, [])

    def test_health_report_enables_routing_and_updates_metadata(self):
        self.directory.record_health("ollama", healthy=True, estimated_latency_ms=300)
        self.directory.record_health("openrouter", healthy=True, estimated_latency_ms=600)
        result = self.directory.generate(
            RoutingRequest(TaskKind.CHAT, complexity=Complexity.SIMPLE), "hello"
        )
        self.assertEqual(result.provider, "ollama")
        self.assertEqual(result.text, "local response")
        local_state = self.directory.snapshot()[0]
        self.assertEqual(local_state["status"], "healthy")
        self.assertEqual(local_state["estimated_latency_ms"], 300)

    def test_unhealthy_and_disabled_providers_are_not_selected(self):
        self.directory.record_health("ollama", healthy=False)
        self.directory.record_health("openrouter", healthy=True)
        result = self.directory.generate(
            RoutingRequest(TaskKind.CHAT, complexity=Complexity.SIMPLE), "hello"
        )
        self.assertEqual(result.provider, "openrouter")
        self.assertFalse(result.fallback_used)

        self.directory.set_enabled("openrouter", False)
        with self.assertRaises(NoCapableProvider):
            self.directory.generate(
                RoutingRequest(TaskKind.CHAT, complexity=Complexity.SIMPLE), "hello"
            )

    def test_reenabling_provider_requires_fresh_health_check(self):
        self.directory.record_health("ollama", healthy=True)
        self.directory.set_enabled("ollama", False)
        self.directory.set_enabled("ollama", True)
        state = self.directory.snapshot()[0]
        self.assertEqual(state["status"], "unverified")
        self.assertFalse(state["health_checked"])

    def test_snapshot_contains_no_adapter_or_credentials(self):
        self.directory.record_health("ollama", healthy=True)
        snapshot = self.directory.snapshot()
        self.assertNotIn("adapter", snapshot[0])
        self.assertNotIn("api_key", snapshot[0])
        self.assertNotIn("credential", snapshot[0])

    def test_unknown_provider_and_invalid_state_are_rejected(self):
        with self.assertRaises(KeyError):
            self.directory.set_enabled("missing", True)
        with self.assertRaises(KeyError):
            self.directory.record_health("missing", healthy=True)
        with self.assertRaises(ValueError):
            self.directory.set_enabled("ollama", 1)
        with self.assertRaises(ValueError):
            self.directory.record_health("ollama", healthy=1)
        with self.assertRaises(ValueError):
            self.directory.record_health("ollama", healthy=True, estimated_latency_ms=-1)

    def test_duplicate_provider_registration_is_rejected(self):
        with self.assertRaises(ValueError):
            self.directory.register(ProviderTarget(
                self.local, "another-model", lambda **kw: {"text": "duplicate"}
            ))


if __name__ == "__main__":
    unittest.main()
