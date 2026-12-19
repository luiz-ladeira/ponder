#!/usr/bin/env bash
# Ponder — start the backend and the frontend with one command.
#
#   ./start.sh              # backend on 8010, frontend on 5173
#   PORT=8011 ./start.sh    # override the backend port
#   ./start.sh --no-open    # do not print the browser hint
#
# Ctrl-C stops both. The backend port must match the Vite proxy target in
# frontend/vite.config.ts (8010 by default) or the UI cannot reach the API.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

# Sharing with the platform (project level "platform") is on. QL-1 had switched it off;
# set PONDER_ENABLE_SHARING=0 to switch it off again. Making anything public stays
# an administrator-only act.
export PONDER_ENABLE_SHARING="${PONDER_ENABLE_SHARING:-1}"

# The key that protects stored provider keys. Pinned to the development key file so it does
# not depend on whether PONDER_DATA_DIR is set: otherwise data/secret.key (older) wins when
# the data directory is the default, and keys saved under the other become unreadable.
# Set PONDER_KEK or PONDER_KEK_FILE yourself to override.
if [ -z "${PONDER_KEK:-}" ] && [ -z "${PONDER_KEK_FILE:-}" ] && [ -f "$HOME/.config/ponder/kek" ]; then
  export PONDER_KEK_FILE="$HOME/.config/ponder/kek"
fi

PORT="${PORT:-8010}"
VITE_PORT="${VITE_PORT:-5173}"
VENV="${VENV:-$ROOT/.venv}"

say() { printf '\033[1;34m[ponder]\033[0m %s\n' "$1"; }
die() { printf '\033[1;31m[ponder]\033[0m %s\n' "$1" >&2; exit 1; }

# ── preflight ────────────────────────────────────────────────────────────────
[ -x "$VENV/bin/python" ] || die "No virtualenv at $VENV. Create one with:
    uv venv --python 3.12 .venv && source .venv/bin/activate && uv pip install -e '.[dev]'"

"$VENV/bin/python" - <<'PY' >/dev/null 2>&1 || die "The venv is missing dependencies. Run: source .venv/bin/activate && uv pip install -e '.[dev]'"
import fastapi, uvicorn  # noqa: F401
PY

[ -d frontend/node_modules ] || { say "Installing frontend dependencies…"; (cd frontend && npm install); }

# Warn when the proxy target and the backend port disagree — the classic
# "UI loads but every request 500s" failure.
PROXY_PORT="$(grep -oE '127\.0\.0\.1:[0-9]+' frontend/vite.config.ts | head -1 | cut -d: -f2 || true)"
if [ -n "$PROXY_PORT" ] && [ "$PROXY_PORT" != "$PORT" ]; then
  say "WARNING: vite proxies /api to port $PROXY_PORT but the backend is starting on $PORT."
fi

[ -f .env ] || say "WARNING: no .env found — the backend needs an LLM API key to assess anything."

# ── run both, stop both ──────────────────────────────────────────────────────
PIDS=()
cleanup() {
  trap - INT TERM EXIT
  say "Stopping…"
  for pid in "${PIDS[@]:-}"; do
    [ -n "${pid:-}" ] && kill "$pid" 2>/dev/null || true
  done
  wait 2>/dev/null || true
}
trap cleanup INT TERM EXIT

say "Backend  → http://127.0.0.1:$PORT"
"$VENV/bin/python" -m uvicorn backend.api.app:app --reload --port "$PORT" &
PIDS+=($!)

# Wait for the API to answer before starting Vite, so the first page load does
# not hit the frontend's reload-on-failure path.
say "Waiting for the API…"
for _ in $(seq 1 60); do
  if curl -fsS "http://127.0.0.1:$PORT/health" >/dev/null 2>&1; then
    say "API is up."
    break
  fi
  if ! kill -0 "${PIDS[0]}" 2>/dev/null; then die "Backend exited during startup (see the log above)."; fi
  sleep 1
done

say "Frontend → http://localhost:$VITE_PORT"
(cd frontend && npm run dev -- --port "$VITE_PORT" --strictPort) &
PIDS+=($!)

say "Ready. Open http://localhost:$VITE_PORT — Ctrl-C stops both."
wait
