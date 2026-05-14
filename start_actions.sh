#!/bin/bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
RASA_BIN="/opt/anaconda3/envs/rasa-pizza/bin/rasa"

cd "$ROOT_DIR"
echo "Starting action server on port 5055"
exec "$RASA_BIN" run actions --port 5055
