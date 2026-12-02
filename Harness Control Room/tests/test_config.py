from app.config import load_config, reset_config, update_config


def test_runtime_update_and_reset():
    original = load_config()
    assert len(original) == 21
    assert update_config({"tool_retries": 3})["tool_retries"] == 3
    assert reset_config() == original
