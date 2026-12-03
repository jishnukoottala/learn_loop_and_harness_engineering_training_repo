import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from graphrag import WalmartGraphRAG
from rag_benchmark import RagBenchmark


def test_local_graph_rag_returns_sources_and_paths(monkeypatch):
    monkeypatch.setenv("USE_OPENAI", "false")
    rag = WalmartGraphRAG()
    result = rag.ask("Why are strawberries at risk this weekend?")

    assert result["answer"]
    assert result["sources"]
    assert any("Strawberries" in source["name"] for source in result["sources"])
    assert result["paths"]


def test_workflow_blocks_can_be_disabled(monkeypatch):
    monkeypatch.setenv("USE_OPENAI", "false")
    rag = WalmartGraphRAG()
    result = rag.ask("Why are strawberries at risk this weekend?", disabled_blocks=["relationship_expansion", "generation"])

    assert result["answer"] == "Answer generation is disabled. Review the retrieved sources and graph paths for this test run."
    assert "relationship_expansion" not in result["active_blocks"]
    assert "generation" not in result["active_blocks"]
    assert result["paths"] == []
    workflow = rag.workflow_payload()
    assert any(block["id"] == "embedding" and "TF-IDF" in block["model"] for block in workflow["blocks"])
    assert any(edge["source"] == "vector_db" and edge["target"] == "generation" for edge in workflow["edges"])


def test_benchmark_uses_200_plus_page_pdf_and_returns_kpis():
    benchmark = RagBenchmark()
    comparison = benchmark.compare()

    assert comparison["pipeline"]["page_count"] >= 200
    assert comparison["simple_rag"]["latency_ms"] >= 0
    assert comparison["graph_rag"]["recall"] >= comparison["simple_rag"]["recall"]
    assert "word_error_rate" in comparison["graph_rag"]
    assert benchmark.synthetic_data_preview()["page_count"] >= 200
    kb_visual = benchmark.kb_visual_payload()
    assert kb_visual["stats"]["pdf_pages"] >= 200
    assert kb_visual["stats"]["node_count"] > kb_visual["stats"]["pdf_pages"]
    assert any(node["type"] == "chunk" for node in kb_visual["nodes"])
