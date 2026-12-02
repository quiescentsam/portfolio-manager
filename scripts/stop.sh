#!/usr/bin/env bash
# Stop the app that scripts/start.sh started: the backend and the frontend dev server.
# Run from anywhere: ./scripts/stop.sh

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUN_DIR="$ROOT/.run"

# Stop one process and the children it started, then wait up to 10 seconds for it to exit.
stop_one() {
  local name="$1" pid="$2"
  if ! kill -0 "$pid" 2>/dev/null; then
    echo "$name is not running."
    return 0
  fi
  pkill -TERM -P "$pid" 2>/dev/null || true
  kill -TERM "$pid" 2>/dev/null || true
  for _ in $(seq 1 20); do
    if ! kill -0 "$pid" 2>/dev/null; then
      echo "Stopped $name."
      return 0
    fi
    sleep 0.5
  done
  pkill -KILL -P "$pid" 2>/dev/null || true
  kill -KILL "$pid" 2>/dev/null || true
  echo "Stopped $name (it had to be forced)."
}

stopped_any=0
# Frontend first, so it does not restart anything while the backend is going down.
for name in frontend backend; do
  pid_file="$RUN_DIR/$name.pid"
  if [[ -f "$pid_file" ]]; then
    pid="$(cat "$pid_file")"
    stop_one "$name" "$pid"
    rm -f "$pid_file"
    stopped_any=1
  fi
done

if [[ "$stopped_any" -eq 0 ]]; then
  echo "The app is not running (no record from scripts/start.sh)."
fi
