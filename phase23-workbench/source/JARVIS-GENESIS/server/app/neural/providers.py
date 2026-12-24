from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from typing import Any, AsyncIterator, Protocol, Sequence

import httpx


class ModelUnavailableError(RuntimeError):
    """Raised when the configured inference service cannot be reached."""


class ModelTimeoutError(ModelUnavailableError):
    """Raised when inference exceeds the selected workload's time budget."""


class ModelBusyError(RuntimeError):
    """Raised when the single-model inference slot remains occupied."""


class ModelResponseError(RuntimeError):
    """Raised when the inference service returns an unusable response."""


@dataclass(frozen=True, slots=True)
class ModelReply:
    content: str
    model: str


class ModelProvider(Protocol):
    @property
    def model_name(self) -> str: ...

    async def generate(
        self,
        messages: Sequence[dict[str, Any]],
        *,
        temperature: float,
        context_window: int,
        max_tokens: int = 512,
        timeout_seconds: float | None = None,
        queue_timeout_seconds: float = 30.0,
    ) -> ModelReply: ...

    async def health(self) -> bool: ...

    def generate_stream(
        self,
        messages: Sequence[dict[str, Any]],
        *,
        temperature: float,
        context_window: int,
        max_tokens: int = 512,
        timeout_seconds: float | None = None,
        queue_timeout_seconds: float = 30.0,
    ) -> AsyncIterator[str]: ...


