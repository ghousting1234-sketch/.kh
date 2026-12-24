from __future__ import annotations

import re
from dataclasses import dataclass

from .config import NeuralSettings


@dataclass(frozen=True, slots=True)
class WorkloadProfile:
    name: str
    timeout_seconds: float
    max_tokens: int
    context_window: int
    temperature: float
    queue_timeout_seconds: float
    max_history_messages: int
    max_history_chars: int
    max_memory_chars: int

    @property
    def is_deep(self) -> bool:
        return self.name == "deep"


_DEEP_CUES = re.compile(
    r"\b(?:analise|analisar|análise|investigue|investigar|depure|depurar|debug|"
    r"depuração|implemente|implementar|desenvolva|desenvolver|arquitetura|"
    r"projeto|planeje|planejar|planejamento|compare|comparar|avalie|avaliar|"
    r"detalhadamente|passo\s+a\s+passo|otimize|otimizar|refatore|refatorar|"
    r"corrija|corrigir|diagnostique|diagnosticar|documente|documentar)\b",
    re.IGNORECASE,
)


def classify_workload(text: str, settings: NeuralSettings) -> WorkloadProfile:
    """Deterministic local routing; it does not spend a model call to classify the request."""
    normalized = text.strip()
    word_count = len(re.findall(r"\S+", normalized))
    question_count = normalized.count("?")
    line_count = normalized.count("\n") + 1
    has_code = any(marker in normalized for marker in ("```", "def ", "class ", "import ", "SELECT ", "stacktrace"))
    deep = (
        len(normalized) >= settings.deep_character_threshold
        or word_count >= settings.deep_word_threshold
        or question_count >= 3
        or line_count >= 6
        or has_code
        or bool(_DEEP_CUES.search(normalized))
    )

    if deep:
        return WorkloadProfile(
            name="deep",
            timeout_seconds=settings.deep_timeout_seconds,
            max_tokens=settings.deep_max_tokens,
            context_window=settings.context_window,
            temperature=min(settings.temperature, 0.35),
            queue_timeout_seconds=settings.deep_queue_timeout_seconds,
            max_history_messages=settings.max_history_messages,
            max_history_chars=settings.max_history_chars,
            max_memory_chars=settings.max_memory_chars,
        )

    return WorkloadProfile(
        name="fast",
        timeout_seconds=settings.fast_timeout_seconds,
        max_tokens=settings.fast_max_tokens,
        context_window=min(settings.context_window, settings.fast_context_window),
        temperature=settings.temperature,
        queue_timeout_seconds=settings.fast_queue_timeout_seconds,
        max_history_messages=settings.fast_history_messages,
        max_history_chars=settings.fast_history_chars,
        max_memory_chars=settings.fast_memory_chars,
    )
