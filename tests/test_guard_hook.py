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
