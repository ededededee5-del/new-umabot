"""The guardrails' post hook formats only this repo's files and its worktrees', never another repo's (owner, 2026-11-30).

Without its own ruff config, ruff's defaults rewrote 1,700 lines of Studio's tests when a session in this repo edited
them (2026-11-28)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("guardrails", ROOT / ".claude" / "hooks" / "guardrails.py")
gr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gr)


def _record(monkeypatch, root: Path) -> list[tuple[str, str]]:
    calls: list[tuple[str, str]] = []
    monkeypatch.setattr(gr, "ROOT", root)
    monkeypatch.setattr(gr, "_to_lf", lambda path, repo: calls.append(("lf", Path(path).name)))
    monkeypatch.setattr(gr, "_ruff", lambda repo, files, fix: calls.append(("ruff", Path(files[0]).name)) or "")
    return calls


def test_another_repos_file_is_left_alone(tmp_path, monkeypatch):
    mine, other = tmp_path / "umabot", tmp_path / "Studio"
    for repo in (mine, other):
        (repo / ".git").mkdir(parents=True)
    studio_file = other / "x.py"
    studio_file.write_text("x=1\n", encoding="utf-8")
    calls = _record(monkeypatch, mine)

    gr.post({"tool_input": {"file_path": str(studio_file)}})

    assert calls == []


def test_this_repos_and_its_worktrees_files_are_still_formatted(tmp_path, monkeypatch):
    mine = tmp_path / "umabot"
    (mine / ".git").mkdir(parents=True)
    worktree = mine / ".claude" / "worktrees" / "w1"
    worktree.mkdir(parents=True)
    (worktree / ".git").write_text("gitdir: elsewhere\n", encoding="utf-8")
    for f in (mine / "a.py", worktree / "b.py"):
        f.write_text("x=1\n", encoding="utf-8")
    calls = _record(monkeypatch, mine)

    gr.post({"tool_input": {"file_path": str(mine / "a.py")}})
    gr.post({"tool_input": {"file_path": str(worktree / "b.py")}})

    assert calls == [("lf", "a.py"), ("ruff", "a.py"), ("lf", "b.py"), ("ruff", "b.py")]
