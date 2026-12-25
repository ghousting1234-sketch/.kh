import unittest

from genesis_foundation import (
    ApprovalError, Complexity, FailureKind, IntentOrchestrator, IntelligentRouter,
    ModelCapability, NoCapableProvider, PlanError, PlanStatus, PlanStep, RoutingRequest,
    Sensitivity, StepStatus, TaskKind, ToolEffect, ToolExecutionError,
    ToolRegistry, ToolSpec,
)


class RouterTests(unittest.TestCase):
    def setUp(self):
        kinds = frozenset(TaskKind)
        local = ModelCapability("local", "local", kinds, frozenset({"text", "image"}), 4096, True, 900)
        remote = ModelCapability("remote", "remote", kinds, frozenset({"text", "image"}), 32768, True, 450)
        self.router = IntelligentRouter([local, remote])

    def test_simple_public_prefers_local(self):
        request = RoutingRequest(TaskKind.CHAT, complexity=Complexity.SIMPLE)
        self.assertEqual(self.router.decide(request).selected.mode, "local")

    def test_complex_public_prefers_remote(self):
        request = RoutingRequest(TaskKind.CODING, complexity=Complexity.COMPLEX)
        self.assertEqual(self.router.decide(request).selected.mode, "remote")

    def test_personal_data_stays_local_by_default(self):
        request = RoutingRequest(TaskKind.CHAT, sensitivity=Sensitivity.PERSONAL)
        self.assertEqual(self.router.decide(request).selected.mode, "local")

    def test_secret_data_never_routes_remote(self):
        request = RoutingRequest(TaskKind.DATA, sensitivity=Sensitivity.SECRET)
        decision = self.router.decide(request)
        self.assertEqual(decision.selected.mode, "local")
        self.assertEqual(decision.fallbacks, ())

    def test_secret_current_information_fails_closed(self):
        request = RoutingRequest(
            TaskKind.RESEARCH,
            sensitivity=Sensitivity.SECRET,
            needs_current_info=True,
        )
        with self.assertRaises(NoCapableProvider):
            self.router.decide(request)

    def test_personal_current_information_requires_remote_permission(self):
        request = RoutingRequest(
            TaskKind.RESEARCH,
            sensitivity=Sensitivity.PERSONAL,
            needs_current_info=True,
            allow_remote_for_personal=False,
        )
        with self.assertRaises(NoCapableProvider):
            self.router.decide(request)

    def test_personal_current_information_routes_remote_after_explicit_permission(self):
        request = RoutingRequest(
            TaskKind.RESEARCH,
            sensitivity=Sensitivity.PERSONAL,
            needs_current_info=True,
            allow_remote_for_personal=True,
        )
        decision = self.router.decide(request)
        self.assertEqual(decision.selected.mode, "remote")

    def test_offline_forces_local(self):
        request = RoutingRequest(TaskKind.REASONING, internet_available=False)
        self.assertEqual(self.router.decide(request).selected.mode, "local")

    def test_current_information_requires_remote(self):
        request = RoutingRequest(TaskKind.RESEARCH, needs_current_info=True)
        self.assertEqual(self.router.decide(request).selected.mode, "remote")

    def test_current_information_without_internet_fails_closed(self):
        request = RoutingRequest(TaskKind.RESEARCH, needs_current_info=True, internet_available=False)
        with self.assertRaises(Exception):
            self.router.decide(request)

    def test_authentication_failure_never_falls_back(self):
        decision = self.router.decide(RoutingRequest(TaskKind.CHAT, complexity=Complexity.SIMPLE))
        self.assertIsNone(self.router.fallback_after(decision, FailureKind.AUTHENTICATION))


class OrchestratorTests(unittest.TestCase):
    def setUp(self):
        self.calls = []
        registry = ToolRegistry()
        registry.register(ToolSpec(
            "read", "read a value", ToolEffect.READ_ONLY, frozenset({"data:read"}),
            lambda args: {"value": args["value"]},
        ))
        registry.register(ToolSpec(
            "write", "write a value", ToolEffect.REVERSIBLE, frozenset({"data:write"}),
            lambda args: self.calls.append(args) or {"saved": True},
        ))
        registry.register(ToolSpec(
            "delete", "delete data", ToolEffect.DESTRUCTIVE, frozenset({"data:delete"}),
            lambda args: {"deleted": True},
        ))
        self.engine = IntentOrchestrator(registry)

    def test_read_only_plan_runs_without_write_approval(self):
        plan = self.engine.create_plan("Read", [PlanStep("r", "read", "read", {"value": 7})])
        self.assertEqual(plan.status, PlanStatus.DRAFT)
        self.engine.execute_approved(plan.plan_id, frozenset({"data:read"}))
        self.assertEqual(plan.status, PlanStatus.COMPLETED)

    def test_write_requires_exact_plan_approval(self):
        plan = self.engine.create_plan("Write", [PlanStep("w", "write", "write", {"x": 1})])
        with self.assertRaises(ApprovalError):
            self.engine.approve(plan.plan_id, "APROVAR PLANO")
        self.engine.approve(plan.plan_id, f"APROVAR PLANO {plan.plan_id}")
        self.engine.execute_approved(plan.plan_id, frozenset({"data:write"}))
        self.assertTrue(self.calls)

    def test_destructive_step_requires_second_confirmation(self):
        plan = self.engine.create_plan("Delete", [PlanStep("d", "delete", "delete")])
        self.engine.approve(plan.plan_id, f"APROVAR PLANO {plan.plan_id}")
        self.engine.execute_approved(plan.plan_id, frozenset({"data:delete"}))
        self.assertEqual(plan.steps[0].status, StepStatus.BLOCKED)
        plan.steps[0].status = StepStatus.PENDING
        self.engine.execute_approved(
            plan.plan_id, frozenset({"data:delete"}), {"d": "CONFIRMAR ETAPA d"}
        )
        self.assertEqual(plan.status, PlanStatus.COMPLETED)

    def test_missing_scope_blocks_execution(self):
        plan = self.engine.create_plan("Write", [PlanStep("w", "write", "write")])
        self.engine.approve(plan.plan_id, f"APROVAR PLANO {plan.plan_id}")
        self.engine.execute_approved(plan.plan_id, frozenset())
        self.assertEqual(plan.steps[0].error_code, "missing_scope")
        self.assertEqual(self.calls, [])

    def test_unknown_tool_is_rejected(self):
        with self.assertRaises(PlanError):
            self.engine.create_plan("bad", [PlanStep("x", "x", "shell.exec")])

    def test_dependency_cycle_is_rejected(self):
        steps = [
            PlanStep("a", "A", depends_on=("b",)),
            PlanStep("b", "B", depends_on=("a",)),
        ]
        with self.assertRaises(PlanError):
            self.engine.create_plan("cycle", steps)

    def test_failed_handler_is_not_marked_completed(self):
        registry = ToolRegistry()
        def fail(_args):
            raise RuntimeError("private detail must not leak")
        registry.register(ToolSpec("fail", "failing tool", ToolEffect.READ_ONLY, frozenset(), fail))
        engine = IntentOrchestrator(registry)
        plan = engine.create_plan("fail", [PlanStep("f", "fail", "fail")])
        with self.assertRaises(ToolExecutionError):
            engine.execute_approved(plan.plan_id, frozenset())
        self.assertEqual(plan.steps[0].status, StepStatus.FAILED)
        self.assertEqual(plan.steps[0].error_code, "RuntimeError")


if __name__ == "__main__":
    unittest.main()
