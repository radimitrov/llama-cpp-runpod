"""Health check for a load-balancing endpoint (LLAMA_LOAD_BALANCER=true).

RunPod's load balancer polls PORT_HEALTH and reads 200 as ready, 204 as still
starting, and anything else as unhealthy. llama-server answers 503 while it
loads, so this answers on llama-server's behalf: 204 until its /health says ok,
then 200. Every probe is logged, so the worker log shows whether the load
balancer reaches the container at all.
"""

import os
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LLAMA_HEALTH = "http://127.0.0.1:3098/health"
PORT = int(os.getenv("PORT_HEALTH", "3099"))


def llama_ready(url=LLAMA_HEALTH):
    try:
        with urllib.request.urlopen(url, timeout=2) as response:
            return response.status == 200, response.status
    except urllib.error.HTTPError as e:
        return False, e.code
    except Exception as e:  # not listening yet
        return False, type(e).__name__


class Handler(BaseHTTPRequestHandler):
    def _answer(self, body):
        ready, upstream = llama_ready()
        status = 200 if ready else 204
        print(f"health.py: {self.command} {self.path} from {self.client_address[0]} -> {status} (llama-server {upstream})", flush=True)
        self.send_response(status)
        self.send_header("Content-Length", "2" if body and ready else "0")
        self.end_headers()
        if body and ready:
            self.wfile.write(b"ok")

    def do_GET(self):
        self._answer(True)

    def do_HEAD(self):
        self._answer(False)

    def log_message(self, *args):
        pass  # _answer logs one line per probe


if __name__ == "__main__":
    print(f"health.py: listening on 0.0.0.0:{PORT}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
