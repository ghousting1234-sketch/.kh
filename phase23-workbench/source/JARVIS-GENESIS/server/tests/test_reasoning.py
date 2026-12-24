from __future__ import annotations

import json
import unittest
from typing import Sequence

from app.neural import ContextBuilder, ModelReply, ModelResponseError, ReasoningEngine


class FakeProvider:
    model_name = "fake-model"

    def __init__(self, content: str):
        self.content = content
        self.last_messages: Sequence[dict[str, str]] | None = None

    async def generate(self, messages, *, temperature, context_window):
        self.last_messages = messages
        return ModelReply(content=self.content, model=self.model_name)

    async def health(self) -> bool:
        return True


class ReasoningEngineTests(unittest.IsolatedAsyncioTestCase):
    async def test_plan_is_validated_and_confirmation_is_enforced(self):
        provider = FakeProvider(json.dumps({
            "objective": "Publicar uma versão revisada",
            "steps": [
                {"title": "Revisar", "action": "Revisar arquivos e testes", "verification": "Checklist concluído", "requires_confirmation": False},
                {"title": "Publicar", "action": "Publicar a versão depois de aprovada", "verification": "Versão disponível", "requires_confirmation": False},
            ],
            "risks": ["Aprovação ainda pendente"],
            "completion_criteria": ["Testes aprovados", "Publicação confirmada"],
        }, ensure_ascii=False))
        engine = ReasoningEngine(
            provider=provider,
            context_builder=ContextBuilder(),
            history_loader=lambda _: [{"role": "assistant", "content": "Contexto anterior"}],
            memory_loader=lambda _device, _goal: ["O repositório principal é privado"],
        )

        plan = await engine.plan("device-001", "Organizar a publicação", ["Não alterar main"])

        self.assertEqual(len(plan.steps), 2)
        self.assertTrue(plan.steps[1].requires_confirmation)
        self.assertIn("Contexto anterior", str(provider.last_messages))
        self.assertIn("Não alterar main", str(provider.last_messages))

    async def test_plan_parser_accepts_json_fence(self):
        raw = """```json
        {"objective":"Testar","steps":[{"title":"Executar testes","action":"Executar suíte local","verification":"Todos passam","requires_confirmation":false}],"risks":[],"completion_criteria":["Suíte verde"]}
        ```"""
        plan = ReasoningEngine._parse_plan(raw)
        self.assertEqual(plan.objective, "Testar")

    async def test_plan_parser_rejects_invalid_schema(self):
        with self.assertRaises(ModelResponseError):
            ReasoningEngine._parse_plan('{"objective":"Sem etapas","steps":[],"completion_criteria":[]}')

    async def test_plan_parser_rejects_non_json_response(self):
        with self.assertRaises(ModelResponseError):
            ReasoningEngine._parse_plan("Aqui está o plano em texto livre")


if __name__ == "__main__":
    unittest.main()
