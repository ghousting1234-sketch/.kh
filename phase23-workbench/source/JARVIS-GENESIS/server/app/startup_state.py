from __future__ import annotations
import json, os
from pathlib import Path
from typing import Any
_ALLOWED = {"unknown", "waiting_ollama", "checking_model", "downloading_model", "verifying_model", "ready", "ollama_unreachable", "startup_timeout", "pull_failed", "model_verify_failed"}
_DEFAULT = {"state": "unknown", "message": "Estado de inicialização ainda não foi informado.", "updated_at": None}
def read_model_setup_status(path: str | Path | None = None) -> dict[str, Any]:
    target = Path(path or os.getenv("JARVIS_MODEL_SETUP_STATE_FILE", "/tmp/jarvis-model-setup-state.json"))
    try: raw = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError): return dict(_DEFAULT)
    if not isinstance(raw, dict): return dict(_DEFAULT)
    state, message, updated = raw.get("state"), raw.get("message"), raw.get("updated_at")
    if not isinstance(state, str) or state not in _ALLOWED: return dict(_DEFAULT)
    if not isinstance(message, str): message = _DEFAULT["message"]
    if not isinstance(updated, str): updated = None
    return {"state": state, "message": message[:180], "updated_at": updated}


_VISION_ALLOWED = {"not_configured", "waiting_ollama", "checking_model", "downloading_model", "verifying_model", "ready", "ollama_unreachable", "startup_timeout", "pull_failed", "model_verify_failed"}
_VISION_DEFAULT = {"state": "not_configured", "message": "Nenhum modelo visual foi configurado.", "updated_at": None}

def read_vision_setup_status(path: str | Path | None = None) -> dict[str, Any]:
    target = Path(path or os.getenv("JARVIS_VISION_SETUP_STATE_FILE", "/tmp/jarvis-vision-setup-state.json"))
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return dict(_VISION_DEFAULT)
    if not isinstance(raw, dict):
        return dict(_VISION_DEFAULT)
    state, message, updated = raw.get("state"), raw.get("message"), raw.get("updated_at")
    if not isinstance(state, str) or state not in _VISION_ALLOWED:
        return dict(_VISION_DEFAULT)
    if not isinstance(message, str):
        message = _VISION_DEFAULT["message"]
    if not isinstance(updated, str):
        updated = None
    return {"state": state, "message": message[:180], "updated_at": updated}
