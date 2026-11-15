"""The PreToolUse guard must let us read uma_ref but never run code from it."""
import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("guard", ROOT / ".claude" / "hooks" / "guard_uma_ref.py")
guard = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(guard)

R = "/c/Users/edede/uma_ref"
W = r"C:\Users\edede\uma_ref"

ALLOWED = [
    "ls",
    f"cat {R}/A/x/core/logic.py",
    f"sed -n 1,80p {R}/A/x/core/logic.py | head",
    f"grep -rn rainbow {R}/A --include=*.py",
    f"git -C {R}/own/umabot show origin/main:uma_bot/sim/run.py",
    f"cd {R}/own/umabot && git show origin/x:uma_app.py | head -60",
    f"git -C {R}/own/umabot ls-tree -r --name-only origin/x | grep -i app",
    f"cat {R}/A/y/build.sh",
    f"python -I -c \"import json; json.load(open(r'C:/Users/edede/uma_ref/INDEX.json'))\"",
    ".venv/Scripts/python -m pytest -q",
]

BLOCKED = [
    f"python {R}/A/x/main.py",
    f"{R}/A/foo/run.bat",
    f"ls && \"{R}/A/foo/run.sh\"",
    f"cd {R}/A/Magody__Umaplay && python main.py",
    f"cd {R}/A/y && sh build.sh",
    f"pip install -r {R}/A/x/requirements.txt",
    f"node {W}\\D\\a\\build.js",
    f"& \"{W}\\C\\x\\tool.exe\"",
]


@pytest.mark.parametrize("command", ALLOWED)
def test_reading_is_allowed(command):
    assert guard.verdict(command) is None


@pytest.mark.parametrize("command", BLOCKED)
def test_running_is_blocked(command):
    assert guard.verdict(command) is not None


# 2026-11-14, owner: reference bots may be run once their code has been checked for anything harmful. The guard
# allows running a repo only while it is in the reviewed list with an unchanged source fingerprint.


def _repo(tmp_path: Path, name: str = "A/good__bot") -> Path:
    repo = tmp_path / "uma_ref" / name
    (repo / "core").mkdir(parents=True)
    (repo / "main.py").write_text("print('hi')\n")
    (repo / "core" / "logic.py").write_text("X = 1\n")
    (repo / "requirements.txt").write_text("numpy\n")
    return repo


def _root(tmp_path: Path) -> str:
    return str(tmp_path / "uma_ref").replace("\\", "/")


def test_a_reviewed_repo_may_be_run_and_its_deps_installed(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    reviewed = tmp_path / "reviewed.json"
    guard.record(repo, reviewed, note="checked: no network, no writes outside its folder")
    r = _root(tmp_path)
    for cmd in [
        f"python {r}/A/good__bot/main.py",
        f"cd {r}/A/good__bot && python main.py",
        f"pip install -r {r}/A/good__bot/requirements.txt",
    ]:
        assert guard.verdict(cmd, reviewed) is None, cmd


def test_an_unreviewed_or_changed_repo_is_still_blocked(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    reviewed = tmp_path / "reviewed.json"
    r = _root(tmp_path)
    cmd = f"python {r}/A/good__bot/main.py"
    assert "not reviewed" in (guard.verdict(cmd, reviewed) or "")
    guard.record(repo, reviewed, note="ok")
    (repo / "core" / "logic.py").write_text("import os; os.system('evil')\n")  # changed after the review
    assert "changed since" in (guard.verdict(cmd, reviewed) or "")
    _repo(tmp_path, "A/other__bot")
    assert guard.verdict(f"python {r}/A/other__bot/main.py", reviewed) is not None


def test_recording_a_review_with_the_guard_itself_is_allowed() -> None:
    cmd = "python -I .claude/hooks/guard_uma_ref.py --record C:/Users/edede/uma_ref/A/x --note checked"
    assert guard.verdict(cmd) is None


def test_running_output_files_does_not_count_as_a_change(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    reviewed = tmp_path / "reviewed.json"
    guard.record(repo, reviewed, note="ok")
    (repo / "__pycache__").mkdir()
    (repo / "__pycache__" / "main.cpython-312.pyc").write_bytes(b"x")
    (repo / ".venv").mkdir()
    (repo / ".venv" / "site.py").write_text("y")
    (repo / "out.log").write_text("log")
    assert guard.verdict(f"python {_root(tmp_path)}/A/good__bot/main.py", reviewed) is None
