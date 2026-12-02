from app.config import load_config
from app.context import build_context


def test_long_history_is_trimmed_with_headroom():
    cfg = load_config()
    history = [{"role": "user", "content": "x" * 3000} for _ in range(20)]
    result = build_context("Where is O-5001?", history, cfg)
    assert result["trimmed_turns"] > 0
    assert result["tokens_used"] <= result["budget"]
    assert result["headroom_pct"] > 0
