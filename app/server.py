"""A tiny HTTP service, built to be easy to run and hard to break.

Standard library only: no dependencies to install, nothing to go stale.

Endpoints
  GET /healthz        liveness  - the process is up and serving
  GET /readyz         readiness - safe to send traffic (503 while draining)
  GET /api/greet      the "real" endpoint: ?name=X -> JSON greeting
  POST /admin/crash   exits the process (only if ENABLE_CRASH_ENDPOINT=1),
                      used to prove the container comes back by itself
"""

import json
import logging
import os
import signal
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

VERSION = os.environ.get("APP_VERSION", "dev")
PORT = int(os.environ.get("PORT", "8080"))
# How long to keep serving after SIGTERM so load balancers notice /readyz=503
DRAIN_SECONDS = float(os.environ.get("DRAIN_SECONDS", "5"))
CRASH_ENABLED = os.environ.get("ENABLE_CRASH_ENDPOINT") == "1"
MAX_NAME_LEN = 64

logging.basicConfig(
    level=os.environ.get("LOG_LEVEL", "INFO"),
    format='{"ts":"%(asctime)s","level":"%(levelname)s","msg":%(message)s}',
    stream=sys.stdout,
)
log = logging.getLogger("app")

STARTED_AT = time.time()
_ready = threading.Event()


class Handler(BaseHTTPRequestHandler):
    server_version = "greet"
    sys_version = ""
    protocol_version = "HTTP/1.1"

    def _send(self, status, body):
        payload = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        url = urlparse(self.path)
        if url.path == "/healthz":
            self._send(200, {"status": "ok", "version": VERSION,
                             "uptime_s": round(time.time() - STARTED_AT, 1)})
        elif url.path == "/readyz":
            if _ready.is_set():
                self._send(200, {"status": "ready"})
            else:
                self._send(503, {"status": "draining"})
        elif url.path == "/api/greet":
            name = parse_qs(url.query).get("name", ["world"])[0].strip()
            if not name or len(name) > MAX_NAME_LEN:
                self._send(400, {"error": f"name must be 1-{MAX_NAME_LEN} characters"})
                return
            self._send(200, {"message": f"Hello, {name}!", "version": VERSION,
                             "host": socket.gethostname()})
        else:
            self._send(404, {"error": "not found"})

    def do_POST(self):
        if urlparse(self.path).path == "/admin/crash" and CRASH_ENABLED:
            self._send(202, {"status": "crashing"})
            log.warning(json.dumps("crash requested via /admin/crash"))
            self.wfile.flush()
            os._exit(1)  # simulate a hard crash: no cleanup, non-zero exit
        self._send(404, {"error": "not found"})

    def log_message(self, fmt, *args):  # structured access log
        log.info(json.dumps({"client": self.client_address[0],
                             "request": self.requestline,
                             "status": args[1] if len(args) > 1 else None}))


def make_server(port=PORT):
    httpd = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    httpd.daemon_threads = False  # let in-flight requests finish on shutdown
    return httpd


def main():
    httpd = make_server()

    def on_sigterm(signum, _frame):
        # 1) fail readiness so traffic stops arriving, 2) keep serving while
        # it drains, 3) stop accepting and let in-flight requests finish.
        log.info(json.dumps(f"signal {signum}: draining for {DRAIN_SECONDS}s"))
        _ready.clear()

        def stop():
            time.sleep(DRAIN_SECONDS)
            httpd.shutdown()

        threading.Thread(target=stop, daemon=True).start()

    signal.signal(signal.SIGTERM, on_sigterm)
    signal.signal(signal.SIGINT, on_sigterm)

    _ready.set()
    log.info(json.dumps(f"listening on :{PORT} version={VERSION}"))
    httpd.serve_forever()
    httpd.server_close()
    log.info(json.dumps("stopped cleanly"))


if __name__ == "__main__":
    main()
