"""Tests that start the real server on a random port and call it over HTTP."""

import json
import os
import signal
import subprocess
import sys
import threading
import time
import unittest
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app"))

import server  # noqa: E402


def get(base, path):
    try:
        with urllib.request.urlopen(base + path, timeout=3) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


class EndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.httpd = server.make_server(port=0)  # port 0 = pick a free one
        cls.base = f"http://127.0.0.1:{cls.httpd.server_address[1]}"
        server._ready.set()
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def test_healthz_ok(self):
        status, body = get(self.base, "/healthz")
        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "ok")

    def test_greet_default_and_named(self):
        self.assertEqual(get(self.base, "/api/greet")[1]["message"], "Hello, world!")
        self.assertEqual(get(self.base, "/api/greet?name=Ada")[1]["message"], "Hello, Ada!")

    def test_greet_rejects_bad_input(self):
        self.assertEqual(get(self.base, "/api/greet?name=" + "x" * 65)[0], 400)

    def test_unknown_path_is_404(self):
        self.assertEqual(get(self.base, "/nope")[0], 404)

    def test_crash_endpoint_disabled_by_default(self):
        req = urllib.request.Request(self.base + "/admin/crash", method="POST")
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(req, timeout=3)
        self.assertEqual(ctx.exception.code, 404)

    def test_readyz_reports_draining(self):
        server._ready.clear()
        try:
            self.assertEqual(get(self.base, "/readyz")[0], 503)
        finally:
            server._ready.set()
        self.assertEqual(get(self.base, "/readyz")[0], 200)


class GracefulShutdownTest(unittest.TestCase):
    """Run the server as a real process and send it SIGTERM, like Docker does."""

    def test_sigterm_drains_then_exits_zero(self):
        port = "18089"
        env = dict(os.environ, PORT=port, DRAIN_SECONDS="1")
        proc = subprocess.Popen([sys.executable, os.path.join(ROOT, "app", "server.py")],
                                env=env, stdout=subprocess.DEVNULL)
        base = f"http://127.0.0.1:{port}"
        try:
            for _ in range(50):  # wait up to 5s for startup
                try:
                    if get(base, "/readyz")[0] == 200:
                        break
                except OSError:
                    time.sleep(0.1)
            proc.send_signal(signal.SIGTERM)
            time.sleep(0.3)
            # Still serving during the drain window, but no longer "ready"
            self.assertEqual(get(base, "/readyz")[0], 503)
            self.assertEqual(get(base, "/api/greet")[0], 200)
            self.assertEqual(proc.wait(timeout=5), 0)
        finally:
            if proc.poll() is None:
                proc.kill()


if __name__ == "__main__":
    unittest.main()
