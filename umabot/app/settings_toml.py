"""Read and flip the bot's `dry_run` permission in config/settings.toml without touching anything else in the file."""
from __future__ import annotations

import re
import tomllib
from pathlib import Path

_LINE = re.compile(r"^(\s*dry_run\s*=\s*)(true|false)(.*)$", re.IGNORECASE)


def read_dry_run(path: Path) -> bool:
    try:
        return bool(tomllib.loads(Path(path).read_text(encoding="utf-8")).get("dry_run", True))
    except (OSError, ValueError):
        return True  # unreadable means dry: the safe side


def set_dry_run(path: Path, value: bool) -> None:
    path = Path(path)
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    word = "true" if value else "false"
    for i, line in enumerate(lines):
        m = _LINE.match(line)
        if m:
            lines[i] = f"{m.group(1)}{word}{m.group(3)}"
            break
    else:
        lines.insert(0, f"dry_run = {word}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
