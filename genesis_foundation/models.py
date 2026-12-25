"""Typed contracts for the JARVIS GENESIS foundation layer.

This package deliberately has no provider, Android, shell, or network dependency.
Adapters are injected by the host application.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Mapping


class TaskKind(str, Enum):
    CHAT = "chat"
    REASONING = "reasoning"
    VISION = "vision"
    SPEECH = "speech"
    RESEARCH = "research"
    CODING = "coding"
    AUTOMATION = "automation"
    DATA = "data"


class Complexity(str, Enum):
    SIMPLE = "simple"
    STANDARD = "standard"
    COMPLEX = "complex"


class Sensitivity(str, Enum):
    PUBLIC = "public"
    PERSONAL = "personal"
    SECRET = "secret"


class FailureKind(str, Enum):
    TIMEOUT = "timeout"
    RATE_LIMIT = "rate_limit"
    UNAVAILABLE = "unavailable"
    INVALID_RESPONSE = "invalid_response"
    AUTHENTICATION = "authentication"
    POLICY = "policy"
    CANCELLED = "cancelled"
    UNKNOWN = "unknown"


class ToolEffect(str, Enum):
    READ_ONLY = "read_only"
    REVERSIBLE = "reversible"
    EXTERNAL_SIDE_EFFECT = "external_side_effect"
    DESTRUCTIVE = "destructive"
    SENSITIVE = "sensitive"


class PlanStatus(str, Enum):
    DRAFT = "draft"
    WAITING_APPROVAL = "waiting_approval"
    APPROVED = "approved"
    COMPLETED = "completed"
    FAILED = "failed"
    REJECTED = "rejected"


class StepStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    BLOCKED = "blocked"


@dataclass(frozen=True)
class ModelCapability:
    provider: str
    mode: str  # "local" or "remote"
    supported_kinds: frozenset[TaskKind]
    modalities: frozenset[str] = frozenset({"text"})
    max_context_tokens: int = 4096
    healthy: bool = True
    estimated_latency_ms: int = 0

    def __post_init__(self) -> None:
        if not self.provider.strip():
            raise ValueError("provider must not be empty")
        if self.mode not in {"local", "remote"}:
            raise ValueError("mode must be 'local' or 'remote'")
        if self.max_context_tokens < 1:
            raise ValueError("max_context_tokens must be positive")
        if self.estimated_latency_ms < 0:
            raise ValueError("estimated_latency_ms cannot be negative")


@dataclass(frozen=True)
class RoutingRequest:
    kind: TaskKind
    complexity: Complexity = Complexity.STANDARD
    sensitivity: Sensitivity = Sensitivity.PUBLIC
    needs_current_info: bool = False
    internet_available: bool = True
    estimated_tokens: int = 1024
    required_modalities: frozenset[str] = frozenset({"text"})
    prefer_local: bool = True
    allow_remote: bool = True
    allow_remote_for_personal: bool = False

    def __post_init__(self) -> None:
        if self.estimated_tokens < 1:
            raise ValueError("estimated_tokens must be positive")
        if not self.required_modalities:
            raise ValueError("at least one modality is required")


@dataclass(frozen=True)
class RouteDecision:
    selected: ModelCapability
    reason: str
    fallbacks: tuple[ModelCapability, ...] = ()


@dataclass
class PlanStep:
    step_id: str
    description: str
    tool_name: str | None = None
    arguments: Mapping[str, Any] = field(default_factory=dict)
    depends_on: tuple[str, ...] = ()
    status: StepStatus = StepStatus.PENDING
    result: Mapping[str, Any] | None = None
    error_code: str | None = None


@dataclass
class TaskPlan:
    plan_id: str
    objective: str
    steps: list[PlanStep]
    status: PlanStatus = PlanStatus.DRAFT
    requires_approval: bool = False
