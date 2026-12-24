from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class NeuralSettings:
    """Runtime settings for adaptive fast/deep inference profiles."""

    model_name: str
    temperature: float = 0.55
    context_window: int = 4096
    max_history_messages: int = 16
    max_history_chars: int = 16_000
    max_memory_chars: int = 4_000
    request_timeout_seconds: float = 300.0
    connect_timeout_seconds: float = 8.0
    fast_timeout_seconds: float = 30.0
    deep_timeout_seconds: float = 300.0
    fast_queue_timeout_seconds: float = 12.0
    deep_queue_timeout_seconds: float = 30.0
    max_pending_requests: int = 2
    fast_max_tokens: int = 128
    deep_max_tokens: int = 768
    fast_context_window: int = 2048
    fast_history_messages: int = 4
    fast_history_chars: int = 3_000
    fast_memory_chars: int = 800
    deep_character_threshold: int = 280
    deep_word_threshold: int = 45

    @classmethod
    def from_environment(cls, model_name: str) -> "NeuralSettings":
        temperature = float(os.getenv("JARVIS_MODEL_TEMPERATURE", "0.55"))
        if not 0.0 <= temperature <= 2.0:
            raise ValueError("JARVIS_MODEL_TEMPERATURE must be between 0 and 2")

        context_window = int(os.getenv("JARVIS_MODEL_CONTEXT_WINDOW", "4096"))
        history_messages = int(os.getenv("JARVIS_MAX_CONTEXT_MESSAGES", "16"))
        history_chars = int(os.getenv("JARVIS_MAX_CONTEXT_CHARS", "16000"))
        memory_chars = int(os.getenv("JARVIS_MAX_MEMORY_CONTEXT_CHARS", "4000"))
        request_timeout = float(os.getenv("JARVIS_MODEL_TIMEOUT_SECONDS", "300"))
        connect_timeout = float(os.getenv("JARVIS_MODEL_CONNECT_TIMEOUT_SECONDS", "8"))
        fast_timeout = float(os.getenv("JARVIS_FAST_TIMEOUT_SECONDS", "30"))
        deep_timeout = float(os.getenv("JARVIS_DEEP_TIMEOUT_SECONDS", "300"))
        fast_queue_timeout = float(os.getenv("JARVIS_FAST_QUEUE_TIMEOUT_SECONDS", "12"))
        deep_queue_timeout = float(os.getenv("JARVIS_DEEP_QUEUE_TIMEOUT_SECONDS", "30"))
        max_pending_requests = int(os.getenv("JARVIS_MAX_PENDING_REQUESTS", "2"))
        fast_tokens = int(os.getenv("JARVIS_FAST_MAX_TOKENS", "128"))
        deep_tokens = int(os.getenv("JARVIS_DEEP_MAX_TOKENS", "768"))
        fast_context_window = int(os.getenv("JARVIS_FAST_CONTEXT_WINDOW", "2048"))
        fast_history_messages = int(os.getenv("JARVIS_FAST_HISTORY_MESSAGES", "4"))
        fast_history_chars = int(os.getenv("JARVIS_FAST_HISTORY_CHARS", "3000"))
        fast_memory_chars = int(os.getenv("JARVIS_FAST_MEMORY_CHARS", "800"))
        deep_char_threshold = int(os.getenv("JARVIS_DEEP_CHARACTER_THRESHOLD", "280"))
        deep_word_threshold = int(os.getenv("JARVIS_DEEP_WORD_THRESHOLD", "45"))

        positive_values = {
            "JARVIS_MODEL_TIMEOUT_SECONDS": request_timeout,
            "JARVIS_MODEL_CONNECT_TIMEOUT_SECONDS": connect_timeout,
            "JARVIS_FAST_TIMEOUT_SECONDS": fast_timeout,
            "JARVIS_DEEP_TIMEOUT_SECONDS": deep_timeout,
            "JARVIS_FAST_QUEUE_TIMEOUT_SECONDS": fast_queue_timeout,
            "JARVIS_DEEP_QUEUE_TIMEOUT_SECONDS": deep_queue_timeout,
        }
        if any(value <= 0 for value in positive_values.values()):
            raise ValueError("JARVIS timeout settings must be positive")
        if not 0 <= max_pending_requests <= 16:
            raise ValueError("JARVIS_MAX_PENDING_REQUESTS must be between 0 and 16")
        if context_window < 512 or fast_context_window < 512:
            raise ValueError("JARVIS context windows must be at least 512")
        if any(value <= 0 for value in (fast_tokens, deep_tokens, deep_char_threshold, deep_word_threshold)):
            raise ValueError("JARVIS token and adaptive thresholds must be positive")
        if min(history_messages, history_chars, memory_chars, fast_history_messages, fast_history_chars, fast_memory_chars) < 0:
            raise ValueError("JARVIS context limits cannot be negative")

        return cls(
            model_name=model_name,
            temperature=temperature,
            context_window=context_window,
            max_history_messages=history_messages,
            max_history_chars=history_chars,
            max_memory_chars=memory_chars,
            request_timeout_seconds=request_timeout,
            connect_timeout_seconds=connect_timeout,
            fast_timeout_seconds=fast_timeout,
            deep_timeout_seconds=deep_timeout,
            fast_queue_timeout_seconds=fast_queue_timeout,
            deep_queue_timeout_seconds=deep_queue_timeout,
            max_pending_requests=max_pending_requests,
            fast_max_tokens=fast_tokens,
            deep_max_tokens=deep_tokens,
            fast_context_window=fast_context_window,
            fast_history_messages=fast_history_messages,
            fast_history_chars=fast_history_chars,
            fast_memory_chars=fast_memory_chars,
            deep_character_threshold=deep_char_threshold,
            deep_word_threshold=deep_word_threshold,
        )
