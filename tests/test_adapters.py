import json
import unittest

from genesis_foundation.adapters import (
    HTTPResponse,
    OllamaChatAdapter,
    OpenAICompatibleAdapter,
)
from genesis_foundation.models import FailureKind
from genesis_foundation.providers import ProviderCallError


class FakeTransport:
    def __init__(self, status=200, body=None, error=None):
        self.status = status
        self.body = body if body is not None else b""
        self.error = error
        self.calls = []

    def __call__(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        return HTTPResponse(self.status, self.body)


class OpenAICompatibleAdapterTests(unittest.TestCase):
    def make_adapter(self, transport, **kwargs):
        return OpenAICompatibleAdapter(
            base_url="https://openrouter.example/api/v1",
            api_key="server-only-secret",
            transport=transport,
            **kwargs,
        )

    def test_sends_expected_openai_compatible_request(self):
        body = json.dumps({
            "choices": [{"message": {"content": "Hello from provider"}}]
        }).encode()
        transport = FakeTransport(body=body)
        adapter = self.make_adapter(transport)
        result = adapter(prompt="hello", model="vendor/model-id")
        self.assertEqual(result, {"text": "Hello from provider"})
        call = transport.calls[0]
        self.assertEqual(call["url"], "https://openrouter.example/api/v1/chat/completions")
        self.assertEqual(call["headers"]["Authorization"], "Bearer server-only-secret")
        sent = json.loads(call["body"])
        self.assertEqual(sent["model"], "vendor/model-id")
        self.assertEqual(sent["messages"][0]["content"], "hello")
        self.assertFalse(sent["stream"])

    def test_extracts_text_content_parts(self):
        body = json.dumps({
            "choices": [{"message": {"content": [
                {"type": "text", "text": "Part one"},
                {"type": "image", "image_url": "ignored"},
                {"type": "text", "text": "Part two"},
            ]}}]
        }).encode()
        adapter = self.make_adapter(FakeTransport(body=body))
        expected = "Part one" + chr(10) + "Part two"
        self.assertEqual(adapter(prompt="x", model="m")["text"], expected)

    def test_accepts_provider_refusal_as_visible_text(self):
        body = json.dumps({
            "choices": [{"message": {"content": None, "refusal": "Cannot comply"}}]
        }).encode()
        adapter = self.make_adapter(FakeTransport(body=body))
        self.assertEqual(adapter(prompt="x", model="m")["text"], "Cannot comply")

    def test_invalid_response_shapes_are_rejected(self):
        payloads = [
            {},
            {"choices": []},
            {"choices": [{}]},
            {"choices": [{"message": {"content": ""}}]},
            {"choices": [{"message": {"content": [{"type": "text", "text": 5}]}}]},
        ]
        for payload in payloads:
            with self.subTest(payload=payload):
                adapter = self.make_adapter(
                    FakeTransport(body=json.dumps(payload).encode())
                )
                with self.assertRaises(ProviderCallError) as raised:
                    adapter(prompt="x", model="m")
                self.assertEqual(raised.exception.kind, FailureKind.INVALID_RESPONSE)

    def test_maps_http_statuses_to_failure_kinds(self):
        cases = [
            (401, FailureKind.AUTHENTICATION),
            (403, FailureKind.AUTHENTICATION),
            (408, FailureKind.TIMEOUT),
            (429, FailureKind.RATE_LIMIT),
            (503, FailureKind.UNAVAILABLE),
            (400, FailureKind.INVALID_RESPONSE),
        ]
        for status, kind in cases:
            with self.subTest(status=status):
                adapter = self.make_adapter(FakeTransport(status=status, body=b"{}"))
                with self.assertRaises(ProviderCallError) as raised:
                    adapter(prompt="x", model="m")
                self.assertEqual(raised.exception.kind, kind)

    def test_timeout_and_connection_errors_are_classified(self):
        adapter = self.make_adapter(FakeTransport(error=TimeoutError()))
        with self.assertRaises(ProviderCallError) as raised:
            adapter(prompt="x", model="m")
        self.assertEqual(raised.exception.kind, FailureKind.TIMEOUT)

        adapter = self.make_adapter(FakeTransport(error=ConnectionError()))
        with self.assertRaises(ProviderCallError) as raised:
            adapter(prompt="x", model="m")
        self.assertEqual(raised.exception.kind, FailureKind.UNAVAILABLE)

    def test_bad_urls_and_keys_are_rejected(self):
        with self.assertRaises(ValueError):
            OpenAICompatibleAdapter(base_url="http://remote.example/v1", api_key="k")
        for key in ("", " key", "key "):
            with self.subTest(key=key), self.assertRaises(ValueError):
                OpenAICompatibleAdapter(base_url="https://api.example/v1", api_key=key)
        for url in (
            "https://user:pass@api.example/v1",
            "https://api.example/v1?token=secret",
            "ftp://api.example/v1",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                OpenAICompatibleAdapter(base_url=url, api_key="key")

    def test_response_size_limit_is_enforced(self):
        transport = FakeTransport(body=b"x" * 2048)
        adapter = self.make_adapter(transport, max_response_bytes=1024)
        with self.assertRaises(ProviderCallError) as raised:
            adapter(prompt="x", model="m")
        self.assertEqual(raised.exception.kind, FailureKind.INVALID_RESPONSE)

    def test_empty_prompt_and_model_are_rejected_before_network(self):
        transport = FakeTransport(body=b"{}")
        adapter = self.make_adapter(transport)
        with self.assertRaises(ValueError):
            adapter(prompt=" ", model="m")
        with self.assertRaises(ValueError):
            adapter(prompt="x", model=" ")
        self.assertEqual(transport.calls, [])

    def test_invalid_timeout_values_are_rejected(self):
        for value in (0, 301, True):
            with self.subTest(value=value), self.assertRaises(ValueError):
                self.make_adapter(FakeTransport(), timeout_seconds=value)


class OllamaAdapterTests(unittest.TestCase):
    def test_sends_non_streaming_chat_request_to_loopback(self):
        body = json.dumps({"message": {"content": "Local response"}}).encode()
        transport = FakeTransport(body=body)
        adapter = OllamaChatAdapter(
            base_url="http://127.0.0.1:11434",
            transport=transport,
        )
        result = adapter(prompt="hello", model="qwen2.5:0.5b")
        self.assertEqual(result, {"text": "Local response"})
        call = transport.calls[0]
        self.assertEqual(call["url"], "http://127.0.0.1:11434/api/chat")
        self.assertNotIn("Authorization", call["headers"])
        self.assertFalse(json.loads(call["body"])["stream"])

    def test_plain_http_remote_host_requires_explicit_opt_in(self):
        with self.assertRaises(ValueError):
            OllamaChatAdapter(base_url="http://ollama.internal:11434")
        adapter = OllamaChatAdapter(
            base_url="http://ollama.internal:11434",
            allow_insecure_http=True,
            transport=FakeTransport(body=b'{"message":{"content":"ok"}}'),
        )
        self.assertEqual(adapter(prompt="x", model="m")["text"], "ok")

    def test_https_ollama_endpoint_is_allowed(self):
        adapter = OllamaChatAdapter(
            base_url="https://ollama.example",
            transport=FakeTransport(body=b'{"message":{"content":"ok"}}'),
        )
        self.assertEqual(adapter(prompt="x", model="m")["text"], "ok")

    def test_missing_or_empty_message_is_rejected(self):
        for body in (b"{}", b'{"message":{"content":""}}'):
            adapter = OllamaChatAdapter(
                base_url="http://localhost:11434",
                transport=FakeTransport(body=body),
            )
            with self.assertRaises(ProviderCallError):
                adapter(prompt="x", model="m")

    def test_plain_http_is_not_allowed_for_remote_hosts_by_default(self):
        with self.assertRaises(ValueError):
            OllamaChatAdapter(
                base_url="http://ollama.internal:11434",
                allow_insecure_http=False,
            )


if __name__ == "__main__":
    unittest.main()
