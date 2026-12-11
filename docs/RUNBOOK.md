# Runbook: greet service

## The one alert I'd set

**Alert: health check failing, or the service is restarting repeatedly**

- *Condition:* `/healthz` failing for 2+ minutes from an outside probe, **or** more than 3 restarts in 10 minutes.
  (On Kubernetes: `increase(kube_pod_container_status_restarts_total{container="app"}[10m]) > 3`.)
- *Why this one:* it is the alert that tells you users are affected. Auto-restart hides a single crash,
  which is what we want, but it also hides a crash loop. Restarts are cheap to count and they rarely
  fire for no reason. CPU or memory alerts on their own would page someone for things users never notice.
- *What I'd add next with real traffic:* 5xx rate and p99 latency on `/api/greet` (SLO-based burn-rate alerts).

## When it fires

1. **Is it up right now?** `make health` (Compose) or `kubectl get pods -l app=greet`.
2. **Why did it restart?**
   - Compose: `docker compose logs --tail=100 app` and
     `docker inspect -f '{{.State.ExitCode}} OOMKilled={{.State.OOMKilled}}' $(docker compose ps -q app)`
   - Kubernetes: `kubectl describe pod <pod>` (look at *Last State* and *Reason*, e.g. `OOMKilled`), then
     `kubectl logs <pod> --previous`
3. **Common causes**
   - `OOMKilled`: raise `mem_limit` or the pod memory limit, then find the leak.
   - Exit code 1 right at startup: bad config or env var. The first log line shows the version and port.
   - Healthy but slow: the health check passes but users aren't served. Check latency (next alert to add).
4. **Did a deploy just happen?** Roll back first and investigate after:
   - Kubernetes: `kubectl rollout undo deploy/greet`
   - Compose: `APP_VERSION=<previous> docker compose up -d`
5. **Write it down.** Note what you saw and what fixed it, here or in the incident channel.
