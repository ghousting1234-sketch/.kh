"""Supervised task planning and allow-listed tool execution."""
from __future__ import annotations
import json
import uuid
from dataclasses import dataclass
from typing import Any, Callable, Mapping
from .models import PlanStatus, PlanStep, StepStatus, TaskPlan, ToolEffect

class PlanError(ValueError):
    pass

class ApprovalError(PermissionError):
    pass

class ToolExecutionError(RuntimeError):
    pass

ToolHandler = Callable[[Mapping[str, Any]], Mapping[str, Any]]

@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    effect: ToolEffect
    required_scopes: frozenset[str]
    handler: ToolHandler

class ToolRegistry:
    """Allow-list of explicit host-provided adapters; no dynamic loading."""
    def __init__(self) -> None:
        self._tools: dict[str, ToolSpec] = {}

    def register(self, spec: ToolSpec) -> None:
        if not spec.name.strip() or spec.name in self._tools:
            raise ValueError("tool name must be non-empty and unique")
        if not callable(spec.handler):
            raise ValueError("tool handler must be callable")
        self._tools[spec.name] = spec

    def get(self, name: str) -> ToolSpec:
        try:
            return self._tools[name]
        except KeyError as exc:
            raise PlanError(f"unregistered tool: {name}") from exc

    def names(self) -> tuple[str, ...]:
        return tuple(sorted(self._tools))

class IntentOrchestrator:
    """Plans and runs only injected tools, gated by explicit user permission."""
    MAX_STEPS = 30
    MAX_ARGUMENT_BYTES = 16_384

    def __init__(self, registry: ToolRegistry | None = None) -> None:
        self.registry = registry or ToolRegistry()
        self._plans: dict[str, TaskPlan] = {}

    def create_plan(self, objective: str, steps: list[PlanStep]) -> TaskPlan:
        if not objective.strip():
            raise PlanError("objective must not be empty")
        if not 1 <= len(steps) <= self.MAX_STEPS:
            raise PlanError("invalid step count")
        ids = [step.step_id for step in steps]
        if any(not value.strip() for value in ids) or len(ids) != len(set(ids)):
            raise PlanError("step IDs must be non-empty and unique")
        known = set(ids)
        needs_approval = False
        for step in steps:
            if not isinstance(step.arguments, Mapping):
                raise PlanError("step arguments must be an object")
            try:
                size = len(json.dumps(step.arguments, ensure_ascii=False, allow_nan=False).encode("utf-8"))
            except (TypeError, ValueError) as exc:
                raise PlanError("step arguments must be JSON-safe") from exc
            if size > self.MAX_ARGUMENT_BYTES:
                raise PlanError("step arguments exceed size limit")
            if any(dep not in known or dep == step.step_id for dep in step.depends_on):
                raise PlanError(f"invalid dependency in step {step.step_id}")
            if step.tool_name:
                needs_approval |= self.registry.get(step.tool_name).effect != ToolEffect.READ_ONLY
        ordered = self._topological_order(steps)
        plan = TaskPlan(
            plan_id=uuid.uuid4().hex,
            objective=objective.strip(),
            steps=ordered,
            status=PlanStatus.WAITING_APPROVAL if needs_approval else PlanStatus.DRAFT,
            requires_approval=needs_approval,
        )
        self._plans[plan.plan_id] = plan
        return plan

    @staticmethod
    def _topological_order(steps: list[PlanStep]) -> list[PlanStep]:
        by_id = {step.step_id: step for step in steps}
        ordered: list[PlanStep] = []
        temporary: set[str] = set()
        permanent: set[str] = set()

        def visit(step_id: str) -> None:
            if step_id in permanent:
                return
            if step_id in temporary:
                raise PlanError("task plan contains a dependency cycle")
            temporary.add(step_id)
            for dep in by_id[step_id].depends_on:
                visit(dep)
            temporary.remove(step_id)
            permanent.add(step_id)
            ordered.append(by_id[step_id])

        for step in steps:
            visit(step.step_id)
        return ordered

    def get_plan(self, plan_id: str) -> TaskPlan:
        try:
            return self._plans[plan_id]
        except KeyError as exc:
            raise PlanError("unknown plan") from exc

    def approve(self, plan_id: str, confirmation: str) -> TaskPlan:
        plan = self.get_plan(plan_id)
        if not plan.requires_approval or plan.status != PlanStatus.WAITING_APPROVAL:
            raise ApprovalError("plan is not awaiting approval")
        if confirmation != f"APROVAR PLANO {plan_id}":
            raise ApprovalError("explicit plan approval did not match")
        plan.status = PlanStatus.APPROVED
        return plan

    def reject(self, plan_id: str) -> TaskPlan:
        plan = self.get_plan(plan_id)
        if plan.status in {PlanStatus.COMPLETED, PlanStatus.FAILED}:
            raise PlanError("finished plans cannot be rejected")
        plan.status = PlanStatus.REJECTED
        return plan

    def execute_approved(
        self,
        plan_id: str,
        granted_scopes: frozenset[str],
        step_confirmations: Mapping[str, str] | None = None,
    ) -> TaskPlan:
        plan = self.get_plan(plan_id)
        if plan.requires_approval and plan.status != PlanStatus.APPROVED:
            raise ApprovalError("plan must be explicitly approved before execution")
        confirmations = step_confirmations or {}
        for step in plan.steps:
            if step.status == StepStatus.COMPLETED or step.tool_name is None:
                continue
            if any(
                next(item for item in plan.steps if item.step_id == dep).status != StepStatus.COMPLETED
                for dep in step.depends_on
            ):
                step.status = StepStatus.BLOCKED
                continue
            spec = self.registry.get(step.tool_name)
            if not spec.required_scopes.issubset(granted_scopes):
                step.status = StepStatus.BLOCKED
                step.error_code = "missing_scope"
                continue
            if spec.effect in {ToolEffect.DESTRUCTIVE, ToolEffect.SENSITIVE}:
                expected = f"CONFIRMAR ETAPA {step.step_id}"
                if confirmations.get(step.step_id) != expected:
                    step.status = StepStatus.BLOCKED
                    step.error_code = "step_confirmation_required"
                    continue
            step.status = StepStatus.RUNNING
            try:
                result = spec.handler(dict(step.arguments))
                if not isinstance(result, Mapping):
                    raise TypeError("handler must return an object")
                json.dumps(result, ensure_ascii=False, allow_nan=False)
                step.result = dict(result)
                step.status = StepStatus.COMPLETED
                step.error_code = None
            except Exception as exc:
                step.status = StepStatus.FAILED
                step.error_code = type(exc).__name__
                plan.status = PlanStatus.FAILED
                raise ToolExecutionError(
                    f"tool step {step.step_id} failed ({type(exc).__name__})"
                ) from exc

        runnable = [step for step in plan.steps if step.tool_name is not None]
        if any(step.status == StepStatus.FAILED for step in runnable):
            plan.status = PlanStatus.FAILED
        elif any(step.status == StepStatus.BLOCKED for step in runnable):
            plan.status = PlanStatus.APPROVED if plan.requires_approval else PlanStatus.DRAFT
        elif all(step.status == StepStatus.COMPLETED for step in runnable):
            plan.status = PlanStatus.COMPLETED
        return plan
