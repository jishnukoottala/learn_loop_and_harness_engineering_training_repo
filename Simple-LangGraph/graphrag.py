from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any, TypedDict

from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from langgraph.graph import END, StateGraph


BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "data" / "walmart_retail.json"
PLACEHOLDER_KEYS = {"", "replace-with-your-openai-api-key", "your-openai-api-key"}


class GraphRagState(TypedDict, total=False):
    question: str
    disabled_blocks: list[str]
    context: str
    answer: str
    sources: list[dict[str, Any]]
    paths: list[str]
    used_llm: bool
    active_blocks: list[str]


class WalmartGraphRAG:
    def __init__(self, data_file: Path = DATA_FILE) -> None:
        load_dotenv(BASE_DIR / ".env")
        self.data = json.loads(data_file.read_text(encoding="utf-8"))
        self.nodes = {node["id"]: node for node in self.data["nodes"]}
        self.edges = self.data["edges"]
        self.app = self._build_graph()

    def ask(self, question: str, disabled_blocks: list[str] | None = None) -> GraphRagState:
        if not question.strip():
            raise ValueError("Question cannot be empty.")
        return self.app.invoke({"question": question.strip(), "disabled_blocks": disabled_blocks or []})

    def graph_payload(self) -> dict[str, Any]:
        return {"nodes": self.data["nodes"], "edges": self.edges}

    def openai_enabled(self) -> bool:
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        setting = os.getenv("USE_OPENAI", "auto").strip().lower()
        if setting in {"false", "0", "no", "off", "local"}:
            return False
        return api_key not in PLACEHOLDER_KEYS

    def generation_mode(self) -> str:
        if self.openai_enabled():
            return f"OpenAI API - {os.getenv('OPENAI_MODEL', 'gpt-5.6-luna').strip()}"
        return "local lightweight extractive prototype"

    def workflow_payload(self) -> dict[str, Any]:
        generation_model = os.getenv("OPENAI_MODEL", "gpt-5.6-luna").strip()
        return {
            "blocks": [
                {
                    "id": "pdf_corpus",
                    "label": "PDF Corpus",
                    "category": "Data",
                    "model": "walmart_retail_220_pages.pdf",
                    "description": "220-page synthetic Walmart retail PDF knowledge source used for Simple RAG benchmarking.",
                    "toggleable": False,
                },
                {
                    "id": "json_graph",
                    "label": "Retail Knowledge Graph",
                    "category": "Data",
                    "model": "walmart_retail.json",
                    "description": "Structured entities and relationships for stores, suppliers, products, promotions, and logistics issues.",
                    "toggleable": False,
                },
                {
                    "id": "chunking",
                    "label": "Chunking",
                    "category": "Preprocessing",
                    "model": "180-token page windows",
                    "description": "Page-aware sliding windows with overlap prepare PDF content for retrieval.",
                    "toggleable": False,
                },
                {
                    "id": "tokenization",
                    "label": "Tokenization",
                    "category": "Preprocessing",
                    "model": "Regex lowercase tokenizer",
                    "description": "Fast local tokenization for Walmart retail terms and benchmark questions.",
                    "toggleable": False,
                },
                {
                    "id": "embedding",
                    "label": "Embedding Model",
                    "category": "Model",
                    "model": "Local hashed TF-IDF, 384 dimensions",
                    "description": "Lightweight open-source-compatible embedding baseline for the quick prototype.",
                    "toggleable": False,
                },
                {
                    "id": "vector_db",
                    "label": "Vector DB",
                    "category": "Index",
                    "model": "Local in-memory cosine index",
                    "description": "Stores normalized vectors and returns top-k PDF chunks for Simple RAG.",
                    "toggleable": False,
                },
                {
                    "id": "retrieval",
                    "label": "Graph Entity Retrieval",
                    "category": "Retriever",
                    "model": "Keyword graph retriever",
                    "description": "Ranks Walmart retail entities that match the user's question.",
                    "toggleable": True,
                },
                {
                    "id": "relationship_expansion",
                    "label": "Relationship Expansion",
                    "category": "GraphRAG",
                    "model": "1-hop graph traversal",
                    "description": "Adds directly connected entities and graph paths around retrieved nodes.",
                    "toggleable": True,
                },
                {
                    "id": "generation",
                    "label": "Answer Generation",
                    "category": "Model",
                    "model": generation_model if self.openai_enabled() else "Local extractive fallback",
                    "description": "Calls the configured OpenAI model when USE_OPENAI=true and a real API key is present; otherwise uses the local fallback.",
                    "toggleable": True,
                },
                {
                    "id": "kpi_evaluator",
                    "label": "KPI Evaluator",
                    "category": "Evaluation",
                    "model": "WER, accuracy, recall, throughput, latency",
                    "description": "Compares Simple RAG and GraphRAG on the synthetic Walmart retail benchmark set.",
                    "toggleable": False,
                },
                {
                    "id": "ui",
                    "label": "FastAPI UI",
                    "category": "Serving",
                    "model": "Browser tabs + REST API",
                    "description": "Serves conversational, workflow, spherical KB, and KPI comparison views.",
                    "toggleable": False,
                },
            ],
            "edges": [
                {"source": "pdf_corpus", "target": "chunking", "label": "PDF text"},
                {"source": "chunking", "target": "tokenization", "label": "chunks"},
                {"source": "tokenization", "target": "embedding", "label": "tokens"},
                {"source": "embedding", "target": "vector_db", "label": "vectors"},
                {"source": "json_graph", "target": "retrieval", "label": "entities"},
                {"source": "retrieval", "target": "relationship_expansion"},
                {"source": "relationship_expansion", "target": "generation"},
                {"source": "vector_db", "target": "generation", "label": "Simple RAG context"},
                {"source": "generation", "target": "kpi_evaluator", "label": "answers"},
                {"source": "generation", "target": "ui", "label": "chat response"},
                {"source": "kpi_evaluator", "target": "ui", "label": "metrics"},
            ],
        }

    def _build_graph(self):
        workflow = StateGraph(GraphRagState)
        workflow.add_node("retrieve", self._retrieve)
        workflow.add_node("generate", self._generate)
        workflow.set_entry_point("retrieve")
        workflow.add_edge("retrieve", "generate")
        workflow.add_edge("generate", END)
        return workflow.compile()

    def _retrieve(self, state: GraphRagState) -> GraphRagState:
        disabled_blocks = set(state.get("disabled_blocks", []))
        if "retrieval" in disabled_blocks:
            return {
                **state,
                "context": "Retrieval block disabled by the workflow test controls.",
                "sources": [],
                "paths": [],
                "active_blocks": self._active_blocks(disabled_blocks),
            }

        question = state["question"]
        ranked_nodes = self._rank_nodes(question)
        selected_ids = {node_id for node_id, _score in ranked_nodes[:5]}

        if "relationship_expansion" not in disabled_blocks:
            for edge in self.edges:
                if edge["source"] in selected_ids or edge["target"] in selected_ids:
                    selected_ids.add(edge["source"])
                    selected_ids.add(edge["target"])

        sources = [self.nodes[node_id] for node_id in selected_ids if node_id in self.nodes]
        paths = [] if "relationship_expansion" in disabled_blocks else self._format_paths(selected_ids)
        context = self._format_context(sources, paths)
        return {**state, "context": context, "sources": sources, "paths": paths, "active_blocks": self._active_blocks(disabled_blocks)}

    def _generate(self, state: GraphRagState) -> GraphRagState:
        disabled_blocks = set(state.get("disabled_blocks", []))
        if "generation" in disabled_blocks:
            return {
                **state,
                "answer": "Answer generation is disabled. Review the retrieved sources and graph paths for this test run.",
                "used_llm": False,
                "active_blocks": self._active_blocks(disabled_blocks),
            }

        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        model = os.getenv("OPENAI_MODEL", "gpt-5.6-luna").strip()
        if self.openai_enabled():
            prompt = ChatPromptTemplate.from_messages(
                [
                    (
                        "system",
                        "You are a concise retail GraphRAG assistant. Answer only from the supplied graph context. "
                        "Mention relevant entities, relationships, and metrics. If the context is insufficient, say so.",
                    ),
                    ("human", "Question: {question}\n\nGraph context:\n{context}"),
                ]
            )
            llm = ChatOpenAI(model=model, api_key=api_key, temperature=0, timeout=30, max_retries=1)
            response = (prompt | llm).invoke({"question": state["question"], "context": state["context"]})
            return {**state, "answer": str(response.content), "used_llm": True}

        return {**state, "answer": self._local_answer(state), "used_llm": False}

    def _active_blocks(self, disabled_blocks: set[str]) -> list[str]:
        return [block for block in ["retrieval", "relationship_expansion", "generation"] if block not in disabled_blocks]

    def _rank_nodes(self, question: str) -> list[tuple[str, int]]:
        terms = {term for term in re.findall(r"[a-z0-9]+", question.lower()) if len(term) > 2}
        ranked: list[tuple[str, int]] = []
        for node_id, node in self.nodes.items():
            searchable = " ".join(
                [node_id, node["type"], node["name"], node["summary"], json.dumps(node.get("metrics", {}))]
            ).lower()
            score = sum(3 if term in node["name"].lower() else 1 for term in terms if term in searchable)
            if score:
                ranked.append((node_id, score))
        return sorted(ranked or [(node_id, 1) for node_id in self.nodes], key=lambda item: item[1], reverse=True)

    def _format_paths(self, selected_ids: set[str]) -> list[str]:
        paths = []
        for edge in self.edges:
            if edge["source"] in selected_ids and edge["target"] in selected_ids:
                source = self.nodes[edge["source"]]["name"]
                target = self.nodes[edge["target"]]["name"]
                paths.append(f"{source} --{edge['relationship']}--> {target}")
        return paths

    def _format_context(self, sources: list[dict[str, Any]], paths: list[str]) -> str:
        node_lines = []
        for node in sources:
            metrics = ", ".join(f"{key}: {value}" for key, value in node.get("metrics", {}).items())
            node_lines.append(f"- {node['name']} ({node['type']}): {node['summary']} Metrics: {metrics}")
        path_lines = [f"- {path}" for path in paths]
        return "Entities:\n" + "\n".join(node_lines) + "\n\nRelationships:\n" + "\n".join(path_lines)

    def _local_answer(self, state: GraphRagState) -> str:
        entity_names = ", ".join(source["name"] for source in state.get("sources", [])[:4])
        path_summary = "; ".join(state.get("paths", [])[:3])
        return (
            "Local lightweight answer generated without hosted model calls. "
            f"The retrieved Walmart retail graph highlights {entity_names}. "
            f"Key graph links: {path_summary}. "
            "Set `USE_OPENAI=true` only if you want to test the optional hosted model path."
        )
