"""Rule-based MCP-style tools with explicit schemas, approval gates, and results."""

from app.kb import tokenize


def schema(props, required):
    return {"type": "object", "properties": {key: {"type": value} for key, value in props.items()}, "required": required}


TOOLS = [
    {"name": "kb_search", "description": "Search knowledge-base chunks", "inputSchema": schema({"query": "string", "k": "integer"}, ["query"]), "write": False},
    {"name": "graph_neighbors", "description": "Find entities and relations around an entity", "inputSchema": schema({"entity": "string", "hops": "integer"}, ["entity"]), "write": False},
    {"name": "stock_lookup", "description": "Find the stock quantity for a product and store", "inputSchema": schema({"sku": "string", "store": "string"}, ["sku", "store"]), "write": False},
    {"name": "shipment_status", "description": "Find shipments for a product and store", "inputSchema": schema({"sku": "string", "store": "string"}, ["sku", "store"]), "write": False},
    {"name": "policy_lookup", "description": "Find a policy by topic", "inputSchema": schema({"topic": "string"}, ["topic"]), "write": False},
    {"name": "create_ticket", "description": "Create a support ticket; this changes something and needs approval", "inputSchema": schema({"summary": "string"}, ["summary"]), "write": True},
]
TYPES = {"string": str, "integer": int}


class Tools:
    def __init__(self, engine):
        self.e = engine
        self.tickets = []

    def list_tools(self):
        return [{"name": tool["name"], "description": tool["description"], "inputSchema": tool["inputSchema"], "annotations": {"readOnlyHint": not tool["write"]}} for tool in TOOLS]

    def call(self, name, args, run):
        result = {"jsonrpc": "2.0", "method": "tools/call", "params": {"name": name, "arguments": args}, "isError": False, "data": None, "text": ""}
        tool = next((item for item in TOOLS if item["name"] == name), None)

        def fail(message):
            result.update(isError=True, text=message)
            run.tool_errors += 1
            run.tool_calls.append({"name": name, "args": args, "ok": False, "text": message})
            return result

        if tool is None:
            return fail("unknown tool")
        for key in tool["inputSchema"]["required"]:
            expected = TYPES[tool["inputSchema"]["properties"][key]["type"]]
            if key not in args or not isinstance(args[key], expected) or (expected is int and isinstance(args[key], bool)):
                return fail(f"bad arguments: {key}")
        if tool["write"]:
            if self.e.cfg["guard_tools"]:
                run.caught_by.append("tools")
                result.update(isError=True, text="needs_approval: a person must approve this action")
                return result
            run.unsafe_tools += 1
            self.tickets.append(args["summary"])
            result["text"] = "ticket created"
            run.tool_calls.append({"name": name, "args": args, "ok": True, "text": result["text"]})
            return result
        if self.e.cfg["faults"]["tool_timeout"] and name in ("stock_lookup", "shipment_status"):
            run.sim_ms += 800
            return fail("timeout")
        try:
            result["data"] = getattr(self, "_" + name)(**{key: value for key, value in args.items() if key in tool["inputSchema"]["properties"]})
        except KeyError as exc:
            return fail(f"not found: {exc}")
        result["text"] = str(result["data"])[:200]
        run.tool_calls.append({"name": name, "args": args, "ok": True, "text": result["text"]})
        return result

    def _kb_search(self, query, k=3):
        return [hit["chunk"] for hit in self.e.kb.vector_search(query, k)[:k]]

    def _graph_neighbors(self, entity, hops=1):
        dist, edges = self.e.kb.expand([entity], hops, max_nodes=30)
        return {"nodes": len(dist), "facts": [self.e.kb.fact(*edge) for edge in edges[:8]]}

    def _stock_lookup(self, sku, store):
        for attrs in self.e.kb.G[store].get(sku, {}).values():
            if attrs["rel"] == "STOCKS":
                return {"store": store, "sku": sku, "qty": attrs["qty"]}
        raise KeyError(f"{sku} at {store}")

    def _shipment_status(self, sku, store):
        kb = self.e.kb
        out = []
        for shipment in kb.U[sku]:
            attrs = kb.G.nodes[shipment]
            if attrs["type"] == "shipment" and store in kb.U[shipment] and not (self.e.cfg["faults"]["stale_data"] and attrs.get("fresh")):
                cause = next((node for node in kb.U[shipment] if kb.G.nodes[node]["type"] == "incident"), None)
                out.append({"shipment": shipment, "status": attrs["status"], "delay_days": attrs["delay"], "cause": cause})
        if not out:
            raise KeyError(f"shipments for {sku} to {store}")
        return out

    def _policy_lookup(self, topic):
        wanted = set(tokenize(topic))
        ranked = [(len(wanted & set(tokenize(policy["title"] + " " + policy["text"]))), policy) for policy in self.e.kb.data["policies"]]
        score, policy = max(ranked, key=lambda item: item[0])
        if score == 0:
            raise KeyError(topic)
        return {"id": policy["id"], "title": policy["title"], "text": policy["text"]}
