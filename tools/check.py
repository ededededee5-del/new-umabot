"""Run every quality gate: ruff, ruff format, mypy and pytest. Exit 0 only when all pass.

Usage: .venv/Scripts/uv run python tools/check.py [--fast]   (--fast skips mypy)
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(name: str, cmd: list[str]) -> int:
    code = subprocess.run(cmd, cwd=ROOT, check=False).returncode
    print(f"ok {name}" if code == 0 else f"FAIL {name} (exit {code})", flush=True)
    return code


def main(argv: list[str]) -> int:
    py = sys.executable
    stages: list[tuple[str, list[str]]] = [
        ("ruff", [py, "-m", "ruff", "check", "."]),
        ("format", [py, "-m", "ruff", "format", "--check", "."]),
    ]
    if "--fast" not in argv:
        stages.append(("mypy", [py, "-m", "mypy"]))
    stages.append(("pytest", [py, "-B", "-m", "pytest", "-q"]))
    failed = [name for name, cmd in stages if run(name, cmd) != 0]
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
