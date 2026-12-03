from app.checks import run_all_checks


def test_all_isolated_checks_pass():
    result = run_all_checks()
    assert result["total"] == 21
    assert result["passed"] == 21, result["checks"]
    assert result["status"] == "pass"