class OllamaProvider:
    provider_id = "ollama"

    """Ollama adapter with per-request budgets and model keep-alive."""

    def __init__(
        self,
        base_url: str,
        model: str,
        *,
        request_timeout_seconds: float = 300.0,
        connect_timeout_seconds: float = 8.0,
        keep_alive: str = "10m",
        transport: httpx.AsyncBaseTransport | None = None,
        generation_lock: asyncio.Lock | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._model = model.strip()
        if not self._model:
            raise ValueError("Ollama model name cannot be empty")
        if request_timeout_seconds <= 0 or connect_timeout_seconds <= 0:
            raise ValueError("Ollama timeouts must be positive")
        self._request_timeout = request_timeout_seconds
        self._connect_timeout = connect_timeout_seconds
        self._keep_alive = keep_alive
        self._transport = transport
        self._generation_lock = generation_lock or asyncio.Lock()

    @property
    def model_name(self) -> str:
        return self._model

    async def generate(
        self,
        messages: Sequence[dict[str, Any]],
        *,
        temperature: float,
        context_window: int,
        max_tokens: int = 512,
        timeout_seconds: float | None = None,
        queue_timeout_seconds: float = 30.0,
    ) -> ModelReply:
        effective_timeout = timeout_seconds if timeout_seconds is not None else self._request_timeout
        if effective_timeout <= 0 or max_tokens <= 0 or queue_timeout_seconds <= 0:
            raise ValueError("Inference and queue timeouts and max_tokens must be positive")
        try:
            await asyncio.wait_for(self._generation_lock.acquire(), timeout=queue_timeout_seconds)
        except asyncio.TimeoutError as exc:
            raise ModelBusyError("O serviço de inferência já está ocupado com outra solicitação.") from exc
        payload: dict[str, Any] = {
            "model": self._model,
            "messages": list(messages),
            "stream": False,
            "keep_alive": self._keep_alive,
            "options": {
                "temperature": temperature,
                "num_ctx": context_window,
                "num_predict": max_tokens,
            },
        }
        timeout = httpx.Timeout(effective_timeout, connect=self._connect_timeout)
        try:
            try:
                async with httpx.AsyncClient(timeout=timeout, transport=self._transport) as client:
                    response = await client.post(f"{self._base_url}/api/chat", json=payload)
                    response.raise_for_status()
                    data = response.json()
            except (httpx.TimeoutException, asyncio.TimeoutError) as exc:
                raise ModelTimeoutError(
                    f"O modelo excedeu o limite de {effective_timeout:.0f} segundos do perfil selecionado."
                ) from exc
            except (httpx.NetworkError, httpx.HTTPStatusError) as exc:
                raise ModelUnavailableError("O serviço Ollama não está disponível ou recusou a solicitação.") from exc
            except httpx.HTTPError as exc:
                raise ModelUnavailableError("Falha de comunicação com o serviço Ollama.") from exc
            except ValueError as exc:
                raise ModelResponseError("O serviço Ollama retornou JSON inválido.") from exc
        finally:
            self._generation_lock.release()

        message = data.get("message") if isinstance(data, dict) else None
        content = message.get("content") if isinstance(message, dict) else None
        if not isinstance(content, str) or not content.strip():
            raise ModelResponseError("O modelo retornou uma resposta vazia ou em formato inválido.")

        actual_model = data.get("model") if isinstance(data.get("model"), str) else self._model
        return ModelReply(content=content.strip(), model=actual_model)

    async def generate_stream(
        self,
        messages: Sequence[dict[str, Any]],
        *,
        temperature: float,
        context_window: int,
        max_tokens: int = 512,
        timeout_seconds: float | None = None,
        queue_timeout_seconds: float = 30.0,
    ) -> AsyncIterator[str]:
        """Stream NDJSON tokens from Ollama while holding the shared inference slot."""
        effective_timeout = timeout_seconds if timeout_seconds is not None else self._request_timeout
        if effective_timeout <= 0 or max_tokens <= 0 or queue_timeout_seconds <= 0:
            raise ValueError("Inference and queue timeouts and max_tokens must be positive")
        try:
            await asyncio.wait_for(self._generation_lock.acquire(), timeout=queue_timeout_seconds)
        except asyncio.TimeoutError as exc:
            raise ModelBusyError("O serviço de inferência já está ocupado com outra solicitação.") from exc

        payload: dict[str, Any] = {
            "model": self._model,
            "messages": list(messages),
            "stream": True,
            "keep_alive": self._keep_alive,
            "options": {
                "temperature": temperature,
                "num_ctx": context_window,
                "num_predict": max_tokens,
            },
        }
        timeout = httpx.Timeout(effective_timeout, connect=self._connect_timeout)
        received_content = False
        try:
            try:
                async with httpx.AsyncClient(timeout=timeout, transport=self._transport) as client:
                    async with asyncio.timeout(effective_timeout):
                        async with client.stream("POST", f"{self._base_url}/api/chat", json=payload) as response:
                            response.raise_for_status()
                            async for line in response.aiter_lines():
                                if not line:
                                    continue
                                try:
                                    data = json.loads(line)
                                except (TypeError, ValueError) as exc:
                                    raise ModelResponseError("Ollama enviou um fragmento de streaming inválido.") from exc
                                if not isinstance(data, dict):
                                    raise ModelResponseError("Ollama enviou um evento de streaming inválido.")
                                if data.get("error"):
                                    raise ModelUnavailableError("O serviço Ollama encerrou a geração com erro.")
                                message = data.get("message")
                                content = message.get("content") if isinstance(message, dict) else None
                                if isinstance(content, str) and content:
                                    received_content = True
                                    yield content
                                if data.get("done") is True:
                                    break
            except (httpx.TimeoutException, asyncio.TimeoutError) as exc:
                raise ModelTimeoutError(
                    f"O modelo excedeu o limite de {effective_timeout:.0f} segundos do perfil selecionado."
                ) from exc
            except (httpx.NetworkError, httpx.HTTPStatusError) as exc:
                raise ModelUnavailableError("O serviço Ollama não está disponível ou recusou a solicitação.") from exc
            except httpx.HTTPError as exc:
                raise ModelUnavailableError("Falha de comunicação com o serviço Ollama.") from exc
            if not received_content:
                raise ModelResponseError("O modelo encerrou o streaming sem produzir conteúdo.")
        finally:
            self._generation_lock.release()

    async def diagnostics(self) -> dict[str, Any]:
        """Report daemon reachability separately from whether the configured model exists."""
        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(4.0, connect=2.0), transport=self._transport
            ) as client:
                response = await client.get(f"{self._base_url}/api/tags")
                response.raise_for_status()
                data = response.json()
        except (httpx.HTTPError, ValueError):
            return {
                "provider_reachable": False,
                "model_installed": False,
                "model_ready": False,
                "provider_status": "ollama_unreachable",
            }

        models = data.get("models", []) if isinstance(data, dict) else []
        if not isinstance(models, list):
            models = []
        installed_names = [
            item.get("name") for item in models
            if isinstance(item, dict) and isinstance(item.get("name"), str)
        ]
        installed = self._model in installed_names
        return {
            "provider_reachable": True,
            "model_installed": installed,
            "model_ready": installed,
            "provider_status": "ready" if installed else "model_not_installed",
        }

    async def health(self) -> bool:
        return bool((await self.diagnostics())["model_ready"])


