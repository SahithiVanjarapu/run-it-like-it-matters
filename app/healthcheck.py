"""Container health probe. The slim image has no curl, so we use Python.

Exit 0 if GET /healthz returns 200 within 2 seconds, else exit 1.
"""

import os
import sys
import urllib.request

port = os.environ.get("PORT", "8080")
try:
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/healthz", timeout=2) as r:
        sys.exit(0 if r.status == 200 else 1)
except Exception:
    sys.exit(1)
