from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from graphrag import WalmartGraphRAG
from rag_benchmark import RagBenchmark


BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

rag = WalmartGraphRAG()
benchmark = RagBenchmark()
app = FastAPI(title="Simple Walmart GraphRAG", version="1.0.0")
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=600)
    disabled_blocks: list[str] = Field(default_factory=list)


@app.get("/")
def index() -> FileResponse:
    return FileResponse(BASE_DIR / "static" / "index.html")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {
        "status": "ok",
        "model": rag.generation_mode(),
        "optional_openai_model": os.getenv("OPENAI_MODEL", "gpt-5.6-luna"),
    }


@app.get("/api/graph")
def graph() -> dict:
    return rag.graph_payload()


@app.get("/api/workflow")
def workflow() -> dict:
    return rag.workflow_payload()


@app.get("/api/pipeline")
def pipeline() -> dict:
    return benchmark.pipeline_details()


@app.get("/api/compare")
def compare() -> dict:
    return benchmark.compare()


@app.get("/api/synthetic-data")
def synthetic_data() -> dict:
    return benchmark.synthetic_data_preview()


@app.get("/api/kb-visual")
def kb_visual() -> dict:
    return benchmark.kb_visual_payload()


@app.post("/api/chat")
def chat(payload: ChatRequest) -> dict:
    try:
        result = rag.ask(payload.question, payload.disabled_blocks)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"GraphRAG generation failed: {exc}") from exc
    return {
        "answer": result["answer"],
        "sources": result.get("sources", []),
        "paths": result.get("paths", []),
        "used_llm": result.get("used_llm", False),
        "active_blocks": result.get("active_blocks", []),
        "disabled_blocks": payload.disabled_blocks,
    }
