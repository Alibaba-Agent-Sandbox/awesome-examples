"""Actual Qoder host callback with a deliberate rejection, not inference success."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import signal
import subprocess
import sys
import tempfile
import threading


class Gateway(BaseHTTPRequestHandler):
    def do_POST(self):
        self.server.calls.append((self.path, self.headers.get("Authorization"),
                                  self.rfile.read(int(self.headers.get("Content-Length", 0)))))
        self.send_response(503)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"error":"fixture_unavailable"}')

    def log_message(self, *args):
        pass


def main(bridge):
    server = ThreadingHTTPServer(("127.0.0.1", 0), Gateway)
    server.calls = []
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory() as directory:
            request = {"base_url": f"http://127.0.0.1:{server.server_port}",
                       "model_key": "temporary-fixture", "model": "performance", "text": "Reply OK",
                       "workspace": directory, "home": directory, "previous": None}
            process = subprocess.Popen(["node", bridge], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, text=True, start_new_session=True,
                env={"HOME": directory, "PATH": os.environ["PATH"], "LANG": "C.UTF-8"})
            try:
                stdout, stderr = process.communicate(json.dumps(request), timeout=45)
                assert process.returncode != 0, "unavailable exchange must fail"
                assert server.calls, "native CLI never reached host callback"
                assert all(call == ("/qoder-token", "Bearer temporary-fixture", b"{}")
                           for call in server.calls), server.calls
                assert "DAEMON_AUTH_CALLBACK_FAILED" in stdout + stderr, "missing native auth failure"
                print("qoder: native host callback and rejected exchange PASS; inference not tested")
            finally:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.communicate()
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main(sys.argv[1])
