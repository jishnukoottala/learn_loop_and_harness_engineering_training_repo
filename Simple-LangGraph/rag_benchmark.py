from __future__ import annotations

import hashlib
import json
import math
import re
import statistics
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from pypdf import PdfReader


BASE_DIR = Path(__file__).resolve().parent
PDF_FILE = BASE_DIR / "data" / "walmart_retail_220_pages.pdf"
GRAPH_FILE = BASE_DIR / "data" / "walmart_retail.json"
TOKEN_RE = re.compile(r"[a-z0-9]+")

BENCHMARKS = [
    {
        "question": "Why are strawberries at risk this weekend?",
        "reference": "Strawberries are at risk because the rollback weekend promotion increased produce demand while late refrigerated trucks delayed replenishment from Distribution Center 12.",
        "expected_terms": ["strawberries", "rollback", "promotion", "late", "refrigerated", "distribution", "center", "stockout"],
    },
    {
        "question": "Which stores are impacted by late refrigerated trucks?",
        "reference": "Walmart Supercenter 101 is impacted by late refrigerated trucks from Distribution Center 12, affecting morning stocking and pickup readiness.",
        "expected_terms": ["supercenter", "101", "late", "refrigerated", "trucks", "distribution", "center", "pickup"],
    },
    {
        "question": "What supplier is connected to produce stockout risk?",
        "reference": "Fresh Farms Produce is connected to produce stockout risk because it supplies strawberries and ships through Distribution Center 12.",
        "expected_terms": ["fresh", "farms", "produce", "strawberries", "supplies", "distribution", "center", "stockout"],
    },
    {
        "question": "How does detergent demand compare with produce risk?",
        "reference": "Detergent demand is stable with low stockout risk, while strawberries have higher stockout risk caused by promotion demand and refrigerated truck delays.",
        "expected_terms": ["detergent", "stable", "low", "stockout", "strawberries", "promotion", "refrigerated", "delays"],
    },
]


@dataclass
class Chunk:
    id: str
    page: int
    text: str
    tokens: list[str]
    vector: list[float]


class HashedTfidfEmbedder:
    def __init__(self, dimensions: int = 384) -> None:
        self.dimensions = dimensions
        self.idf: dict[str, float] = {}

    def fit(self, documents: list[list[str]]) -> None:
        document_count = len(documents)
        df = Counter(token for tokens in documents for token in set(tokens))
        self.idf = {token: math.log((1 + document_count) / (1 + count)) + 1 for token, count in df.items()}

    def embed(self, tokens: list[str]) -> list[float]:
        vector = [0.0] * self.dimensions
        counts = Counter(tokens)
        for token, count in counts.items():
            digest = hashlib.blake2b(token.encode("utf-8"), digest_size=4).digest()
            index = int.from_bytes(digest, "big") % self.dimensions
            vector[index] += count * self.idf.get(token, 1.0)
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]


class LocalVectorDB:
    def __init__(self, chunks: list[Chunk]) -> None:
        self.chunks = chunks

    def search(self, query_vector: list[float], top_k: int = 5) -> list[tuple[Chunk, float]]:
        scored = [(chunk, sum(a * b for a, b in zip(query_vector, chunk.vector))) for chunk in self.chunks]
        return sorted(scored, key=lambda item: item[1], reverse=True)[:top_k]


