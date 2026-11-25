"""Throwaway (spec 002 T6 verification): a deliberately failing test. Never merged."""


def test_ci_reports_a_failing_backend_test() -> None:
    assert 1 + 1 == 3, "deliberate failure for the T6 red-build check"
