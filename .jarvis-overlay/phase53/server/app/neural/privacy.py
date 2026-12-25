"""Conservative privacy classification for hybrid inference routing."""
from __future__ import annotations
import re
import unicodedata
from enum import Enum

class DataSensitivity(str, Enum):
    PUBLIC = "public"
    SENSITIVE = "sensitive"

_SENSITIVE_MARKERS = re.compile(
    r"\b(?:senha|password|passcode|api[ -]?key|chave[ -]?(?:de[ -]?)?(?:api|privada|secreta)|"
    r"token|bearer|authorization|credential|credencial|secret|segredo|private[ -]?key|"
    r"cpf|cnpj|rg|passaporte|cartao[ -]?(?:de[ -]?)?(?:credito|debito)|"
    r"dados[ -]?(?:bancarios|financeiros)|conta[ -]?bancaria)\b",
    re.IGNORECASE,
)

def classify_sensitivity(text: str) -> DataSensitivity:
    normalized = unicodedata.normalize("NFKD", text or "")
    normalized = "".join(char for char in normalized if not unicodedata.combining(char))
    normalized = " ".join(normalized.split())
    return DataSensitivity.SENSITIVE if _SENSITIVE_MARKERS.search(normalized) else DataSensitivity.PUBLIC

def select_text_provider(configured_provider, user_text: str):
    """Route explicit sensitive requests to local Ollama or fail closed."""
    if classify_sensitivity(user_text) is DataSensitivity.PUBLIC:
        return configured_provider
    provider_id = getattr(configured_provider, "provider_id", "ollama")
    if provider_id != "openai_compatible":
        return configured_provider
    local_fallback = getattr(configured_provider, "fallback", None)
    if local_fallback is not None and getattr(local_fallback, "provider_id", "ollama") == "ollama":
        return local_fallback
    from .providers import ModelUnavailableError
    raise ModelUnavailableError(
        "Esta solicitação contém um marcador explícito de dado sensível, mas não há modelo local configurado. "
        "Configure um provedor local ou remova os dados privados antes de continuar."
    )
