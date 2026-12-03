"""Serve the Pickup Desk dashboard and JSON API on 127.0.0.1."""
import argparse
import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, ROOT)

from app.desk import Desk  # noqa: E402


def make_handler(desk):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, code, body, kind="application/json"):
            if isinstance(body, bytes):
                data = body
            elif isinstance(body, str):
                data = body.encode("utf-8")
            else:
                data = json.dumps(body).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", kind + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            url = urlparse(self.path)
            if url.path == "/":
                with open(os.path.join(ROOT, "web", "index.html"), encoding="utf-8") as f:
                    self._send(200, f.read(), "text/html")
            elif url.path == "/api/state":
                try:
                    since = int(parse_qs(url.query).get("since", ["0"])[0])
                except ValueError:
                    return self._send(400, {"error": "since must be an integer"})
                self._send(200, desk.state(since))
            else:
                self._send(404, {"error": "not found"})

        def do_POST(self):
            if urlparse(self.path).path != "/api/control":
                return self._send(404, {"error": "not found"})
            try:
                raw = self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}"
                desk.control(json.loads(raw))
            except (ValueError, TypeError, json.JSONDecodeError) as e:
                return self._send(400, {"error": str(e)})
            self._send(200, {"ok": True})

        def log_message(self, *args):
            pass

    return Handler


def make_server(desk, port=8000):
    return ThreadingHTTPServer(("127.0.0.1", port), make_handler(desk))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--tick", type=float, default=0.8, help="seconds between tickets")
    parser.add_argument("--seed", type=int, default=11)
    args = parser.parse_args()
    desk = Desk(seed=args.seed, tick=args.tick)
    threading.Thread(target=desk.run, daemon=True).start()
    server = make_server(desk, args.port)
    print(f"Pickup Desk is live at http://localhost:{server.server_address[1]}   (press Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        desk.stop = True


if __name__ == "__main__":
    main()
