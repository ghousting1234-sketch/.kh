"""Real HTTP adapters for OpenAI-compatible APIs and local Ollama.

Credentials are injected by the server-side host at construction time. This
module never reads Android storage, environment variables, or persistent files.
"""
from __future__ import annotations

import json
import socket
from dataclasses import dataclass
from ipaddress import ip_address
from typing import Mapping, Protocol
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from .models import FailureKind
from .providers import ProviderCallError


@dataclass(frozen=True, slots=True)
class HTTPResponse:
    status: int
    body: bytes


class HTTPTransport(Protocol):
    def __call__(
        self,
        *,
        url: str,
        headers: Mapping[str, str],
        body: bytes,
        timeout_seconds: float,
        max_response_bytes: int,
    ) -> HTTPResponse: ...


class UrllibTransport:
    """Small stdlib transport with bounded response reads."""

    def __call__(
        self,
        *,
        url: str,
        headers: Mapping[str, str],
        body: bytes,
        timeout_seconds: float,
        max_response_bytes: int,
    ) -> HTTPResponse:
        request = Request(url, data=body, headers=dict(headers), method="POST")
        try:
            with urlopen(request, timeout=timeout_seconds) as response:
                payload = response.read(max_response_bytes + 1)
                return HTTPResponse(int(response.status), payload)
        except HTTPError as exc:
            return HTTPResponse(int(exc.code), exc.read(max_response_bytes + 1))
        except URLError as exc:
            if isinstance(exc.reason, (TimeoutError, socket.timeout)):
                raise TimeoutError("provider request timed out") from exc
            raise ConnectionError("provider endpoint unavailable") from exc
        except (TimeoutError, socket.timeout) as exc:
            raise TimeoutError("provider request timed out") from exc


class _JSONHTTPAdapter:
    def __init__(
        self,
        *,
        base_url: str,
        transport: HTTPTransport | None,
        timeout_seconds: float,
        max_response_bytes: int,
        allow_insecure_http: bool,
    ) -> None:
        if isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float)) or not 0.1 <= timeout_seconds <= 300:
            raise ValueError("timeout_seconds must be between 0.1 and 300")
        if isinstance(max_response_bytes, bool) or not isinstance(max_response_bytes, int):
            raise ValueError("max_response_bytes must be an integer")
        if not 1_024 <= max_response_bytes <= 16 * 1024 * 1024:
            raise ValueError("max_response_bytes must be between 1 KiB and 16 MiB")
        if not isinstance(base_url, str):
            raise ValueError("base_url must be a string")
        parsed = urlparse(base_url.strip())
        if not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("base_url must be an absolute URL without credentials, query or fragment")
        if parsed.scheme != "https":
            if parsed.scheme != "http" or not allow_insecure_http:
                raise ValueError("HTTPS is required unless insecure HTTP is explicitly enabled")
        self.base_url = base_url.rstrip("/")
        self.transport = transport or UrllibTransport()
        self.timeout_seconds = float(timeout_seconds)
        self.max_response_bytes = max_response_bytes

    def _post_json(
        self, endpoint: str, headers: Mapping[str, str], payload: Mapping[str, object]
    ) -> Mapping[str, object]:
        try:
            body = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
        except (TypeError, ValueError) as exc:
            raise ValueError("provider request payload is not JSON-safe") from exc
        try:
            response = self.transport(
                url=f"{self.base_url}/{endpoint.lstrip('/')}",
                headers=headers,
                body=body,
                timeout_seconds=self.timeout_seconds,
                max_response_bytes=self.max_response_bytes,
            )
        except ProviderCallError:
            raise
        except (TimeoutError, socket.timeout) as exc:
            raise ProviderCallError(FailureKind.TIMEOUT) from exc
        except (ConnectionError, OSError) as exc:
            raise ProviderCallError(FailureKind.UNAVAILABLE) from exc
        if not isinstance(response, HTTPResponse):
            raise ProviderCallError(FailureKind.INVALID_RESPONSE)
        if isinstance(response.status, bool) or not isinstance(response.status, int) or not isinstance(response.body, bytes):
            raise ProviderCallError(FailureKind.INVALID_RESPONSE)
        if len(response.body) > self.max_response_bytes:
            raise ProviderCallError(FailureKind.INVALID_RESPONSE)

        status = response.status
        if status in (401, 403):
            raise ProviderCallError(FailureKind.AUTHENTICATION)
        if status == 408:
            raise ProviderCallError(FailureKind.TIMEOUT)
        if status == 429:
            raise ProviderCallError(FailureKind.RATE_LIMIT)
        if status >= 500:
            raise ProviderCallError(FailureKind.UNAVAILABLE)
        if status >= 400 or status < 200:
            raise ProviderCallError(FailureKind.INVALID_RESPONSE)

        try:
            decoded = response.body.decode("utf-8")
            result = json.loads(decoded)
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ProviderCallError(FailureKind.INVALID_RESPONSE) from exc
        if not isinstance(result, Mapping):
            raise ProviderCallError(FailureKind.INVALID_RESPONSE)
        return result


