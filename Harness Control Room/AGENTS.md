# Harness Control Room Working Agreement

1. Purpose: build the Walmart Harness Control Room, a live dashboard over an agent with six tools and a full harness. All data is synthetic.
2. Tooling: Python 3.10 or later, FastAPI, uvicorn, the official openai package, pydantic, python-dotenv, pytest. The dashboard is plain HTML, CSS and JavaScript with no external libraries, fonts or CDN links.
3. Folders: app/ (backend), web/ (dashboard), config/, tests/, docs/, scripts/, traces/.
4. Rules: never open, read, print, edit or copy the file .env. Never write an API key anywhere. All limits and prices come from config/harness_config.json and are never hard-coded. Every tool call goes through app/gateway.py. Every executed action is written to the trace. Tests use the mock model only. Keep each file under 300 lines and each function small with a docstring.
5. Working style: do not ask questions or offer options. Make the most reasonable choice and write it to docs/NOTES.md. Do not call OpenAI from development tasks. After each task run pytest -q. If a package is missing, stop and print the exact pip install command.
6. Definition of done: pytest -q passes, the server starts with python -m uvicorn app.main:app --port 8000, and the dashboard loads at http://localhost:8000.