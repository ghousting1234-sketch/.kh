from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Annotated, Callable, Sequence

from pydantic import BaseModel, Field, ValidationError

from .context import ContextBuilder
from .providers import ModelProvider, ModelResponseError

HistoryLoader = Callable[[str], list[dict[str, str]]]
MemoryLoader = Callable[[str, str], list[str]]


class PlanStep(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    action: str = Field(min_length=2, max_length=600)
    verification: str = Field(min_length=2, max_length=300)
    requires_confirmation: bool = False


class TaskPlan(BaseModel):
    objective: str = Field(min_length=2, max_length=600)
    steps: list[PlanStep] = Field(min_length=1, max_length=8)
    risks: list[Annotated[str, Field(min_length=2, max_length=300)]] = Field(default_factory=list, max_length=8)
    completion_criteria: list[Annotated[str, Field(min_length=2, max_length=300)]] = Field(min_length=1, max_length=8)


PLAN_SYSTEM_PROMPT = """
Você é o Reasoning Engine do JARVIS GENESIS. Sua única tarefa nesta chamada é
analisar o objetivo e produzir um plano verificável. NÃO execute comandos,
NÃO acesse arquivos, NÃO chame ferramentas e NÃO alegue que algo foi feito.
Retorne SOMENTE um objeto JSON válido, sem markdown, com esta estrutura:
{
  "objective": "objetivo resumido",
  "steps": [
    {"title": "etapa", "action": "o que deve ser feito", "verification": "como verificar", "requires_confirmation": false}
  ],
  "risks": ["risco ou dependência"],
  "completion_criteria": ["condição objetiva de conclusão"]
}
Crie de 3 a 8 etapas concretas, ordenadas e curtas. Não invente integrações ou
resultados. Marque requires_confirmation=true em ações externas, destrutivas,
financeiras, de publicação, envio de dados ou alteração de infraestrutura.
Quando faltar informação, registre a suposição/risco em vez de inventar.
Responda sempre em português brasileiro.
""".strip()


@dataclass(slots=True)
class ReasoningEngine:
    """Creates a bounded, schema-validated plan; it never executes plan steps."""

    provider: ModelProvider
    context_builder: ContextBuilder
    history_loader: HistoryLoader
    memory_loader: MemoryLoader
    temperature: float = 0.2
    context_window: int = 4096

    async def plan(self, device_id: str, goal: str, constraints: Sequence[str] = ()) -> TaskPlan:
        goal = goal.strip()
        if not goal:
            raise ModelResponseError("O objetivo do plano está vazio.")

        history = self.history_loader(device_id)
        memories = self.memory_loader(device_id, goal)
        messages = self.context_builder.build(history, memories, goal)
        messages[0]["content"] += "\n\n" + PLAN_SYSTEM_PROMPT
        messages[-1]["content"] = json.dumps(
            {"goal": goal, "constraints": list(constraints)[:8]},
            ensure_ascii=False,
            separators=(",", ":"),
        )

        reply = await self.provider.generate(
            messages,
            temperature=self.temperature,
            context_window=self.context_window,
        )
        return self._parse_plan(reply.content)

    @staticmethod
    def _parse_plan(raw: str) -> TaskPlan:
        text = raw.strip()
        if text.startswith("```"):
            text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.IGNORECASE)
            text = re.sub(r"\s*```$", "", text)
        start = text.find("{")
        end = text.rfind("}")
        if start < 0 or end <= start:
            raise ModelResponseError("O modelo não retornou um plano JSON válido.")
        try:
            payload = json.loads(text[start : end + 1])
            plan = TaskPlan.model_validate(payload)
        except (json.JSONDecodeError, ValidationError, TypeError, ValueError) as exc:
            raise ModelResponseError("O modelo retornou um plano fora do formato esperado.") from exc

        # Enforce confirmation on consequential actions even if the model forgot.
        confirmation_terms = (
            "publicar", "implantar", "deploy", "excluir", "apagar", "remover",
            "enviar", "compartilhar", "comprar", "pagar", "transferir", "revogar",
        )
        normalized_steps: list[PlanStep] = []
        for step in plan.steps:
            text_to_check = f"{step.title} {step.action}".casefold()
            needs_confirmation = step.requires_confirmation or any(
                term in text_to_check for term in confirmation_terms
            )
            normalized_steps.append(
                step.model_copy(update={"requires_confirmation": needs_confirmation})
            )
        return plan.model_copy(update={"steps": normalized_steps})