class OpenAICompatibleAdapter(_JSONHTTPAdapter):
    """Adapter for OpenRouter and other server-side OpenAI-compatible gateways."""

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str,
        transport: HTTPTransport | None = None,
        timeout_seconds: float = 90,
        max_response_bytes: int = 4 * 1024 * 1024,
    ) -> None:
        if not isinstance(api_key, str) or not api_key.strip() or api_key != api_key.strip():
            raise ValueError("api_key must be provided without surrounding whitespace")
        super().__init__(
            base_url=base_url,
            transport=transport,
            timeout_seconds=timeout_seconds,
            max_response_bytes=max_response_bytes,
            allow_insecure_http=False,
        )
        self._api_key = api_key

    @staticmethod
    def _extract_content(payload: Mapping[str, object]) -> str:
        choices = payload.get("choices")
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], Mapping):
            raise ProviderCallError(FailureKind.INVALID_RESPONSE)
        message = choices[0].get("message")
        if not isinstance(message, Mapping):
            raise ProviderCallError(FailureKind.INVALID_RESPONSE)

        content = message.get("content")
        if isinstance(content, str) and content.strip():
            return content.strip()
        if isinstance(content, list):
            parts = [
                part.get("text")
                for part in content
                if isinstance(part, Mapping)
                and part.get("type") == "text"
                and isinstance(part.get("text"), str)
            ]
            combined = chr(10).join(part.strip() for part in parts if part.strip())
            if combined:
                return combined
        refusal = message.get("refusal")
        if isinstance(refusal, str) and refusal.strip():
            return refusal.strip()
        raise ProviderCallError(FailureKind.INVALID_RESPONSE)

    def __call__(self, *, prompt: str, model: str) -> Mapping[str, object]:
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("prompt must not be empty")
        if not isinstance(model, str) or not model.strip():
            raise ValueError("model must not be empty")
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
        }
        result = self._post_json(
            "chat/completions",
            {
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            payload,
        )
        return {"text": self._extract_content(result)}


class OllamaChatAdapter(_JSONHTTPAdapter):
    """Adapter for Ollama's non-streaming /api/chat endpoint."""

    def __init__(
        self,
        *,
        base_url: str,
        transport: HTTPTransport | None = None,
        timeout_seconds: float = 180,
        max_response_bytes: int = 4 * 1024 * 1024,
        allow_insecure_http: bool = False,
    ) -> None:
        parsed = urlparse(base_url.strip() if isinstance(base_url, str) else "")
        insecure_loopback = False
        if parsed.scheme == "http" and parsed.hostname:
            try:
                insecure_loopback = parsed.hostname.lower() == "localhost" or ip_address(parsed.hostname).is_loopback
            except ValueError:
                insecure_loopback = parsed.hostname.lower() == "localhost"
        if parsed.scheme == "http" and not (insecure_loopback or allow_insecure_http):
            raise ValueError("plain HTTP Ollama is allowed only on loopback unless explicitly enabled")
        super().__init__(
            base_url=base_url,
            transport=transport,
            timeout_seconds=timeout_seconds,
            max_response_bytes=max_response_bytes,
            allow_insecure_http=insecure_loopback or allow_insecure_http,
        )

    def __call__(self, *, prompt: str, model: str) -> Mapping[str, object]:
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("prompt must not be empty")
        if not isinstance(model, str) or not model.strip():
            raise ValueError("model must not be empty")
        payload = {
            "model": model,
            "messages": [{"role": "user", "content": prompt}],
            "stream": False,
        }
        result = self._post_json(
            "api/chat",
            {
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            payload,
        )
        message = result.get("message")
        if not isinstance(message, Mapping):
            raise ProviderCallError(FailureKind.INVALID_RESPONSE)
        content = message.get("content")
        if not isinstance(content, str) or not content.strip():
            raise ProviderCallError(FailureKind.INVALID_RESPONSE)
        return {"text": content.strip()}
