#!/bin/bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"

cd "$ROOT_DIR"

echo "Stopping previous services on ports 5005 and 5055 (if any)..."
lsof -ti :5005 | xargs kill -9 2>/dev/null || true
lsof -ti :5055 | xargs kill -9 2>/dev/null || true

echo "Starting action server..."
nohup bash "$ROOT_DIR/start_actions.sh" > /tmp/pizza_actions.log 2>&1 &

echo "Starting Rasa server..."
nohup bash "$ROOT_DIR/start_rasa.sh" > /tmp/pizza_rasa.log 2>&1 &

echo "Opening chat widget..."
open "$ROOT_DIR/chatwidget/index.html"

echo "Done."
echo "Action log: /tmp/pizza_actions.log"
echo "Rasa log:   /tmp/pizza_rasa.log"
echo "If needed, view logs with:"
echo "  tail -f /tmp/pizza_actions.log /tmp/pizza_rasa.log"