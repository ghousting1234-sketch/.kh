#!/usr/bin/env bash
set -euo pipefail

ollama serve >/tmp/jarvis-ollama.log 2>&1 &
OLLAMA_PID=$!
API_PID=""
MODEL_SETUP_PID=""
cleanup() {
  [[ -z "$API_PID" ]] || kill "$API_PID" 2>/dev/null || true
  [[ -z "$MODEL_SETUP_PID" ]] || kill "$MODEL_SETUP_PID" 2>/dev/null || true
  kill "$OLLAMA_PID" 2>/dev/null || true
  wait 2>/dev/null || true
}
trap cleanup EXIT INT TERM

MODEL="${OLLAMA_MODEL:-qwen2.5:3b}"
VISION_MODEL="${OLLAMA_VISION_MODEL:-}"
STATE_FILE="${JARVIS_MODEL_SETUP_STATE_FILE:-/tmp/jarvis-model-setup-state.json}"
VISION_STATE_FILE="${JARVIS_VISION_SETUP_STATE_FILE:-/tmp/jarvis-vision-setup-state.json}"
write_model_state() {
  JARVIS_STATE_FILE="$STATE_FILE" python3 - "$1" "$2" <<'PY_STATE'
import json, os, sys, tempfile
from datetime import datetime, timezone
path = os.environ["JARVIS_STATE_FILE"]
parent = os.path.dirname(path) or "."
os.makedirs(parent, exist_ok=True)
payload = {"state": sys.argv[1], "message": sys.argv[2][:180], "updated_at": datetime.now(timezone.utc).isoformat()}
fd, temp_path = tempfile.mkstemp(prefix=".jarvis-state-", dir=parent, text=True)
try:
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temp_path, path)
finally:
    try: os.unlink(temp_path)
    except FileNotFoundError: pass
PY_STATE
}

write_vision_state() {
  JARVIS_STATE_FILE="$VISION_STATE_FILE" python3 - "$1" "$2" <<'PY_VISION_STATE'
import json, os, sys, tempfile
from datetime import datetime, timezone
path = os.environ["JARVIS_STATE_FILE"]
parent = os.path.dirname(path) or "."
os.makedirs(parent, exist_ok=True)
payload = {"state": sys.argv[1], "message": sys.argv[2][:180], "updated_at": datetime.now(timezone.utc).isoformat()}
fd, temp_path = tempfile.mkstemp(prefix=".jarvis-vision-state-", dir=parent, text=True)
try:
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        json.dump(payload, stream, ensure_ascii=False)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temp_path, path)
finally:
    try: os.unlink(temp_path)
    except FileNotFoundError: pass
PY_VISION_STATE
}

setup_vision_model() {
  if [[ -z "$VISION_MODEL" ]]; then
    write_vision_state "not_configured" "Nenhum modelo visual foi configurado. Defina OLLAMA_VISION_MODEL para ativar o compartilhamento visual."
    return 0
  fi
  local attempts="${JARVIS_VISION_MODEL_PULL_ATTEMPTS:-2}"
  local pull_timeout="${JARVIS_VISION_PULL_TIMEOUT_SECONDS:-900}"
  local attempt=1 verify_wait=0
  [[ "$attempts" =~ ^[1-9][0-9]*$ ]] || attempts=2
  (( attempts <= 3 )) || attempts=3
  [[ "$pull_timeout" =~ ^[0-9]+$ ]] || pull_timeout=900
  (( pull_timeout >= 60 && pull_timeout <= 3600 )) || pull_timeout=900
  write_vision_state "checking_model" "Verificando se o modelo visual configurado está instalado."
  if ollama list | awk 'NR>1 {print $1}' | grep -Fqx -- "$VISION_MODEL"; then
    write_vision_state "ready" "Modelo visual instalado e disponível."
    echo "JARVIS: vision model $VISION_MODEL is already present"
    return 0
  fi
  write_vision_state "downloading_model" "Baixando o modelo visual opcional. O núcleo de texto continua disponível."
  while (( attempt <= attempts )); do
    if timeout "$pull_timeout" ollama pull "$VISION_MODEL"; then break; fi
    echo "JARVIS: vision model download attempt $attempt/$attempts failed"
    if (( attempt < attempts )); then sleep $((attempt * 5)); fi
    attempt=$((attempt + 1))
  done
  if (( attempt > attempts )); then
    write_vision_state "pull_failed" "O download do modelo visual falhou. O núcleo de texto continua disponível."
    return 1
  fi
  write_vision_state "verifying_model" "Conferindo a instalação do modelo visual."
  while (( verify_wait < 30 )); do
    if ollama list | awk 'NR>1 {print $1}' | grep -Fqx -- "$VISION_MODEL"; then
      write_vision_state "ready" "Modelo visual instalado e disponível."
      echo "JARVIS: vision model $VISION_MODEL is ready"
      return 0
    fi
    sleep 2; verify_wait=$((verify_wait + 2))
  done
  write_vision_state "model_verify_failed" "O modelo visual não apareceu na lista após o download."
  return 1
}