class RagBenchmark:
    def __init__(self) -> None:
        ensure_sample_pdf(PDF_FILE, page_count=220)
        self.graph = json.loads(GRAPH_FILE.read_text(encoding="utf-8"))
        self.pages = extract_pdf_pages(PDF_FILE)
        self.embedder = HashedTfidfEmbedder()
        chunk_inputs = build_chunk_inputs(self.pages)
        self.embedder.fit([tokens for _chunk_id, _page, _text, tokens in chunk_inputs])
        self.chunks = [
            Chunk(chunk_id, page, text, tokens, self.embedder.embed(tokens))
            for chunk_id, page, text, tokens in chunk_inputs
        ]
        self.vector_db = LocalVectorDB(self.chunks)

    def pipeline_details(self) -> dict[str, Any]:
        return {
            "source": str(PDF_FILE),
            "page_count": len(self.pages),
            "chunk_count": len(self.chunks),
            "steps": [
                {"name": "Datatype", "selection": "Synthetic Walmart retail PDF corpus", "details": "220 generated pages covering stores, suppliers, promotions, product risks, and distribution operations."},
                {"name": "Chunking", "selection": "Page-aware sliding windows", "details": "180-token chunks with 25-token overlap preserve page context while staying small for quick retrieval."},
                {"name": "Tokenization", "selection": "Regex lowercase word tokens", "details": "Lightweight local tokenizer using alphanumeric terms for repeatable offline benchmarking."},
                {"name": "Embedding", "selection": "Open-source local hashed TF-IDF", "details": "384-dimensional normalized vectors with no external API calls or model downloads."},
                {"name": "Indexing", "selection": "Cosine similarity over normalized vectors", "details": "In-memory top-k index for fast prototype throughput."},
                {"name": "Vector DB", "selection": "Local in-memory vector store", "details": "Simple open-source-compatible vector database pattern suitable for swapping to Chroma or FAISS later."},
            ],
        }

    def synthetic_data_preview(self, page_limit: int = 5) -> dict[str, Any]:
        return {
            "source": str(PDF_FILE),
            "page_count": len(self.pages),
            "chunk_count": len(self.chunks),
            "sample_pages": [
                {"page": index + 1, "text_preview": self.pages[index][:600]}
                for index in range(min(page_limit, len(self.pages)))
            ],
            "sample_chunks": [
                {"id": chunk.id, "page": chunk.page, "token_count": len(chunk.tokens), "text_preview": chunk.text[:400]}
                for chunk in self.chunks[:page_limit]
            ],
        }

    def kb_visual_payload(self) -> dict[str, Any]:
        nodes: list[dict[str, Any]] = []
        edges: list[dict[str, str]] = []
        graph_nodes = {node["id"]: node for node in self.graph["nodes"]}

        for node in self.graph["nodes"]:
            nodes.append(
                {
                    "id": f"kg:{node['id']}",
                    "name": node["name"],
                    "type": node["type"],
                    "summary": node["summary"],
                    "importance": 3,
                }
            )
        for edge in self.graph["edges"]:
            edges.append(
                {
                    "source": f"kg:{edge['source']}",
                    "target": f"kg:{edge['target']}",
                    "relationship": edge["relationship"],
                }
            )

        for index, page_text in enumerate(self.pages, start=1):
            page_id = f"page:{index}"
            nodes.append(
                {
                    "id": page_id,
                    "name": f"PDF Page {index}",
                    "type": "pdf_page",
                    "summary": page_text[:220],
                    "importance": 1,
                }
            )
            page_tokens = set(tokenize(page_text))
            for graph_id, graph_node in graph_nodes.items():
                entity_terms = set(tokenize(f"{graph_node['name']} {graph_node['summary']}"))
                if len(page_tokens.intersection(entity_terms)) >= 2:
                    edges.append({"source": page_id, "target": f"kg:{graph_id}", "relationship": "mentions"})

        for chunk in self.chunks:
            chunk_id = f"chunk:{chunk.id}"
            nodes.append(
                {
                    "id": chunk_id,
                    "name": chunk.id,
                    "type": "chunk",
                    "summary": chunk.text[:180],
                    "importance": 0.65,
                }
            )
            edges.append({"source": f"page:{chunk.page}", "target": chunk_id, "relationship": "contains_chunk"})

        return {
            "nodes": nodes,
            "edges": edges,
            "stats": {
                "node_count": len(nodes),
                "edge_count": len(edges),
                "pdf_pages": len(self.pages),
                "chunks": len(self.chunks),
                "graph_entities": len(self.graph["nodes"]),
            },
        }

    def compare(self) -> dict[str, Any]:
        simple_runs = [self._run_query(item, graph_augmented=False) for item in BENCHMARKS]
        graph_runs = [self._run_query(item, graph_augmented=True) for item in BENCHMARKS]
        return {
            "pipeline": self.pipeline_details(),
            "models": {
                "prototype_generation": "Local extractive answer composer",
                "embedding": "Local hashed TF-IDF, 384 dimensions",
                "policy": "No OpenAI or hosted model is used for benchmark comparison.",
            },
            "simple_rag": summarize_runs(simple_runs),
            "graph_rag": summarize_runs(graph_runs),
            "runs": {"simple_rag": simple_runs, "graph_rag": graph_runs},
        }

    def _run_query(self, benchmark: dict[str, Any], graph_augmented: bool) -> dict[str, Any]:
        start = time.perf_counter()
        question_tokens = tokenize(benchmark["question"])
        query_vector = self.embedder.embed(question_tokens)
        matches = self.vector_db.search(query_vector, top_k=5)
        context_parts = [chunk.text for chunk, _score in matches]
        if graph_augmented:
            context_parts.extend(self._graph_context(question_tokens))
        context = "\n".join(context_parts)
        answer = compose_answer(benchmark["question"], context, graph_augmented)
        latency_ms = (time.perf_counter() - start) * 1000
        expected_terms = benchmark["expected_terms"]
        return {
            "question": benchmark["question"],
            "answer": answer,
            "reference": benchmark["reference"],
            "retrieved_pages": sorted({chunk.page for chunk, _score in matches}),
            "kpis": {
                "word_error_rate": round(word_error_rate(benchmark["reference"], answer), 4),
                "accuracy": round(term_coverage(answer, expected_terms), 4),
                "recall": round(term_coverage(context, expected_terms), 4),
                "throughput_qps": round(1000 / latency_ms if latency_ms else 0, 4),
                "latency_ms": round(latency_ms, 2),
            },
        }

    def _graph_context(self, question_tokens: list[str]) -> list[str]:
        question_terms = set(question_tokens)
        selected_ids = set()
        for node in self.graph["nodes"]:
            searchable = tokenize(" ".join([node["id"], node["type"], node["name"], node["summary"]]))
            if question_terms.intersection(searchable):
                selected_ids.add(node["id"])
        for edge in self.graph["edges"]:
            if edge["source"] in selected_ids or edge["target"] in selected_ids:
                selected_ids.add(edge["source"])
                selected_ids.add(edge["target"])
        by_id = {node["id"]: node for node in self.graph["nodes"]}
        facts = [f"Graph entity: {by_id[node_id]['name']} - {by_id[node_id]['summary']}" for node_id in selected_ids if node_id in by_id]
        for edge in self.graph["edges"]:
            if edge["source"] in selected_ids and edge["target"] in selected_ids:
                facts.append(f"Graph relationship: {by_id[edge['source']]['name']} {edge['relationship']} {by_id[edge['target']]['name']}.")
        return facts


