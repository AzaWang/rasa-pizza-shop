#!/bin/bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
RASA_BIN="/opt/anaconda3/envs/rasa-pizza/bin/rasa"

cd "$ROOT_DIR"

MODEL_PATH="${1:-}"
if [ -z "$MODEL_PATH" ]; then
  MODEL_PATH="$(ls -t models/*.tar.gz 2>/dev/null | head -1 || true)"
fi

if [ -z "$MODEL_PATH" ]; then
  echo "No model found in models/. Please run training first."
  exit 1
fi

echo "Starting Rasa server with model: $MODEL_PATH"
exec "$RASA_BIN" run \
  -m "$MODEL_PATH" \
  --enable-api \
  --cors "*" \
  --endpoints endpoints.yml \
  --credentials credentials.yml \
  --port 5005
