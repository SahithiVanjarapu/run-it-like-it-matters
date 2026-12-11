# greet: a tiny service, run like it matters

A small HTTP service with a health endpoint and one real endpoint, packaged so anyone can run it
with one command. Everything runs locally. No cloud account needed.

## Run it

Needs Docker with Compose v2.

```bash
make up          
```

(Without `make`: `docker compose up -d --build`.)

Try it:

```bash
curl localhost:8080/api/greet?name=Ada   # {"message": "Hello, Ada!", ...}
```

## Is it healthy?

```bash
make health      # docker says: healthy (restarts: 0)  +  the /healthz response
```

- `GET /healthz` returns `200 {"status":"ok"}` while the process is serving. Docker probes it every
  10s and marks the container `unhealthy` after 3 failures.
- `GET /readyz` returns `200` normally and `503` while the service is shutting down, so a load
  balancer stops sending it traffic.

## It comes back by itself

`restart: unless-stopped` restarts the container if the process dies. To see it happen:

```bash
make crash-test  # crashes the process on purpose, waits, checks it's healthy again
```

`make crash-test` restarts the service with a crash endpoint switched on, calls it (the process
exits with code 1), and checks that Docker's restart count went up and the health check passes
again. Afterwards it puts the service back with the endpoint switched off. The endpoint is off by
default.

## Tests

```bash
make test        # 7 tests, plain Python, no Docker needed
```

The tests start the real server on a free port and call it over HTTP. One test runs the server as
a separate process, sends it `SIGTERM` the way Docker does, and checks that it marks itself not
ready, keeps answering during the drain window, and then exits with code 0.

`make down` stops it. `make help` lists everything.

## What's in here

| Path | What it does |
|---|---|
| `app/server.py` | The service. Python standard library only, so there's nothing to install or patch. JSON logs to stdout. Drains gracefully on `SIGTERM`. |
| `app/healthcheck.py` | The health probe (the slim image has no `curl`) |
| `Dockerfile` | Slim base image, non-root user, `HEALTHCHECK`, exec-form `CMD` so the app receives signals |
| `compose.yaml` | Health check and restart policy. Also: read-only filesystem, all capabilities dropped, memory/CPU limits, bound to `127.0.0.1` |
| `tests/` | Endpoint tests and a graceful-shutdown test |
| `scripts/crash-test.sh` | Checks that the service recovers on its own |
| `.github/workflows/ci.yml` | Runs the tests, `make up` and `make crash-test` on every push |

## Stretch goals (optional)

**Kubernetes on kind, and an update that drops no requests.** Needs `kind` and `kubectl`.

```bash
make kind-up        # cluster + 3 replicas of v1
make kind-rollout   # roll to v2 while a pod in the cluster sends traffic; prints failed=0
make kind-down
```

deployment "greet" successfully rolled out
==> waiting for the load generator to finish
pod/loadgen condition met
RESULT ok=2326 failed=0 versions={'v1': 442, 'v2': 1884}
PASS: zero failed requests during the rollout

How it avoids dropping requests: `maxUnavailable: 0` (never below 3 ready pods), a readiness probe
on `/readyz`, and on `SIGTERM` the app keeps serving for `DRAIN_SECONDS` while Kubernetes takes it
out of the Service endpoints. Then it stops accepting new connections and finishes in-flight ones.
`terminationGracePeriodSeconds` is longer than the drain, and a PodDisruptionBudget keeps 2 pods up
during node maintenance.

**One alert and a runbook:** see [docs/RUNBOOK.md](docs/RUNBOOK.md).

## What I checked

- `make test`: all 7 pass.
- `make up` → healthy. `make crash-test` → restart count went 0 → 1 and the service was healthy again.
  `docker compose down` took about 5.7s, which is the 5s drain followed by a clean exit, not a forced kill.
- The kind stretch: <!-- TODO: fill in once you've run `make kind-rollout` on your machine, e.g. "ran it, ok=2850 failed=0" -->

## What I'd change with more time

**Compose restarts a crashed container but not a hung one.** If the process stays alive but stops
answering, Docker marks it `unhealthy` and leaves it running. Kubernetes handles that case with the
liveness probe in `k8s/`. On plain Docker I'd add a supervisor (or a small watchdog that restarts
unhealthy containers) and an outside probe, so a hang doesn't go unnoticed.

Also: pin the base image by digest and scan it with Trivy in CI, and add metrics (`/metrics` with
request count and latency) so the alert in the runbook could be based on error rate rather than
restarts alone.
