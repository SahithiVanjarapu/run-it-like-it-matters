#!/usr/bin/env bash
# Stretch: update v1 -> v2 while traffic flows, then report failed requests.
# The load generator runs inside the cluster and calls the Service, so it goes
# through normal endpoint routing (port-forward would pin a single pod).
set -euo pipefail
cd "$(dirname "$0")/.."

NEW="${1:-v2}"
docker build -t "greet:${NEW}" .
kind load docker-image "greet:${NEW}" --name greet

kubectl delete pod loadgen --ignore-not-found --wait=true
kubectl run loadgen --image=greet:v1 --image-pull-policy=IfNotPresent --restart=Never \
  --command -- python -c '
import time, urllib.request, collections
ok = fail = 0; versions = collections.Counter(); end = time.time() + 60
while time.time() < end:
    try:
        with urllib.request.urlopen("http://greet/api/greet", timeout=2) as r:
            body = r.read().decode(); ok += 1
            versions["v2" if "\"v2\"" in body else "v1"] += 1
    except Exception as e:
        fail += 1; print("FAIL", repr(e), flush=True)
    time.sleep(0.02)
print(f"RESULT ok={ok} failed={fail} versions={dict(versions)}", flush=True)
'
kubectl wait --for=condition=Ready pod/loadgen --timeout=60s
sleep 5   # baseline traffic before the update

echo "==> rolling out ${NEW} under load"
kubectl set image deploy/greet app="greet:${NEW}"
kubectl set env deploy/greet APP_VERSION="${NEW}"
kubectl rollout status deploy/greet --timeout=180s

echo "==> waiting for the load generator to finish"
kubectl wait --for=jsonpath='{.status.phase}'=Succeeded pod/loadgen --timeout=120s
kubectl logs loadgen | tail -5
kubectl logs loadgen | grep -q "failed=0 " && echo "PASS: zero failed requests during the rollout"
