#!/usr/bin/env bash
# Prove the service comes back by itself: crash it, then watch it recover.
set -euo pipefail
cd "$(dirname "$0")/.."

echo "==> starting with the crash endpoint enabled"
ENABLE_CRASH_ENDPOINT=1 docker compose up -d --build
scripts/wait-healthy.sh 60

id="$(docker compose ps -q app)"
before="$(docker inspect -f '{{.RestartCount}}' "$id")"
echo "==> restart count before: $before. Crashing the process (exit 1)..."
curl -fsS -X POST http://127.0.0.1:8080/admin/crash || true
echo

sleep 3
scripts/wait-healthy.sh 60
after="$(docker inspect -f '{{.RestartCount}}' "$id")"
echo "==> restart count after: $after"
curl -fsS http://127.0.0.1:8080/healthz && echo

if [ "$after" -gt "$before" ]; then
  echo "PASS: Docker restarted the container and it is healthy again"
else
  echo "FAIL: restart count did not go up" >&2
  exit 1
fi

echo "==> putting it back with the crash endpoint off"
docker compose up -d
scripts/wait-healthy.sh 60
