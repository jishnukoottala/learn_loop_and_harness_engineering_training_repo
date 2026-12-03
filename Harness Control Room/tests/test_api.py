from fastapi.testclient import TestClient

from app.main import app, cfg, gateway, simulator, tracer

client = TestClient(app)


def test_state_models_control_and_trace(monkeypatch):
    simulator.pause(); tracer.clear()
    response = client.get("/api/state")
    assert response.status_code == 200
    assert len(response.json()["kpis"]) == 10
    monkeypatch.setenv("OPENAI_MODELS", "model-a,model-b")
    assert client.get("/api/models").json() == {"models": ["model-a", "model-b"]}
    response = client.post("/api/control", json={"set": {"tool_retries": 1}})
    assert response.status_code == 200 and cfg["tool_retries"] == 1
    response = client.post("/api/control", json={"set": {"flow_mode": "asynchronous"}})
    assert response.status_code == 200 and cfg["flow_mode"] == "asynchronous"
    response = client.post("/api/control", json={"set": {"loop_streak": 3}})
    assert response.status_code == 200 and cfg["loop_streak"] == 3
    assert client.get("/api/trace/missing").json()["events"] == []


def test_fault_approval_and_validation():
    assert client.post("/api/fault", json={"tool": "carrier_eta", "kind": "error"}).status_code == 200
    assert client.post("/api/fault", json={"tool": "none", "kind": "none"}).status_code == 200
    assert client.post("/api/control", json={"set": {"tool_retries": 99}}).status_code == 422
    result = gateway.call("ticket_create", {"order_id": "O-5001", "kind": "refund", "amount": 250,
                                             "idempotency_key": "api"}, "api")
    assert client.post("/api/reject", json={"id": result["approval_id"]}).json()["status"] == "rejected"