class OpenAICompatibleProvider:
    provider_id = "openai_compatible"

    """OpenAI Chat Completions-compatible adapter with bounded streaming and image input."""

    def __init__(
        self,
        base_url: str,
        model: str,
        api_key: str,
        *,
        connect_timeout_seconds: float = 8.0,
        transport: httpx.AsyncBaseTransport | None = None,
        generation_lock: asyncio.Lock | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._model = model.strip()
        self._api_key = api_key.strip()
        if not self._model or not self._api_key:
            raise ValueError("OpenAI-compatible model and API key are required")
        if connect_timeout_seconds <= 0:
            raise ValueError("Connect timeout must be positive")
        self._connect_timeout = connect_timeout_seconds
        self._transport = transport
        self._generation_lock = generation_lock or asyncio.Lock()

    @property
    def model_name(self) -> str:
        return self._model

    @staticmethod
    def _messages(messages: Sequence[dict[str, Any]]) -> list[dict[str, Any]]:
        converted: list[dict[str, Any]] = []
        for message in messages:
            role = message.get("role")
            if role not in {"system", "user", "assistant", "tool"}:
                continue
            text = message.get("content", "")
            images = message.get("images")
            if isinstance(images, list) and images:
                parts: list[dict[str, Any]] = []
                if isinstance(text, str) and text:
                    parts.append({"type": "text", "text": text})
                for encoded in images[:2]:
                    if isinstance(encoded, str) and encoded and len(encoded) <= 500_000:
                        parts.append({
                            "type": "image_url",
                            "image_url": {"url": f"data:image/jpeg;base64,{encoded}"},
                        })
                converted.append({"role": role, "content": parts})
            else:
                converted.append({"role": role, "content": text if isinstance(text, str) else ""})
        return converted

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

    async def generate(
        self,
        messages: Sequence[dict[str, Any]],
        *,
        temperature: float,
        context_window: int,
        max_tokens: int = 512,
        timeout_seconds: float | None = None,
        queue_timeout_seconds: float = 30.0,
    ) -> ModelReply:
        effective_timeout = timeout_seconds if timeout_seconds is not None else 120.0
        if effective_timeout <= 0 or max_tokens <= 0 or queue_timeout_seconds <= 0:
            raise ValueError("Inference and queue timeouts and max_tokens must be positive")
        try:
            await asyncio.wait_for(self._generation_lock.acquire(), timeout=queue_timeout_seconds)
        except asyncio.TimeoutError as exc:
            raise ModelBusyError("O serviço de inferência já está ocupado com outra solicitação.") from exc

        payload = {
            "model": self._model,
            "messages": self._messages(messages),
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        timeout = httpx.Timeout(effective_timeout, connect=self._connect_timeout)
        try:
            try:
                async with httpx.AsyncClient(timeout=timeout, transport=self._transport) as client:
                    response = await client.post(
                        f"{self._base_url}/chat/completions", headers=self._headers(), json=payload
                    )
                    response.raise_for_status()
                    data = response.json()
            except (httpx.TimeoutException, asyncio.TimeoutError) as exc:
                raise ModelTimeoutError(
                    f"O provedor excedeu o limite de {effective_timeout:.0f} segundos do perfil selecionado."
                ) from exc
            except httpx.HTTPStatusError as exc:
                status_code = exc.response.status_code
                if status_code in {401, 403}:
                    raise ModelUnavailableError("O provedor recusou a autenticação configurada.") from exc
                raise ModelUnavailableError(f"O provedor recusou a solicitação (HTTP {status_code}).") from exc
            except httpx.NetworkError as exc:
                raise ModelUnavailableError("O provedor externo não está disponível.") from exc
            except httpx.HTTPError as exc:
                raise ModelUnavailableError("Falha de comunicação com o provedor externo.") from exc
            except ValueError as exc:
                raise ModelResponseError("O provedor retornou JSON inválido.") from exc
        finally:
            self._generation_lock.release()

        choices = data.get("choices") if isinstance(data, dict) else None
        choice = choices[0] if isinstance(choices, list) and choices else None
        message = choice.get("message") if isinstance(choice, dict) else None
        content = message.get("content") if isinstance(message, dict) else None
        if isinstance(content, list):
            content = "".join(
                part.get("text", "") for part in content
                if isinstance(part, dict) and part.get("type") == "text"
            )
        if not isinstance(content, str) or not content.strip():
            raise ModelResponseError("O provedor retornou uma resposta vazia ou em formato inválido.")
        returned_model = data.get("model") if isinstance(data.get("model"), str) else self._model
        return ModelReply(content=content.strip(), model=returned_model)

    async def generate_stream(
        self,
        messages: Sequence[dict[str, Any]],
        *,
        temperature: float,
        context_window: int,
        max_tokens: int = 512,
        timeout_seconds: float | None = None,
        queue_timeout_seconds: float = 30.0,
    ) -> AsyncIterator[str]:
        effective_timeout = timeout_seconds if timeout_seconds is not None else 120.0
        if effective_timeout <= 0 or max_tokens <= 0 or queue_timeout_seconds <= 0:
            raise ValueError("Inference and queue timeouts and max_tokens must be positive")
        try:
            await asyncio.wait_for(self._generation_lock.acquire(), timeout=queue_timeout_seconds)
        except asyncio.TimeoutError as exc:
            raise ModelBusyError("O serviço de inferência já está ocupado com outra solicitação.") from exc

        payload = {
            "model": self._model,
            "messages": self._messages(messages),
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": True,
        }
        timeout = httpx.Timeout(effective_timeout, connect=self._connect_timeout)
        received_content = False
        try:
            try:
                async with httpx.AsyncClient(timeout=timeout, transport=self._transport) as client:
                    async with asyncio.timeout(effective_timeout):
                        async with client.stream(
                            "POST", f"{self._base_url}/chat/completions",
                            headers={**self._headers(), "Accept": "text/event-stream"}, json=payload,
                        ) as response:
                            response.raise_for_status()
                            async for line in response.aiter_lines():
                                if not line or not line.startswith("data:"):
                                    continue
                                raw = line[5:].strip()
                                if raw == "[DONE]":
                                    break
                                try:
                                    data = json.loads(raw)
                                except (TypeError, ValueError) as exc:
                                    raise ModelResponseError("O provedor enviou um evento de streaming inválido.") from exc
                                choices = data.get("choices") if isinstance(data, dict) else None
                                choice = choices[0] if isinstance(choices, list) and choices else None
                                delta = choice.get("delta") if isinstance(choice, dict) else None
                                content = delta.get("content") if isinstance(delta, dict) else None
                                if isinstance(content, str) and content:
                                    received_content = True
                                    yield content
            except (httpx.TimeoutException, asyncio.TimeoutError) as exc:
                raise ModelTimeoutError(
                    f"O provedor excedeu o limite de {effective_timeout:.0f} segundos do perfil selecionado."
                ) from exc
            except httpx.HTTPStatusError as exc:
                status_code = exc.response.status_code
                if status_code in {401, 403}:
                    raise ModelUnavailableError("O provedor recusou a autenticação configurada.") from exc
                raise ModelUnavailableError(f"O provedor recusou o streaming (HTTP {status_code}).") from exc
            except httpx.NetworkError as exc:
                raise ModelUnavailableError("O provedor externo não está disponível.") from exc
            except httpx.HTTPError as exc:
                raise ModelUnavailableError("Falha de comunicação com o provedor externo.") from exc
            if not received_content:
                raise ModelResponseError("O provedor encerrou o streaming sem produzir conteúdo.")
        finally:
            self._generation_lock.release()

    async def list_models(self) -> list[str]:
        """Return only model IDs from the authenticated catalog; never return raw errors or credentials."""
        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(8.0, connect=self._connect_timeout), transport=self._transport
            ) as client:
                response = await client.get(f"{self._base_url}/models", headers=self._headers())
                response.raise_for_status()
                data = response.json()
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code in {401, 403}:
                raise ModelUnavailableError("O TurboRouter recusou a chave de API informada.") from exc
            raise ModelUnavailableError(f"O catálogo do provedor respondeu com HTTP {exc.response.status_code}.") from exc
        except (httpx.HTTPError, ValueError) as exc:
            raise ModelUnavailableError("Não foi possível consultar o catálogo de modelos do provedor.") from exc

        items = data.get("data", []) if isinstance(data, dict) else []
        if not isinstance(items, list):
            raise ModelResponseError("O catálogo do provedor retornou um formato inesperado.")
        ids = [item.get("id") for item in items if isinstance(item, dict) and isinstance(item.get("id"), str)]
        return sorted(set(model_id.strip() for model_id in ids if model_id.strip()), key=str.casefold)

    async def diagnostics(self) -> dict[str, Any]:
        """Check the OpenAI-compatible model catalog; never return credentials or raw errors."""
        try:
            ids = await self.list_models()
        except ModelUnavailableError as exc:
            message = str(exc)
            status = "authentication_failed" if "recusou a chave" in message else "provider_unreachable"
            return {
                "provider_reachable": False,
                "model_installed": False,
                "model_ready": False,
                "provider_status": status,
            }
        except ModelResponseError:
            return {
                "provider_reachable": False,
                "model_installed": False,
                "model_ready": False,
                "provider_status": "invalid_catalog_response",
            }
        installed = self._model in ids
        return {
            "provider_reachable": True,
            "model_installed": installed,
            "model_ready": installed,
            "provider_status": "ready" if installed else "configured_model_not_found",
        }

    async def health(self) -> bool:
        return bool((await self.diagnostics()).get("model_ready", False))
