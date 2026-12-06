#!/usr/bin/env bash
# Launch the userspace Ollama server and ensure the model is present.
# Keep this terminal open while using the agent.  No sudo.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OLLAMA="$ROOT/tools_bin/ollama/bin/ollama"
MODEL="${OLLAMA_MODEL:-qwen2.5:14b}"

[ -x "$OLLAMA" ] || { echo "Ollama not installed. Run scripts/setup.sh"; exit 1; }

# Keep all model data inside the project so nothing litters $HOME.
export OLLAMA_MODELS="$ROOT/tools_bin/models"
mkdir -p "$OLLAMA_MODELS"

echo "==> starting ollama serve (OLLAMA_MODELS=$OLLAMA_MODELS)"
"$OLLAMA" serve &
SERVE_PID=$!
trap 'kill $SERVE_PID 2>/dev/null || true' EXIT

# wait for the API
for _ in $(seq 1 30); do
  curl -fsS http://127.0.0.1:11434/api/tags >/dev/null 2>&1 && break
  sleep 1
done

echo "==> pulling model $MODEL (first run only; 14b ~9 GB)"
"$OLLAMA" pull "$MODEL"

echo "==> ready. Model '$MODEL' is served at http://127.0.0.1:11434"
echo "    Leave this running; start the agent in another terminal."
wait $SERVE_PID