setup_model() {
  local startup_timeout="${JARVIS_OLLAMA_STARTUP_TIMEOUT_SECONDS:-180}"
  local attempts="${JARVIS_MODEL_PULL_ATTEMPTS:-3}"
  local waited=0 attempt=1 verify_wait=0
  [[ "$startup_timeout" =~ ^[0-9]+$ ]] || startup_timeout=180
  (( startup_timeout >= 10 && startup_timeout <= 600 )) || startup_timeout=180
  [[ "$attempts" =~ ^[1-9][0-9]*$ ]] || attempts=3
  (( attempts <= 5 )) || attempts=5

  if [[ -z "$VISION_MODEL" ]]; then
    write_vision_state "not_configured" "Nenhum modelo visual foi configurado. Defina OLLAMA_VISION_MODEL para ativar a visão."
  else
    write_vision_state "waiting_ollama" "Aguardando o Ollama para preparar o modelo visual opcional."
  fi
  write_model_state "waiting_ollama" "Aguardando o serviço local de inferência iniciar."
  until ollama list >/dev/null 2>&1; do
    if ! kill -0 "$OLLAMA_PID" 2>/dev/null; then
      write_model_state "ollama_unreachable" "O serviço Ollama encerrou antes de ficar disponível."
      return 1
    fi
    if (( waited >= startup_timeout )); then
      write_model_state "startup_timeout" "O serviço Ollama não respondeu dentro do limite de inicialização."
      return 1
    fi
    sleep 2; waited=$((waited + 2))
  done

  write_model_state "checking_model" "Verificando se o modelo configurado já está instalado."
  if ollama list | awk 'NR>1 {print $1}' | grep -Fqx -- "$MODEL"; then
    write_model_state "ready" "Modelo instalado e disponível para inferência."
    echo "JARVIS: model $MODEL is already present"
    setup_vision_model || true
    return 0
  fi

  echo "JARVIS: downloading self-hosted model $MODEL (first boot can take a while)"
  write_model_state "downloading_model" "Baixando o modelo configurado. A API continua disponível durante a preparação."
  while (( attempt <= attempts )); do
    if ollama pull "$MODEL"; then break; fi
    echo "JARVIS: model download attempt $attempt/$attempts failed"
    if (( attempt < attempts )); then sleep $((attempt * 5)); fi
    attempt=$((attempt + 1))
  done
  if (( attempt > attempts )); then
    write_model_state "pull_failed" "O download do modelo falhou após o limite de tentativas."
    echo "JARVIS ERROR: model $MODEL could not be downloaded; /health will remain not-ready"
    return 1
  fi

  write_model_state "verifying_model" "Download concluído; conferindo a instalação do modelo."
  while (( verify_wait < 30 )); do
    if ollama list | awk 'NR>1 {print $1}' | grep -Fqx -- "$MODEL"; then
      write_model_state "ready" "Modelo instalado e disponível para inferência."
      echo "JARVIS: model $MODEL is ready"
      setup_vision_model || true
      return 0
    fi
    sleep 2; verify_wait=$((verify_wait + 2))
  done
  write_model_state "model_verify_failed" "O download terminou, mas o modelo não apareceu na lista instalada."
  return 1
}

# API remains online to report truthful setup status even when the model pull fails.
setup_model &
MODEL_SETUP_PID=$!
python3 -m uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" &
API_PID=$!
wait "$API_PID"
