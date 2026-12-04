---
tags: [moc, second-brain, simple-langgraph]
project: Simple-LangGraph
created: 2026-12-03
---

# Simple-LangGraph Second Brain

This vault organizes the current **Simple-LangGraph** GraphRAG project as an Obsidian second brain.

## Open first

- [[10-Maps-of-Content/Simple-LangGraph MOC|Simple-LangGraph MOC]]
- [[10-Maps-of-Content/GraphRAG System MOC|GraphRAG System MOC]]
- [[10-Maps-of-Content/Production Readiness MOC|Production Readiness MOC]]
- [[30-Runbooks/Local Development Runbook|Local Development Runbook]]
- [[40-KPIs-and-Load-Testing/Load Testing KPI Comparison|Load Testing KPI Comparison]]

## Project purpose

Simple-LangGraph is a local Walmart-style GraphRAG demo built with FastAPI, LangChain, LangGraph, local graph retrieval, local benchmark components, and optional OpenAI answer generation.

## How to use this vault

1. Capture raw notes in [[00-Inbox/Capture Inbox|Capture Inbox]].
2. Promote stable knowledge into [[20-Project-Knowledge/Architecture Overview|Architecture Overview]], [[20-Project-Knowledge/API Surface|API Surface]], or runbooks.
3. Record important technical calls in [[50-Decisions/Decision Log|Decision Log]].
4. Track production-readiness work in [[60-Backlog/Production Readiness Backlog|Production Readiness Backlog]].

## Current known state

- Local server URL: `http://127.0.0.1:8000`
- Health endpoint: `GET /api/health`
- Load testing artifacts live in the project `load-tests` folder.
- The latest local load test used `POST /api/chat` with answer generation disabled to avoid hosted OpenAI quota consumption.

