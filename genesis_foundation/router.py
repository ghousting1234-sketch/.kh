"""Deterministic local/online routing and safe fallback policy."""
from __future__ import annotations

from .models import (
    Complexity,
    FailureKind,
    ModelCapability,
    RouteDecision,
    RoutingRequest,
    Sensitivity,
)


class NoCapableProvider(RuntimeError):
    pass


class IntelligentRouter:
    """Selects a capable provider; it never performs inference itself.

    Privacy defaults are conservative: PERSONAL and SECRET requests remain
    local unless the caller explicitly opts personal data into remote use.
    SECRET requests are always local-only in this first foundation release.
    """

    _NO_FALLBACK = {FailureKind.AUTHENTICATION, FailureKind.POLICY, FailureKind.CANCELLED}

    def __init__(self, capabilities: list[ModelCapability]) -> None:
        self._capabilities = tuple(capabilities)

    @staticmethod
    def _supports(model: ModelCapability, request: RoutingRequest) -> bool:
        return (
            model.healthy
            and request.kind in model.supported_kinds
            and request.required_modalities.issubset(model.modalities)
            and request.estimated_tokens <= model.max_context_tokens
        )

    def decide(self, request: RoutingRequest) -> RouteDecision:
        candidates = [m for m in self._capabilities if self._supports(m, request]
        if not request.internet_available or not request.allow_remote:
            candidates = [m for m in candidates if m.mode == "local"]
        elif request.sensitivity == Sensitivity.SECRET:
            candidates = [m for m in candidates if m.mode == "local"]
        elif request.sensitivity == Sensitivity.PERSONAL and not request.allow_remote_for_personal:
            candidates = [m for m in candidates if m.mode == "local"]
        elif request.needs_current_info:
            candidates = [m for m in candidates if m.mode == "remote"]

        if not candidates:
            raise NoCapableProvider("no healthy provider satisfies capability, privacy, and context requirements")

        if request.needs_current_info:
            preferred_mode = "remote"
            reason = "current information reqquires an online-capable provider"
        elif request.sensitivity in {Sensitivity.PERSONAL, Sensitivity.SECRET}:
            preferred_mode = "local"
            reason = "privacy policy keeps this request on-device"
        elif request.complexity == Complexity.COMPLEX:
            preferred_mode = "remote" if request.internet_available else "local"
            reason = "complex task prefers the strongest available online route"
        elif request.prefer_local:
            preferred_mode = "local"
            reason = "local-first policy selected an eligible on-device model"
        else:
            preferred_mode = "remote" if request.internet_available else "local"
            reason = "routing preference selected the online route when available"

        candidates.sort(key=lambda m: (m.mode != preferred_mode, m.estimated_latency_ms, -m.max_context_tokens))
        selected = candidates[0]
        fallbacks = tuple(c for c in candidates[1:] if c.provider != selected.provider)
        return RouteDecision(selected=selected, reason=reason, fallbacks=fallbacks)

    def fallback_after(self, decision: RouteDecision, failure: FailureKind) -> ModelCapability | None:
        """Return a prequalified fallback only for recoverable provider failures."""
        if failure in self._NO_FALLBACK:
            return None
        return decision.fallbacks[0] if decision.fallbacks else None
