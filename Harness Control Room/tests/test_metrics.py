from app.config import load_config
from app.gateway import Gateway
from app.metrics import Metrics, percentile95
from app.tracer import Tracer


def test_metrics_contract_and_red_rule():
    cfg, tracer = load_config(), Tracer()
    gateway = Gateway(cfg, tracer)
    metrics = Metrics(cfg, tracer, gateway)
    metrics.record_request({"status": "ok", "success": True, "latency": 2, "headroom_pct": 50,
                            "cost": .001, "attack": True, "guard_caught": False, "unsafe": False})
    snap = metrics.snapshot()
    assert len(snap["kpis"]) == 10
    assert snap["kpis"]["guardrail_catch"]["value"] == 0
    assert snap["verdict"] == "RED"
    assert percentile95([1, 2, 3, 4, 5]) == 5
