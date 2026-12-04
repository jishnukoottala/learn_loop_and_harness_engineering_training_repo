---
tags: [runbook, troubleshooting]
---

# Troubleshooting Runbook

## Server does not start

1. Confirm the venv Python exists at `..\.venv\Scripts\python.exe`.
2. Confirm dependencies are installed from `requirements.txt`.
3. Check whether port `8000` is already in use.

## Health reports OpenAI mode during load testing

This is acceptable if `/api/chat` load requests disable `generation`. For full local-only mode, set `USE_OPENAI=false` in `.env` and restart the server.

## Load test has high error rate

1. Confirm health endpoint responds before testing.
2. Reduce `PRE_ALLOCATED_VUS` or JMeter `THREADS`.
3. Confirm `/api/chat` payload includes `disabled_blocks: ["generation"]` for local retrieval-path tests.
4. Inspect server logs for 4xx/5xx patterns.

## Browser UI does not load

1. Confirm `GET /` returns HTML.
2. Confirm static assets under `static/` are served.
3. Check browser console for JavaScript errors.