def ensure_sample_pdf(path: Path, page_count: int) -> None:
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    pages = [synthetic_page_text(page) for page in range(1, page_count + 1)]
    write_simple_pdf(path, pages)


def synthetic_page_text(page: int) -> str:
    themes = [
        "Fresh Farms Produce supplies Great Value Strawberries 16 oz through Distribution Center 12. Late refrigerated trucks increase strawberry stockout risk during rollback promotion weekends.",
        "Walmart Supercenter 101 in Phoenix depends on morning replenishment from Distribution Center 12. Pickup SLA falls when refrigerated trucks miss stocking windows.",
        "Walmart Neighborhood Market 207 in Dallas has high curbside pickup demand. Rollback weekend promotion activity increases produce basket size and strawberry sell-through.",
        "HomePlus Goods supplies Great Value Laundry Detergent 100 fl oz. Detergent has stable demand, low stockout risk, and predictable replenishment cadence.",
        "Retail operations teams compare simple RAG retrieval with graph RAG relationship expansion to improve recall, accuracy, throughput, latency, and word error rate.",
    ]
    theme = themes[(page - 1) % len(themes)]
    return (
        f"Walmart Retail Synthetic Page {page}. {theme} "
        f"Forecast signal page {page}: weekly sales, inventory accuracy, supplier fill rate, truck delay hours, and pickup service level are monitored. "
        "The recommended quick prototype uses PDF datatype, page-aware chunking, regex tokenization, local hashed TF-IDF embeddings, cosine indexing, and a local in-memory vector database. "
        f"Scenario id WM-{page:03d} repeats operational facts for benchmark evaluation."
    )


