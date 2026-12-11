#!/usr/bin/env bash
# Wait until the compose service reports "healthy". Usage: wait-healthy.sh [timeout_s]
set -euo pipefail
timeout="${1:-60}"
for _ in $(seq "$timeout"); do
  id="$(docker compose ps -q app 2>/dev/null || true)"
  if [ -n "$id" ]; then
    state="$(docker inspect -f '{{.State.Health.Status}}' "$id" 2>/dev/null || echo starting)"
    if [ "$state" = "healthy" ]; then
      echo "app is healthy"
      exit 0
    fi
  fi
  sleep 1
done
echo "app did not become healthy within ${timeout}s" >&2
docker compose ps >&2
exit 1
