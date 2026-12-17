from __future__ import annotations

import ast
import os
from pathlib import Path
import unittest
from unittest.mock import patch


class MyxCoreClientTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = Path("bot.py").read_text(encoding="utf-8")
        tree = ast.parse(source, filename="bot.py")
        function = next(
            node for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == "provider_chain"
        )
        module = ast.Module(body=[function], type_ignores=[])
        namespace = {"os": os}
        exec(compile(module, "bot.py", "exec"), namespace)
        cls.provider_chain = staticmethod(namespace["provider_chain"])

    def test_shared_core_is_preferred_and_trailing_slash_is_removed(self):
        with patch.dict(os.environ, {
            "MYX_CORE_URL": "https://frs-official.up.railway.app/",
            "MYX_CORE_API_KEY": "test-service-secret",
            "GROQ_API_KEY": "local-fallback-must-not-be-selected",
        }, clear=True):
            providers = self.provider_chain()
        self.assertEqual(len(providers), 1)
        self.assertEqual(providers[0][0], "MYX CORE")
        self.assertEqual(
            providers[0][1],
            "https://frs-official.up.railway.app/api/myx-core/v1/chat/completions",
        )
        self.assertEqual(providers[0][2], "test-service-secret")

    def test_missing_core_key_keeps_existing_local_provider_fallback(self):
        with patch.dict(os.environ, {
            "MYX_CORE_URL": "https://frs-official.up.railway.app",
            "GROQ_API_KEY": "local-test-key",
            "GROQ_MODEL": "test-model",
        }, clear=True):
            providers = self.provider_chain()
        self.assertEqual(len(providers), 1)
        self.assertEqual(providers[0][0], "Groq")
        self.assertEqual(providers[0][3], "test-model")

    def test_ghosty_uses_actual_provider_returned_by_shared_core(self):
        source = Path("bot.py").read_text(encoding="utf-8")
        tree = ast.parse(source, filename="bot.py")
        function = next(
            node for node in tree.body
            if isinstance(node, ast.AsyncFunctionDef) and node.name == "ask_ghosty"
        )
        provider_assignments = [
            node.lineno for node in ast.walk(function)
            if isinstance(node, ast.Assign)
            and any(isinstance(target, ast.Name) and target.id == "provider_used" for target in node.targets)
        ]
        provider_returns = [
            node.lineno for node in ast.walk(function)
            if isinstance(node, ast.Return)
            and isinstance(node.value, ast.Tuple)
            and len(node.value.elts) == 2
            and isinstance(node.value.elts[1], ast.Name)
            and node.value.elts[1].id == "provider_used"
        ]
        self.assertTrue(provider_assignments, "Ghosty must read X-MYX-Provider from the core response")
        self.assertTrue(provider_returns, "Ghosty must return the resolved provider name")
        self.assertLess(min(provider_assignments), min(provider_returns))

    def test_core_is_not_selected_when_only_url_is_present(self):
        with patch.dict(os.environ, {
            "MYX_CORE_URL": "https://frs-official.up.railway.app",
        }, clear=True):
            providers = self.provider_chain()
        self.assertEqual(providers, [])


if __name__ == "__main__":
    unittest.main()
