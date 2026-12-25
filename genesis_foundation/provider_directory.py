"""Runtime provider directory with explicit health and enablement state."""
from __future__ import annotations

from dataclasses import dataclass, replace
from threading import RLock

from .models import ModelCapability, RoutingRequest
from .providers import GatewayResult, ProviderGateway, ProviderTarget
from .router import IntelligentRouter


@dataclass(frozen=True, slots=True)
class ProviderRuntimeState:
    enabled: bool = True
    health_checked: bool = False
    healthy: bool = False
    estimated_latency_ms: int = 0


class ProviderDirectory:
    """Thread-safe in-memory provider registry; health is supplied by the host.

    Credentials remain inside injected adapter instances and are never included
    in directory snapshots or UI-facing status metadata.
    """

    def __init__(self) -> None:
        self._lock = RLock()
        self._targets: dict[str, ProviderTarget] = {}
        self._states: dict[str, ProviderRuntimeState] = {}

    def register(self, target: ProviderTarget, *, enabled: bool = True) -> None:
        if not isinstance(target, ProviderTarget):
            raise ValueError("target must be a ProviderTarget")
        if not isinstance(enabled, bool):
            raise ValueError("enabled must be a boolean")
        provider = target.capability.provider
        with self._lock:
            if provider in self._targets:
                raise ValueError(f"provider already registered: {provider}")
            self._targets[provider] = target
            self._states[provider] = ProviderRuntimeState(
                enabled=enabled,
                health_checked=False,
                healthy=False,
                estimated_latency_ms=target.capability.estimated_latency_ms,
            )

    def set_enabled(self, provider: str, enabled: bool) -> None:
        if not isinstance(enabled, bool):
            raise ValueError("enabled must be a boolean")
        with self._lock:
            state = self._states.get(provider)
            if state is None:
                raise KeyError(f"unknown provider: {provider}")
            # Re-enabling invalidates the old health result; the host must probe again.
            if enabled and not state.enabled:
                self._states[provider] = replace(
                    state, enabled=True, health_checked=False, healthy=False
                )
            else:
                self._states[provider] = replace(state, enabled=enabled)

    def record_health(
        self,
        provider: str,
        *,
        healthy: bool,
        estimated_latency_ms: int | None = None,
    ) -> None:
        if not isinstance(healthy, bool):
            raise ValueError("healthy must be a boolean")
        if estimated_latency_ms is not None and (
            isinstance(estimated_latency_ms, bool)
            or not isinstance(estimated_latency_ms, int)
            or estimated_latency_ms < 0
        ):
            raise ValueError("estimated_latency_ms must be a non-negative integer")
        with self._lock:
            state = self._states.get(provider)
            if state is None:
                raise KeyError(f"unknown provider: {provider}")
            latency = (
                state.estimated_latency_ms
                if estimated_latency_ms is None
                else estimated_latency_ms
            )
            self._states[provider] = replace(
                state,
                health_checked=True,
                healthy=healthy,
                estimated_latency_ms=latency,
            )

    def snapshot(self) -> list[dict[str, object]]:
        with self._lock:
            targets = tuple(self._targets.items())
            states = dict(self._states)
        output: list[dict[str, object]] = []
        for provider, target in targets:
            state = states[provider]
            if not state.enabled:
                status = "disabled"
            elif not state.health_checked:
                status = "unverified"
            elif state.healthy:
                status = "healthy"
            else:
                status = "unavailable"
            output.append({
                "provider": provider,
                "model_id": target.model_id,
                "mode": target.capability.mode,
                "enabled": state.enabled,
                "status": status,
                "health_checked": state.health_checked,
                "estimated_latency_ms": state.estimated_latency_ms,
                "max_context_tokens": target.capability.max_context_tokens,
                "circuit": target.circuit_breaker.snapshot(),
            })
        return output

    def build_gateway(self) -> ProviderGateway:
        with self._lock:
            targets = tuple(self._targets.items())
            states = dict(self._states)

        routed_targets: list[ProviderTarget] = []
        capabilities: list[ModelCapability] = []
        for provider, target in targets:
            state = states[provider]
            capability = replace(
                target.capability,
                healthy=state.enabled and state.health_checked and state.healthy,
                estimated_latency_ms=state.estimated_latency_ms,
            )
            capabilities.append(capability)
            routed_targets.append(ProviderTarget(
                capability=capability,
                model_id=target.model_id,
                adapter=target.adapter,
                circuit_breaker=target.circuit_breaker,
            ))
        return ProviderGateway(IntelligentRouter(capabilities), routed_targets)

    def generate(self, request: RoutingRequest, prompt: str) -> GatewayResult:
        return self.build_gateway().generate(request, prompt)
