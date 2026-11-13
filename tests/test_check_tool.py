import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def check():
    spec = importlib.util.spec_from_file_location("check_tool", ROOT / "tools" / "check.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_check_reports_each_stage(check, monkeypatch):
    calls: list[str] = []
    monkeypatch.setattr(check, "run", lambda name, cmd: calls.append(name) or 0)
    assert check.main(["--fast"]) == 0
    assert calls == ["ruff", "format", "pytest"]


def test_full_check_includes_mypy(check, monkeypatch):
    calls: list[str] = []
    monkeypatch.setattr(check, "run", lambda name, cmd: calls.append(name) or 0)
    assert check.main([]) == 0
    assert calls == ["ruff", "format", "mypy", "pytest"]


def test_check_fails_when_a_stage_fails(check, monkeypatch):
    monkeypatch.setattr(check, "run", lambda name, cmd: 1 if name == "ruff" else 0)
    assert check.main([]) == 1


def test_run_prints_ok_and_fail(check, capsys):
    import sys

    assert check.run("good", [sys.executable, "-c", "pass"]) == 0
    assert check.run("bad", [sys.executable, "-c", "raise SystemExit(3)"]) == 3
    out = capsys.readouterr().out
    assert "ok good" in out and "FAIL bad (exit 3)" in out
