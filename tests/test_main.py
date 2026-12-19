"""Tests for the MCP wrapper layer (main._run), without starting a server."""

import main
from models import ToHebrewIn


def test_run_success_is_plain_json() -> None:
    out = main._run("t", ToHebrewIn, lambda a: main.cal.to_hebrew(a.gregorian_date), gregorian_date="2026-12-14")
    assert out["ok"] is True and out["error"] is None


def test_run_validation_error() -> None:
    out = main._run("t", ToHebrewIn, lambda a: None, gregorian_date="not-a-date")
    assert out["error"]["code"] == "VALIDATION_ERROR"
    assert "gregorian_date" in out["error"]["message"]


def test_run_unexpected_exception_becomes_internal_error(caplog) -> None:
    def boom(_):
        raise RuntimeError("kaboom")

    out = main._run("t", ToHebrewIn, boom, gregorian_date="2026-12-14")
    assert out["ok"] is False and out["error"]["code"] == "INTERNAL_ERROR"
    assert "Unexpected error in tool t" in caplog.text
