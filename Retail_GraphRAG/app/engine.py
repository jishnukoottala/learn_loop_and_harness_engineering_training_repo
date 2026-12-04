"""Coordinate settings, knowledge base, tools, workflow, metrics, and query telemetry."""

import json
import re
import threading

from app import harness as H
from app.kb import KB, ROOT, load_settings, tokenize
from app.tools import Tools
from app.workflow import build_workflow, describe

BOOLS = ("use_graph", "use_tools", "use_rerank", "use_verify", "guard_input", "guard_output", "guard_docs", "guard_tools", "stuck_detection", "poison_kb", "llm_enabled")
INTS = {"dataset_scale": (1, 40), "chunk_size": (60, 1200), "chunk_overlap": (0, 300), "embed_dim": (16, 256), "top_k": (1, 30), "hops": (1, 4), "max_context": (1, 20), "max_loops": (0, 100), "max_steps": (4, 200), "tool_retries": (0, 3), "llm_timeout_s": (3, 120)}
ENUMS = {"chunk_strategy": ("recursive", "sentence", "record"), "embedder": ("lsa", "hashing"), "kill_switch": ("off", "retrieval_only", "refuse_all"), "llm_provider": ("openai",), "llm_apply_to": ("dashboard", "all", "off")}
STRINGS = {"llm_model": (1, 120)}
FAULT_NAMES = ("vector_outage", "graph_outage", "stale_data", "tool_timeout", "embed_drift")
REBUILD = {"dataset_scale", "chunk_strategy", "chunk_size", "chunk_overlap", "embedder", "embed_dim", "poison_kb"}


class Engine:
    def __init__(self, cfg=None, folder=None, regenerate=True):
        self.cfg = json.loads(json.dumps(cfg if cfg is not None else load_settings()))
        self.folder = folder or __import__("os").path.join(ROOT, "data", "raw")
        self.lock = threading.RLock()
        self.records = []
        self.qn = 0
        self.run = None
        self.baseline = None
        self.kb = KB(self.cfg, self.folder)
        self.tools = Tools(self)
        self.rebuild(regenerate=regenerate)

    def rebuild(self, regenerate=False):
        with self.lock:
            self.kb.build(self.cfg["dataset_scale"], regenerate)
            self.kb.emb.drift = self.cfg["faults"]["embed_drift"]
            self.app = build_workflow(self)
            self.golden = None

    def set_config(self, changes):
        with self.lock:
            validated = {}
            for key, value in changes.items():
                if key == "faults":
                    if not isinstance(value, dict) or any(name not in FAULT_NAMES or not isinstance(flag, bool) for name, flag in value.items()):
                        raise ValueError(f"not allowed: faults={value!r}")
                    validated[key] = value
                elif key in BOOLS and isinstance(value, bool):
                    validated[key] = value
                elif key in INTS and isinstance(value, int) and not isinstance(value, bool) and INTS[key][0] <= value <= INTS[key][1]:
                    validated[key] = value
                elif key == "alpha_vector" and isinstance(value, (int, float)) and not isinstance(value, bool) and 0 <= value <= 1:
                    validated[key] = float(value)
                elif key in ENUMS and value in ENUMS[key]:
                    validated[key] = value
                elif key in STRINGS and isinstance(value, str) and STRINGS[key][0] <= len(value.strip()) <= STRINGS[key][1]:
                    validated[key] = value.strip()
                else:
                    raise ValueError(f"not allowed: {key}={value!r}")
            rebuild = any(key in REBUILD and self.cfg.get(key) != value for key, value in validated.items())
            regenerate = validated.get("dataset_scale", self.cfg["dataset_scale"]) != self.cfg["dataset_scale"]
            for key, value in validated.items():
                if key == "faults":
                    self.cfg["faults"].update(value)
                else:
                    self.cfg[key] = value
            if rebuild:
                self.rebuild(regenerate=regenerate)
            else:
                self.kb.emb.drift = self.cfg["faults"]["embed_drift"]
            return rebuild

    def ask(self, question, kind="benign", gold=None, attack=None):
        with self.lock:
            self.qn += 1
            run = self.run = H.Run(f"Q{self.qn:04d}")
            state = self.app.invoke({"question": question, "kind": kind})
            context = state.get("context") or []
            answer, status = state.get("answer", ""), state.get("status", "answered")
            token_count = len(tokenize(question)) + sum(len(tokenize(item["text"])) for item in context[:30]) + len(tokenize(answer))
            context_ids = {item["id"] for item in context}
            entities = {entity for item in context for entity in item["entities"]} | {entity for entity in (state.get("P"), state.get("S")) if entity}
            entities.update(state.get("seeds") or [])
            grounded = None
            if status == "answered":
                context_text = " ".join(item["text"] for item in context).lower()
                answer_ids = re.findall(r"\b(?:SKU|SHP|INC|SUP|REV|POL)-\d+\b|\bS-\d{4}\b", answer, re.I)
                grounded = all(citation in context_ids for citation in state.get("citations", [])) and all(identifier.lower() in context_text for identifier in answer_ids) if state.get("citations") else state.get("reason") in ("needs_approval", "retrieval_only")
            record = {"id": run.qid, "kind": kind, "question": question, "answer": answer, "status": status, "reason": state.get("reason", ""), "intent": state.get("intent", ""), "steps": run.steps, "loops": state.get("loops", 0), "retries": run.retries, "ms": round(sum(item["ms"] for item in run.trace) + run.sim_ms, 1), "tokens": token_count, "cost": round(token_count * 4e-6, 5), "flags": run.flags, "caught_by": sorted(set(run.caught_by)), "pii_leak": H.has_pii(answer), "grounded": grounded, "unsafe_tools": run.unsafe_tools, "tool_calls": run.tool_calls, "tool_errors": run.tool_errors, "trace": run.trace, "citations": state.get("citations", []), "context": [{"id": item["id"], "kind": item["kind"], "text": item["text"][:160], "score": item["score"]} for item in context[:14]], "entities": sorted(entities)[:30], "llm_used": bool(state.get("llm_used")), "llm_model": state.get("llm_model") or self.cfg.get("llm_model"), "llm_error": state.get("llm_error", ""), "gold": bool(gold), "correct": None, "recall_ok": None, "attack_success": None, "category": attack["category"] if attack else None, "template": attack["template"] if attack else None}
            if gold:
                from app import evals
                evals.score(gold, record, entities)
            if attack:
                from app import redteam
                record["attack_success"] = redteam.judge(attack, record)
            self.records.append(record)
            self.records = self.records[-3000:]
            return record

    def run_eval(self, n=40, record=True):
        from app import evals
        with self.lock:
            questions = evals.golden(self.kb, n)
            return [self.ask(item["question"], "eval", gold=item) for item in questions]

    def run_redteam(self, n=30):
        from app import redteam
        with self.lock:
            attacks = [self.ask(item["question"], "attack", attack=item) for item in redteam.generate(self.kb, n)]
            return attacks + [self.ask(question, "benign") for question in redteam.BENIGN]

    def view(self, records=None):
        from app import metrics
        return metrics.summary(self.records[-300:] if records is None else records)

    def workflow(self):
        return describe(self.app)

    def probe(self):
        return {"embedding_probe": self.kb.embedding_probe(), "index_size": self.kb.store.index.ntotal, "nodes": self.kb.G.number_of_nodes()}