def write_simple_pdf(path: Path, pages: list[str]) -> None:
    objects: list[bytes] = []
    kids = " ".join(f"{4 + index * 2} 0 R" for index in range(len(pages)))
    objects.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>".encode("ascii"))
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    for index, text in enumerate(pages):
        page_object = f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> /Contents {5 + index * 2} 0 R >>"
        stream = pdf_text_stream(text)
        content_object = f"<< /Length {len(stream)} >>\nstream\n".encode("ascii") + stream + b"\nendstream"
        objects.append(page_object.encode("ascii"))
        objects.append(content_object)

    output = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for object_number, payload in enumerate(objects, start=1):
        offsets.append(len(output))
        output.extend(f"{object_number} 0 obj\n".encode("ascii"))
        output.extend(payload)
        output.extend(b"\nendobj\n")
    xref_offset = len(output)
    output.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("ascii"))
    for offset in offsets[1:]:
        output.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    output.extend(f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_offset}\n%%EOF\n".encode("ascii"))
    path.write_bytes(output)


def pdf_text_stream(text: str) -> bytes:
    lines = wrap_text(text, width=82)
    commands = ["BT", "/F1 10 Tf", "50 752 Td"]
    for index, line in enumerate(lines[:42]):
        if index:
            commands.append("0 -16 Td")
        commands.append(f"({escape_pdf_text(line)}) Tj")
    commands.append("ET")
    return "\n".join(commands).encode("latin-1", errors="ignore")


def wrap_text(text: str, width: int) -> list[str]:
    words = text.split()
    lines: list[str] = []
    current: list[str] = []
    for word in words:
        if len(" ".join(current + [word])) > width:
            lines.append(" ".join(current))
            current = [word]
        else:
            current.append(word)
    if current:
        lines.append(" ".join(current))
    return lines


def escape_pdf_text(text: str) -> str:
    return text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def extract_pdf_pages(path: Path) -> list[str]:
    reader = PdfReader(str(path))
    return [page.extract_text() or "" for page in reader.pages]


def build_chunk_inputs(pages: list[str], chunk_size: int = 180, overlap: int = 25) -> list[tuple[str, int, str, list[str]]]:
    chunks = []
    for page_number, text in enumerate(pages, start=1):
        tokens = tokenize(text)
        step = max(chunk_size - overlap, 1)
        for chunk_index, start in enumerate(range(0, len(tokens), step), start=1):
            window = tokens[start : start + chunk_size]
            if not window:
                continue
            chunk_text = " ".join(window)
            chunks.append((f"p{page_number}-c{chunk_index}", page_number, chunk_text, window))
    return chunks


def tokenize(text: str) -> list[str]:
    return TOKEN_RE.findall(text.lower())


def compose_answer(question: str, context: str, graph_augmented: bool) -> str:
    question_terms = set(tokenize(question))
    sentences = re.split(r"(?<=[.!?])\s+", context.replace("\n", " "))
    ranked = sorted(
        sentences,
        key=lambda sentence: len(question_terms.intersection(tokenize(sentence))),
        reverse=True,
    )
    prefix = "GraphRAG" if graph_augmented else "Simple RAG"
    return f"{prefix}: " + " ".join(sentence.strip() for sentence in ranked[:3] if sentence.strip())


def summarize_runs(runs: list[dict[str, Any]]) -> dict[str, float]:
    keys = ["word_error_rate", "accuracy", "recall", "throughput_qps", "latency_ms"]
    return {key: round(statistics.mean(run["kpis"][key] for run in runs), 4) for key in keys}


def term_coverage(text: str, expected_terms: list[str]) -> float:
    tokens = set(tokenize(text))
    return sum(1 for term in expected_terms if term.lower() in tokens) / len(expected_terms)


def word_error_rate(reference: str, hypothesis: str) -> float:
    ref = tokenize(reference)
    hyp = tokenize(hypothesis)
    if not ref:
        return 0.0
    previous = list(range(len(hyp) + 1))
    for i, ref_token in enumerate(ref, start=1):
        current = [i]
        for j, hyp_token in enumerate(hyp, start=1):
            cost = 0 if ref_token == hyp_token else 1
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + cost))
        previous = current
    return previous[-1] / len(ref)
