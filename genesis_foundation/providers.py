"""Provider gateway with validated output, circuit breaking and safe fallback."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Mapping, Protocol

from .models import FailureKind, ModelCapability, RouteDecision, RoutingRequest
from .resilience import CircuitBreaker
from .router import IntelligentRouter, NoCapableProvider


class ProviderCallError(RuntimeError):
    """Sanitized adapter failure; never include credentials or prompt content."""

    def __init__(self, kind: FailureKind) -> None:
        self.kind = kind
        super().__init__(kind.value)


class ProviderAdapter(Protocol):
    def __call__(self, *, prompt: str, model: str) -> Mapping[str, object]: ...


@dataclass(frozen=True)
class ProviderTarget:
    capability: ModelCapability
    model_id: str
    adapter: ProviderAdapter
    circuit_breaker: CircuitBreaker = field(default_factory=CircuitBreaker, compare=False)

    def __post_init__(self) -> None:
        if not isinstance(self.model_id, str) or not self.model_id.strip():
            raise ValueError("model_id must not be empty")
        if not callable(self.adapter):
            raise ValueError("adapter must be callable")
        if not isinstance(self.circuit_breaker, CircuitBreaker):
            raise ValueError("circuit_breaker must be a CircuitBreaker")


@dataclass(frozen=True)
class GatewayResult:
    text: str
    provider: str
    model_id: str
    attempts: int
    fallback_used: bool


class ProviderGateway:
    """Runs a prequalified route through injected adapters, with safe fallback."""

    _CIRCUIT_FAILURES = {
        FailureKind.TIMEOUT,
        FailureKind.RATE_LIMIT,
        FailureKind.UNAVAILABLE,
        FailureKind.INVALID_RESPONSE,
        FailureKind.UNKNOWN,
    }

    def __init__(self, router: IntelligentRouter, targets: list[ProviderTarget]) -> None:
        self.router = router
        self._targets: dict[str, ProviderTarget] = {}
        for target in targets:
            provider = target.capability.provider
            if provider in self._targets:
                raise ValueError(f"duplicate provider target: {provider}")
            self._targets[provider] = target

    @staticmethod
    def _extract_text(payload: Mapping[str, object]) -> str:
        if not isinstance(payload, Mapping):
            raise ProviderCallError(FailureKind.INVALID_RESPONSE)
        value = payload.get("text")
        if not isinstance(value, str) or not value.strip():
            raise ProviderCallError(FailureKind.INVALID_RESPONSE)
        return value.strip()

    def _invoke(
        self, capability: ModelCapability, prompt: str
    ) -> GatewayResult:
        target = self._targets.get(capability.provider)
        if target is None or target.capability != capability:
            raise ProviderCallError(FailureKind.UNAVAILABLE)
        try:
            payload = target.adapter(prompt=prompt, model=target.model_id)
        except ProviderCallError:
            raise
        except TimeoutError as exc:
            raise ProviderCallError(FailureKind.TIMEOUT) from exc
        except Exception as exc:
            # Do not leak arbitrary adapter exception text into logs/UI.
            raise ProviderCallError(FailureKind.UNKNOWN) from exc
        return GatewayResult(
            text=self._extract_text(payload),
            provider=capability.provider,
            model_id=target.model_id,
            attempts=1,
            fallback_used=False,
        )

    def generate(self, request: RoutingRequest, prompt: str) -> GatewayResult:
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("prompt must not be empty")

        decision: RouteDecision = self.router.decide(request)
        # Every candidate is visited at most once. Circuit-open providers are
        # skipped; fatal auth/policy/cancel errors never trigger a fallback.
        candidates = (decision.selected, *decision.fallbacks)
        attempts = 0

        for capability in candidates:
            target = self._targets.get(capability.provider)
            breaker = target.circuit_breaker if target is not None else None
            if breaker is not None and not breaker.allow_request():
                continue

            attempts += 1
            try:
                result = self._invoke(capability, prompt)
                if breaker is not None:
                    breaker.record_success()
                return GatewayResult(
                    text=result.text,
                    provider=result.provider,
                    model_id=result.model_id,
                    attempts=attempts,
                    fallback_used=capability.provider != decision.selected.provider,
                )
            except ProviderCallError as exc:
                if breaker is not None and exc.kind in self._CIRCUIT_FAILURES:
                    breaker.record_failure()
                if self.router.fallback_after(decision, exc.kind) is None:
                    break

        raise NoCapableProvider(
            "all eligible provider attempts failed, are circuit-open, or fallback was denied"
        )
