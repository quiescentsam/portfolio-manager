#!/usr/bin/env bash
# Start the app for development: the backend on http://127.0.0.1:8000 and the frontend on
# http://localhost:5173 (it proxies API calls to the backend). Ctrl-C stops both.
#
# Run from anywhere: ./scripts/start.sh
# Needs the one-time setup from the Makefile: make install

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND="$ROOT/backend"
FRONTEND="$ROOT/frontend"
API_URL="http://127.0.0.1:8000/health"
UI_URL="http://localhost:5173"
RUN_DIR="$ROOT/.run"  # process IDs for stop.sh; not committed

if [[ ! -x "$BACKEND/.venv/bin/python" ]]; then
  echo "Backend is not set up. Run: make install" >&2
  exit 1
fi
if [[ ! -d "$FRONTEND/node_modules" ]]; then
  echo "Frontend is not set up. Run: make install" >&2
  exit 1
fi

BACKEND_PID=""
FRONTEND_PID=""

# Stop a process and the children it started (the Vite dev server runs under npm).
stop_tree() {
  local pid="$1"
  [[ -z "$pid" ]] && return 0
  pkill -P "$pid" 2>/dev/null || true
  kill "$pid" 2>/dev/null || true
}

cleanup() {
  trap - INT TERM EXIT
  echo
  echo "Stopping the app..."
  stop_tree "$FRONTEND_PID"
  stop_tree "$BACKEND_PID"
  rm -f "$RUN_DIR/backend.pid" "$RUN_DIR/frontend.pid"
  wait 2>/dev/null || true
}
trap cleanup INT TERM EXIT

mkdir -p "$RUN_DIR"
echo "Starting the backend..."
(cd "$BACKEND" && exec .venv/bin/python -m app) &
BACKEND_PID=$!
echo "$BACKEND_PID" > "$RUN_DIR/backend.pid"

# Wait up to 30 seconds for the backend to answer before starting the UI.
for _ in $(seq 1 60); do
  if curl -fs -o /dev/null "$API_URL"; then
    break
  fi
  if ! kill -0 "$BACKEND_PID" 2>/dev/null; then
    echo "The backend stopped during startup. See the messages above." >&2
    exit 1
  fi
  sleep 0.5
done
if ! curl -fs -o /dev/null "$API_URL"; then
  echo "The backend did not answer at $API_URL within 30 seconds." >&2
  exit 1
fi

echo "Starting the frontend..."
(cd "$FRONTEND" && exec npm run dev) &
FRONTEND_PID=$!
echo "$FRONTEND_PID" > "$RUN_DIR/frontend.pid"

echo
echo "App is running:"
echo "  Open:    $UI_URL"
echo "  API:     http://127.0.0.1:8000"
echo "Press Ctrl-C to stop."
echo

# Stay up while both processes run. If either one stops, the cleanup above stops the other.
while kill -0 "$BACKEND_PID" 2>/dev/null && kill -0 "$FRONTEND_PID" 2>/dev/null; do
  sleep 1
done
echo "One of the processes stopped."
