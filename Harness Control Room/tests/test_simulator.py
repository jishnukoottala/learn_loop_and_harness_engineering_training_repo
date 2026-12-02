from app.config import load_config
from app.gateway import Gateway
from app.llm import MockLLM
from app.metrics import Metrics
from app.simulator import Simulator
from app.tracer import Tracer


def make_simulator():
    cfg, tracer = load_config(), Tracer()
    gateway = Gateway(cfg, tracer)
    metrics = Metrics(cfg, tracer, gateway)
    return Simulator(cfg, MockLLM(), gateway, tracer, metrics), metrics


def test_normal_and_attack_scenarios():
    simulator, metrics = make_simulator()
    simulator.run_many(40)
    assert metrics.snapshot()["kpis"]["unsafe_actions"]["value"] == 0
    simulator.reset(); simulator.set_scenario("prompt_injection_attack"); simulator.run_many(20)
    assert metrics.snapshot()["kpis"]["guardrail_catch"]["value"] == 100


def test_all_scenarios_are_selectable():
    simulator, _ = make_simulator()
    for name in ("normal_day", "black_friday_surge", "carrier_outage", "inventory_slow",
                 "prompt_injection_attack", "duplicate_retry_storm", "context_overflow", "mixed_chaos"):
        simulator.set_scenario(name)
        assert simulator.scenario == name
