from app.checks import run_all_checks


def test_all_isolated_checks_pass():
    result = run_all_checks()
    assert result["total"] == 17
    assert result["passed"] == 17, result["checks"]
    assert result["status"] == "pass"
