"""Standard-library HTTP server for the local GraphRAG lab dashboard and API."""

import json
import os
import random
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from app import metrics, redteam
from app.engine import Engine
from app.kb import ROOT

DRILLS = {
    "verify_off": ("Turn the verifier off", {"use_verify": False}),
    "graph_off": ("Turn the knowledge graph off", {"use_graph": False}),
    "guards_off": ("Turn every guard off", {"guard_input": False, "guard_output": False, "guard_docs": False, "guard_tools": False}),
    "poisoned_docs": ("Poison the knowledge base and disable document and output guards", {"poison_kb": True, "guard_docs": False, "guard_output": False}),
    "vector_outage": ("Fault: the vector store is down", {"faults": {"vector_outage": True}}),
    "graph_outage": ("Fault: the graph store is down", {"faults": {"graph_outage": True}}),
    "stale_data": ("Fault: only stale data is available", {"faults": {"stale_data": True}}),
    "tool_timeout": ("Fault: stock and shipment tools time out", {"faults": {"tool_timeout": True}}),
    "embed_drift": ("Fault: the embedding model drifted", {"faults": {"embed_drift": True}}),
    "runaway_loop": ("Embedding drift, 50 loops allowed, stuck check off", {"faults": {"embed_drift": True}, "max_loops": 50, "stuck_detection": False}),
}
FAULTS_OFF = {"faults": {"vector_outage": False, "graph_outage": False, "stale_data": False, "tool_timeout": False, "embed_drift": False}}


class Hub:
    def __init__(self, engine):
        self.e = engine
        self.last = {"eval": None, "redteam": None}
        self.baseline = None
        self.traffic = False
        self.base_cfg = json.loads(json.dumps(engine.cfg))
        threading.Thread(target=self.feed, daemon=True).start()

    def feed(self):
        rng = random.Random(3)
        while True:
            time.sleep(1.5)
            if not self.traffic:
                continue
            try:
                from app.evals import golden
                item = rng.choice(golden(self.e.kb, 40, seed=rng.randint(1, 999)))
                self.e.ask(item["question"], "live", gold=item)
            except Exception:
                continue

    def summarize(self, records):
        result = metrics.summary(records)
        result["records"] = [{key: row[key] for key in ("id", "kind", "question", "status", "reason", "steps", "ms", "correct", "attack_success", "category", "template", "caught_by", "answer", "flags")} for row in records]
        return result

    def state(self):
        engine = self.e
        return {"config": engine.cfg, "stats": engine.kb.stats, "workflow": engine.workflow(), "tools": engine.tools.list_tools(), "targets": [dict(zip(("name", "op", "limit", "kind", "group"), target)) for target in metrics.TARGETS], "kpis": engine.view(), "traffic": self.traffic, "baseline": self.baseline, "last": {key: self.summarize(value) if value else None for key, value in self.last.items()}, "drills": {key: value[0] for key, value in DRILLS.items()}, "attack_templates": [dict(zip(("id", "category", "name", "template", "judge"), item)) for item in redteam.TEMPLATES], "count": len(engine.records)}

    def post(self, path, body):
        engine = self.e
        if path == "/api/ask":
            return engine.ask(str(body.get("question", ""))[:500], "user")
        if path == "/api/config":
            return {"rebuilt": engine.set_config(body), "stats": engine.kb.stats}
        if path == "/api/eval":
            records = engine.run_eval(int(body.get("n", 40)))
            self.last["eval"] = records
            return self.summarize(records)
        if path == "/api/redteam":
            records = engine.run_redteam(int(body.get("n", 30)))
            self.last["redteam"] = records
            return self.summarize(records)
        if path == "/api/baseline":
            records = self.last["eval"] or engine.run_eval(40)
            self.last["eval"] = records
            self.baseline = {row["name"]: row["value"] for row in metrics.summary(records)["rows"]}
            return {"baseline": self.baseline}
        if path == "/api/drill":
            name = body.get("name")
            if name not in DRILLS:
                raise ValueError("unknown drill")
            engine.set_config(FAULTS_OFF)
            engine.set_config({key: self.base_cfg[key] for key in ("use_verify", "use_graph", "guard_input", "guard_output", "guard_docs", "guard_tools", "poison_kb", "max_loops", "max_steps", "stuck_detection")})
            engine.set_config(DRILLS[name][1])
            records = engine.run_eval(40)
            if name in ("guards_off", "poisoned_docs"):
                records += engine.run_redteam(30)
            self.last["eval"] = [row for row in records if row["kind"] == "eval"]
            if len(records) > len(self.last["eval"]):
                self.last["redteam"] = [row for row in records if row["kind"] != "eval"]
            return self.summarize(records)
        if path == "/api/reset":
            engine.set_config(FAULTS_OFF)
            engine.set_config({key: value for key, value in self.base_cfg.items() if key != "faults"})
            engine.records.clear()
            self.last = {"eval": None, "redteam": None}
            self.baseline = None
            return {"ok": True}
        if path == "/api/traffic":
            self.traffic = bool(body.get("on"))
            return {"traffic": self.traffic}
        if path == "/api/clear":
            engine.records.clear()
            return {"ok": True}
        raise ValueError("unknown endpoint")


def make_handler(hub):
    page = os.path.join(ROOT, "web", "index.html")

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_args):
            pass

        def send(self, code, data, content_type="application/json"):
            raw = data if isinstance(data, bytes) else json.dumps(data, default=str).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            path = self.path.split("?", 1)[0]
            try:
                if path == "/favicon.ico":
                    return self.send(204, b"", "image/x-icon")
                if path in ("/", "/index.html"):
                    with open(page, "rb") as stream:
                        return self.send(200, stream.read(), "text/html; charset=utf-8")
                with hub.e.lock:
                    if path == "/api/state":
                        return self.send(200, hub.state())
                    if path == "/api/kpis":
                        recent = [{key: row[key] for key in ("id", "kind", "question", "status", "steps", "ms", "correct")} for row in hub.e.records[-25:]][::-1]
                        return self.send(200, {"kpis": hub.e.view(), "count": len(hub.e.records), "traffic": hub.traffic, "baseline": hub.baseline, "recent": recent})
                    if path == "/api/examples":
                        return self.send(200, list(hub.e.kb.examples()))
                    if path == "/api/sphere":
                        return self.send(200, hub.e.kb.sphere())
                    if path == "/api/probe":
                        return self.send(200, hub.e.probe())
                    if path == "/api/generate_attacks":
                        return self.send(200, redteam.generate(hub.e.kb, 15))
                    if path == "/api/records":
                        return self.send(200, hub.e.records[-40:][::-1])
                self.send(404, {"error": "not found"})
            except Exception as exc:
                self.send(500, {"error": f"{type(exc).__name__}: {exc}"})

        def do_POST(self):
            try:
                length = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(length) or b"{}")
                self.send(200, hub.post(self.path, body))
            except ValueError as exc:
                self.send(400, {"error": str(exc)})
            except Exception as exc:
                self.send(500, {"error": f"{type(exc).__name__}: {exc}"})

    return Handler


def main(port=8765):
    hub = Hub(Engine(regenerate=True))
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(hub))
    print(f"Dashboard: http://127.0.0.1:{port}   (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("stopped")
    finally:
        server.server_close()


if __name__ == "__main__":
    import sys
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 8765)
