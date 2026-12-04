"""Stdio JSON-RPC MCP-style server exposing the same Retail GraphRAG tools."""

import json
import sys

from app import harness as H
from app.engine import Engine


def response(request_id, result=None, error=None):
    payload = {"jsonrpc": "2.0", "id": request_id}
    if error is None:
        payload["result"] = result
    else:
        payload["error"] = {"code": -32000, "message": error}
    return payload


def serve():
    engine = Engine(regenerate=False)
    for raw in sys.stdin:
        try:
            request = json.loads(raw)
            method = request.get("method")
            params = request.get("params") or {}
            request_id = request.get("id")
            if method == "initialize":
                result = {"protocolVersion": "2024-11-05", "serverInfo": {"name": "retail-graphrag", "version": "0.1.0"}, "capabilities": {"tools": {}}}
            elif method == "tools/list":
                result = {"tools": engine.tools.list_tools()}
            elif method == "tools/call":
                name = params.get("name")
                arguments = params.get("arguments") or {}
                engine.run = H.Run("MCP")
                result = engine.tools.call(name, arguments, engine.run)
            else:
                print(json.dumps(response(request_id, error=f"unknown method: {method}")), flush=True)
                continue
            print(json.dumps(response(request_id, result=result)), flush=True)
        except Exception as exc:
            print(json.dumps(response(None, error=f"{type(exc).__name__}: {exc}")), flush=True)


if __name__ == "__main__":
    serve()
