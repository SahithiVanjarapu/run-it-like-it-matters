#!/usr/bin/env bash
# Stretch: run the service on a local kind cluster. Needs: docker, kind, kubectl.
set -euo pipefail
cd "$(dirname "$0")/.."

kind get clusters | grep -qx greet || kind create cluster --name greet --wait 60s

docker build -t greet:v1 .
kind load docker-image greet:v1 --name greet

kubectl apply -f k8s/deployment.yaml
kubectl rollout status deploy/greet --timeout=120s
kubectl get pods -l app=greet -o wide
echo "Try it: kubectl port-forward svc/greet 8081:80  then  curl localhost:8081/healthz"
