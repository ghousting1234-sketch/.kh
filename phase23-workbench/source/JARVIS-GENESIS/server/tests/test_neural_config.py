from __future__ import annotations

import os
import unittest
from unittest.mock import patch

from app.neural.config import NeuralSettings


class NeuralSettingsTests(unittest.TestCase):
    def test_settings_load_from_environment(self):
        values = {
            "JARVIS_MODEL_TEMPERATURE": "0.7",
            "JARVIS_MODEL_CONTEXT_WINDOW": "4096",
            "JARVIS_MAX_CONTEXT_MESSAGES": "12",
            "JARVIS_MAX_CONTEXT_CHARS": "10000",
            "JARVIS_MAX_MEMORY_CONTEXT_CHARS": "2000",
            "JARVIS_MODEL_TIMEOUT_SECONDS": "60",
            "JARVIS_MODEL_CONNECT_TIMEOUT_SECONDS": "4",
            "JARVIS_FAST_TIMEOUT_SECONDS": "20",
            "JARVIS_DEEP_TIMEOUT_SECONDS": "210",
            "JARVIS_FAST_MAX_TOKENS": "96",
            "JARVIS_DEEP_MAX_TOKENS": "640",
            "JARVIS_MAX_PENDING_REQUESTS": "3",
        }
        with patch.dict(os.environ, values, clear=False):
            config = NeuralSettings.from_environment("qwen2.5:0.5b")
        self.assertEqual(config.model_name, "qwen2.5:0.5b")
        self.assertEqual(config.temperature, 0.7)
        self.assertEqual(config.context_window, 4096)
        self.assertEqual(config.max_history_messages, 12)
        self.assertEqual(config.request_timeout_seconds, 60)
        self.assertEqual(config.fast_timeout_seconds, 20)
        self.assertEqual(config.deep_timeout_seconds, 210)
        self.assertEqual(config.fast_max_tokens, 96)
        self.assertEqual(config.deep_max_tokens, 640)
        self.assertEqual(config.max_pending_requests, 3)

    def test_settings_reject_invalid_temperature_and_context_window(self):
        with patch.dict(os.environ, {"JARVIS_MODEL_TEMPERATURE": "3"}, clear=False):
            with self.assertRaises(ValueError):
                NeuralSettings.from_environment("model")
        with patch.dict(os.environ, {"JARVIS_MODEL_CONTEXT_WINDOW": "128"}, clear=False):
            with self.assertRaises(ValueError):
                NeuralSettings.from_environment("model")
        with patch.dict(os.environ, {"JARVIS_MAX_PENDING_REQUESTS": "99"}, clear=False):
            with self.assertRaises(ValueError):
                NeuralSettings.from_environment("model")


if __name__ == "__main__":
    unittest.main()
