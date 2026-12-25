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

    Personal information stays local unless the caller explicitly authorizes
    remote processing. Secret information is always local-only. A request for
    current information fails closed when no online route is available.
    """

    _NO_FALLBACK = {
        FailureKind.AUTHENTICATION,
        FailureKind.POLICY,
        FailureKind.CANCELLED,
    }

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
        candidates = [
            model for model in self._capabilities if self._supports(model, request)
        ]

        # Privacy constraints take precedence over the need for fresh data.
        # Never send SECRET data remotely; PERSONAL data needs explicit permission.
        local_only = (
            request.sensitivity == Sensitivity.SECRET
            or (
                request.sensitivity == Sensitivity.PERSONAL
                and not request.allow_remote_for_personal
            )
            or not request.internet_available
            or not request.allow_remote
        )

        if local_only:
            # A local-only route cannot truthfully satisfy a request that requires
            # current online information. Fail closed instead of leaking the data.
            if request.needs_current_info:
                candidates = []
            else:
                candidates = [model for model in candidates if model.mode == "local"]
        elif request.needs_current_info:
            candidates = [model for model in candidates if model.mode == "remote"]

        if not candidates:
            raise NoCapableProvider(
                "no healthy provider satisfies capability, privacy, and context requirements"
            )

        if request.needs_current_info:
            preferred_mode = "remote"
            reason = "current information requires an online-capable provider"
        elif request.sensitivity in {Sensitivity.PERSONAL, Sensitivity.SECRET}:
            preferred_mode = "local"
            reason = "privacy policy keeps this request on-device by default"
        elif request.complexity == Complexity.COMPLEX:
            preferred_mode = "remote"
            reason = "complex task prefers the strongest available online route"
        elif request.prefer_local:
            preferred_mode = "local"
            reason = "local-first policy selected an eligible on-device model"
        else:
            preferred_mode = "remote"
            reason = "routing preference selected the online route when available"

        candidates.sort(
            key=lambda model: (
                model.mode != preferred_mode,
                model.estimated_latency_ms,
                -model.max_context_tokens,
            )
        )
        selected = candidates[0]
        fallbacks = tuple(
            model for model in candidates[1:] if model.provider != selected.provider
        )
        return RouteDecision(
            selected=selected,
            reason=reason,
            fallbacks=fallbacks,
        )

    def fallback_after(
        self, decision: RouteDecision, failure: FailureKind
    ) -> ModelCapability | None:
        """Return a prequalified fallback only for recoverable provider failures."""
        if failure in self._NO_FALLBACK:
            return None
        return decision.fallbacks[0] if decision.fallbacks else None
