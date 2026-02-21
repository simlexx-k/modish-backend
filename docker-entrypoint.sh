#!/usr/bin/env bash
set -euo pipefail

# Resolve project root to support both:
# 1) backend mounted at /app (expected)
# 2) repo root mounted at /app (app code at /app/backend/app)
if [[ -d "/app/app" ]]; then
  APP_ROOT="/app"
elif [[ -d "/app/backend/app" ]]; then
  APP_ROOT="/app/backend"
else
  echo "Could not find application package directory."
  echo "Expected one of: /app/app or /app/backend/app"
  ls -la /app || true
  exit 1
fi

export PYTHONPATH="${APP_ROOT}:${PYTHONPATH:-}"
cd "${APP_ROOT}"

# Start Cloudflare tunnel if token available
if [[ -n "${CLOUDFLARE_TUNNEL_TOKEN:-}" ]]; then
  echo "Starting cloudflared tunnel"
  cloudflared tunnel --no-autoupdate run --token "${CLOUDFLARE_TUNNEL_TOKEN}" &
fi

# Allow optional delay for dependent services
STARTUP_DELAY="${APP_STARTUP_DELAY:-0}"
if [[ "$STARTUP_DELAY" -gt 0 ]]; then
  echo "Delaying application start for ${STARTUP_DELAY}s"
  sleep "$STARTUP_DELAY"
fi

exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8005}"
