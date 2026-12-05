"""The vault log hook: every change Claude makes lands in the Obsidian vault as a linked note (owner, 2026-11-26)."""

from __future__ import annotations

import importlib.util
import json
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("vault_log", ROOT / "tools" / "vault_log.py")
vl = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vl)

NOW = datetime(2026, 11, 26, 14, 3)


def _vault(tmp_path: Path) -> Path:
    vault = tmp_path / "vault"
    (vault / "docs" / "notes" / "changes").mkdir(parents=True)
    (vault / "docs" / "notes" / "changes" / "README.md").write_text("# Changes\n\n## Days\n\n", encoding="utf-8")
    (vault / "tools").mkdir()
    return vault


def _log(vault: Path, day: str = "2026-11-26") -> str:
    return (vault / "docs" / "notes" / "changes" / f"{day}.md").read_text(encoding="utf-8")


def test_an_edit_creates_the_day_note_with_properties_and_a_relative_link(tmp_path):
    vault, state = _vault(tmp_path), tmp_path / "state"
    vl.log_edit(vault, vault / "tools" / "x.py", "abcdef123456", NOW, state)

    text = _log(vault)
    assert text.startswith("---\ndate: 2026-11-26\ntype: changes\n")
    assert "[tools/x.py](../../../tools/x.py)" in text
    assert "14:03" in text and "abcdef12" in text
    hub = (vault / "docs" / "notes" / "changes" / "README.md").read_text(encoding="utf-8")
    assert "- [2026-11-26](2026-11-26.md)" in hub


def test_the_day_note_links_the_previous_day_so_the_graph_is_a_chain(tmp_path):
    vault, state = _vault(tmp_path), tmp_path / "state"
    vl.log_edit(vault, vault / "tools" / "x.py", "s1", datetime(2026, 11, 24, 9, 0), state)
    vl.log_edit(vault, vault / "tools" / "x.py", "s1", NOW, state)

    assert "[2026-11-24](2026-11-24.md)" in _log(vault)


def test_the_same_file_twice_in_one_session_and_day_is_logged_once(tmp_path):
    vault, state = _vault(tmp_path), tmp_path / "state"
    for _ in range(3):
        vl.log_edit(vault, vault / "tools" / "x.py", "s1", NOW, state)
    vl.log_edit(vault, vault / "tools" / "x.py", "s2", NOW, state)

    assert _log(vault).count("[tools/x.py]") == 2


def test_memory_files_link_through_the_vault_junction(tmp_path):
    vault, state = _vault(tmp_path), tmp_path / "state"
    memory = vault / "docs" / "notes" / "claude-memory"
    memory.mkdir()
    vl.log_edit(vault, memory / "umabot-progress.md", "s1", NOW, state)

    assert "[claude-memory/umabot-progress.md](../claude-memory/umabot-progress.md)" in _log(vault)


def test_files_outside_the_vault_and_in_worktrees_are_named_not_linked(tmp_path):
    vault, state = _vault(tmp_path), tmp_path / "state"
    vl.log_edit(vault, tmp_path / "elsewhere" / "register.tsx", "s1", NOW, state)
    vl.log_edit(vault, vault / ".claude" / "worktrees" / "m7" / "a.py", "s1", NOW, state)

    text = _log(vault)
    shown = (tmp_path / "elsewhere" / "register.tsx").as_posix()
    home = Path.home().as_posix()
    if shown.lower().startswith(home.lower() + "/"):
        shown = "~" + shown[len(home) :]
    assert f"`{shown}`" in text
    assert "`worktree m7: a.py`" in text
    assert "register.tsx](" not in text and "a.py](" not in text


def test_files_outside_the_vault_are_logged_but_never_ask_for_a_change_note(tmp_path):
    """Another repo (Studio) keeps its own log: its edits show in the day log, but the Stop hook must not stop every
    turn of a long Studio run to ask for an umabot change note (owner, 2026-11-30)."""
    vault, state = _vault(tmp_path), tmp_path / "state"
    vl.log_edit(vault, tmp_path / "Studio" / "studio" / "runner.py", "s1", NOW, state)

    assert "runner.py`" in _log(vault)
    assert vl.stop_reason("s1", state) is None

    vl.log_edit(vault, vault / "tools" / "x.py", "s1", NOW, state)  # an umabot file still asks
    reason = vl.stop_reason("s1", state)
    assert reason is not None and "tools/x.py" in reason and "runner.py" not in reason


def test_a_day_log_edited_by_hand_without_a_final_newline_keeps_one_entry_per_line(tmp_path):
    vault, state = _vault(tmp_path), tmp_path / "state"
    vl.log_edit(vault, vault / "tools" / "x.py", "s1", NOW, state)
    day = vault / "docs" / "notes" / "changes" / "2026-11-26.md"
    day.write_text(day.read_text(encoding="utf-8").rstrip("\n"), encoding="utf-8")
    vl.log_edit(vault, vault / "tools" / "y.py", "s1", NOW, state)

    lines = _log(vault).split("## Log\n\n")[1].splitlines()
    assert len(lines) == 2
    assert lines[0].endswith("(../../../tools/x.py)")
    assert lines[1].startswith("- 14:03") and lines[1].endswith("(../../../tools/y.py)")


def test_entries_in_a_normal_day_log_have_no_blank_lines_between_them(tmp_path):
    vault, state = _vault(tmp_path), tmp_path / "state"
    vl.log_edit(vault, vault / "tools" / "x.py", "s1", NOW, state)
    vl.log_edit(vault, vault / "tools" / "y.py", "s1", NOW, state)

    assert _log(vault).split("## Log\n\n")[1].count("\n\n") == 0


def test_session_scratch_files_are_not_changes(tmp_path):
    vault, state = _vault(tmp_path), tmp_path / "state"
    scratch = Path.home() / "AppData" / "Local" / "Temp" / "claude" / "abc" / "sess" / "scratchpad" / "msg.txt"
    vl.log_edit(vault, scratch, "s1", NOW, state)

    assert not (vault / "docs" / "notes" / "changes" / "2026-11-26.md").exists()
    assert vl.stop_reason("s1", state) is None


def test_a_change_note_written_in_a_worktree_counts(tmp_path):
    # 2026-11-26: a change note written in .claude/worktrees/<name>/docs/notes/changes/ (the branch that becomes the
    # trunk) was taken for a code edit, so the Stop hook kept asking for a change note that was already there
    vault, state = _vault(tmp_path), tmp_path / "state"
    wt = vault / ".claude" / "worktrees" / "m7" / "docs"
    vl.log_edit(vault, wt.parent / "CLAUDE.md", "s1", NOW, state)
    assert vl.stop_reason("s1", state) is not None
    vl.log_edit(vault, wt / "notes" / "changes" / "2026-11-26-tidy.md", "s1", NOW, state)
    assert vl.stop_reason("s1", state) is None
    assert "change note `worktree m7: docs/notes/changes/2026-11-26-tidy.md`" in _log(vault)


def test_writing_the_day_log_itself_is_not_logged(tmp_path):
    vault, state = _vault(tmp_path), tmp_path / "state"
    vl.log_edit(vault, vault / "tools" / "x.py", "s1", NOW, state)
    before = _log(vault)
    vl.log_edit(vault, vault / "docs" / "notes" / "changes" / "2026-11-26.md", "s1", NOW, state)

    assert _log(vault) == before


def test_stop_asks_for_a_change_note_after_a_code_edit_and_not_after_one(tmp_path):
    vault, state = _vault(tmp_path), tmp_path / "state"
    vl.log_edit(vault, vault / "tools" / "x.py", "s1", NOW, state)

    reason = vl.stop_reason("s1", state)
    assert reason is not None and "tools/x.py" in reason and "docs/templates/Change.md" in reason

    vl.log_edit(vault, vault / "docs" / "notes" / "changes" / "2026-11-26-vault-log.md", "s1", NOW, state)
    assert vl.stop_reason("s1", state) is None
    assert "[2026-11-26-vault-log.md](2026-11-26-vault-log.md)" in _log(vault)


def test_note_and_memory_edits_alone_need_no_change_note(tmp_path):
    vault, state = _vault(tmp_path), tmp_path / "state"
    (vault / "docs" / "notes" / "claude-memory").mkdir()
    vl.log_edit(vault, vault / "docs" / "notes" / "inbox.md", "s1", NOW, state)
    vl.log_edit(vault, vault / "docs" / "notes" / "claude-memory" / "m.md", "s1", NOW, state)

    assert vl.stop_reason("s1", state) is None


def test_stop_never_blocks_twice_in_a_row(tmp_path):
    vault, state = _vault(tmp_path), tmp_path / "state"
    vl.log_edit(vault, vault / "tools" / "x.py", "s1", NOW, state)
    out = vl.run("stop", {"session_id": "s1", "stop_hook_active": True}, vault=vault, state=state, now=NOW)

    assert out is None


def test_stop_output_is_a_block_decision(tmp_path):
    vault, state = _vault(tmp_path), tmp_path / "state"
    vl.log_edit(vault, vault / "tools" / "x.py", "s1", NOW, state)
    out = vl.run("stop", {"session_id": "s1"}, vault=vault, state=state, now=NOW)

    assert out is not None and json.loads(out)["decision"] == "block"


def test_post_mode_reads_the_tool_payload(tmp_path):
    vault, state = _vault(tmp_path), tmp_path / "state"
    payload = {"session_id": "s1", "tool_name": "Edit", "tool_input": {"file_path": str(vault / "tools" / "y.py")}}
    vl.run("post", payload, vault=vault, state=state, now=NOW)

    assert "[tools/y.py]" in _log(vault)


def test_session_context_lists_the_latest_change_notes_and_the_rules(tmp_path):
    vault = _vault(tmp_path)
    changes = vault / "docs" / "notes" / "changes"
    (changes / "2026-11-25-a.md").write_text("---\ntype: change\n---\n# Fixed the stall\n", encoding="utf-8")
    (changes / "2026-11-26-b.md").write_text("---\ntype: change\n---\n# Vault log hook\n", encoding="utf-8")
    out = json.loads(vl.run("session", {}, vault=vault, state=tmp_path / "s", now=NOW) or "{}")

    ctx = out["hookSpecificOutput"]["additionalContext"]
    assert ctx.index("Vault log hook") < ctx.index("Fixed the stall")
    assert "second brain" in ctx.lower()


def _studio_copy(tmp_path: Path, monkeypatch) -> Path:
    """A Studio mission's isolated copy: `<STUDIO_HOME>/worktrees/<project>/<run>` (Studio 1.4, owner's app)."""
    home = tmp_path / "studio-home"
    monkeypatch.setenv("STUDIO_HOME", str(home))
    copy = home / "worktrees" / "umabot" / "20261127-173204-c98b"
    (copy / "tools").mkdir(parents=True)
    return copy


def test_edits_in_a_studio_copy_stay_out_of_the_owners_folder(tmp_path, monkeypatch):
    vault, state = _vault(tmp_path), tmp_path / "state"
    copy = _studio_copy(tmp_path, monkeypatch)
    payload = {
        "session_id": "s1",
        "cwd": str(copy),
        "tool_name": "Edit",
        "tool_input": {"file_path": str(copy / "tools" / "y.py")},
    }
    vl.run("post", payload, vault=vault, state=state, now=NOW)

    assert not (vault / "docs" / "notes" / "changes" / "2026-11-26.md").exists()


def test_a_studio_mission_is_never_asked_for_a_change_note(tmp_path, monkeypatch):
    vault, state = _vault(tmp_path), tmp_path / "state"
    copy = _studio_copy(tmp_path, monkeypatch)
    vl.log_edit(vault, vault / "tools" / "x.py", "s1", NOW, state)  # pending, as if edited before
    out = vl.run("stop", {"session_id": "s1", "cwd": str(copy)}, vault=vault, state=state, now=NOW)

    assert out is None


def test_a_commit_in_a_studio_copy_is_not_logged(tmp_path, monkeypatch):
    vault, state = _vault(tmp_path), tmp_path / "state"
    copy = _studio_copy(tmp_path, monkeypatch)
    calls = []
    monkeypatch.setattr(vl, "log_commit", lambda *a, **k: calls.append(a))
    payload = {"session_id": "s1", "cwd": str(copy), "tool_name": "Bash", "tool_input": {"command": "git commit -m x"}}
    vl.run("post", payload, vault=vault, state=state, now=NOW)

    assert calls == []


def test_a_normal_session_still_logs_and_asks_with_studio_installed(tmp_path, monkeypatch):
    vault, state = _vault(tmp_path), tmp_path / "state"
    _studio_copy(tmp_path, monkeypatch)
    payload = {
        "session_id": "s1",
        "cwd": str(vault),
        "tool_name": "Edit",
        "tool_input": {"file_path": str(vault / "tools" / "y.py")},
    }
    vl.run("post", payload, vault=vault, state=state, now=NOW)
    out = vl.run("stop", {"session_id": "s1", "cwd": str(vault)}, vault=vault, state=state, now=NOW)

    assert "[tools/y.py]" in _log(vault)
    assert out is not None and json.loads(out)["decision"] == "block"


def test_a_broken_payload_never_raises(tmp_path):
    vault = _vault(tmp_path)
    for mode in ("post", "stop", "session", "nonsense"):
        vl.run(mode, {"tool_input": None}, vault=vault, state=tmp_path / "s", now=NOW)


def test_a_fresh_git_commit_is_logged_once_and_a_failed_one_not_at_all(tmp_path):
    import subprocess

    vault, state, repo = _vault(tmp_path), tmp_path / "state", tmp_path / "repo"
    repo.mkdir()
    git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run([*git, "init", "-q"], check=True)
    (repo / "a.txt").write_text("a", encoding="utf-8")
    subprocess.run([*git, "add", "a.txt"], check=True)
    subprocess.run([*git, "commit", "-q", "-m", "feat: first"], check=True)
    payload = {"session_id": "s1", "tool_name": "Bash", "cwd": str(repo), "tool_input": {"command": "git commit -m x"}}

    vl.run("post", payload, vault=vault, state=state, now=datetime.now())
    vl.run("post", payload, vault=vault, state=state, now=datetime.now())
    text = _log(vault, datetime.now().strftime("%Y-%m-%d"))
    assert text.count("feat: first") == 1

    later = datetime.fromtimestamp(datetime.now().timestamp() + 3600)
    vl.run("post", {**payload, "session_id": "s2"}, vault=vault, state=state, now=later)
    assert not (vault / "docs" / "notes" / "changes" / f"{later:%Y-%m-%d}.md").exists() or "s2" not in _log(
        vault, later.strftime("%Y-%m-%d")
    )


def test_two_commits_in_one_command_are_both_logged_oldest_first(tmp_path):
    import subprocess

    vault, state, repo = _vault(tmp_path), tmp_path / "state", tmp_path / "repo"
    repo.mkdir()
    git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run([*git, "init", "-q"], check=True)
    for name in ("a", "b"):
        (repo / name).write_text(name, encoding="utf-8")
        subprocess.run([*git, "add", name], check=True)
        subprocess.run([*git, "commit", "-q", "-m", f"feat: {name}"], check=True)
    payload = {"session_id": "s1", "tool_name": "Bash", "cwd": str(repo), "tool_input": {"command": "git commit -m b"}}

    vl.run("post", payload, vault=vault, state=state, now=datetime.now())
    text = _log(vault, datetime.now().strftime("%Y-%m-%d"))
    assert 0 < text.index("feat: a") < text.index("feat: b")


def test_labels_say_which_readme_and_home_paths_are_shortened(tmp_path):
    vault, state = _vault(tmp_path), tmp_path / "state"
    vl.log_edit(vault, vault / "docs" / "notes" / "README.md", "s1", NOW, state)
    vl.log_edit(vault, Path.home() / "somewhere" / "x.ts", "s1", NOW, state)

    text = _log(vault)
    assert "[docs/notes/README.md](../README.md)" in text
    assert "`~/somewhere/x.ts`" in text
    hub = (vault / "docs" / "notes" / "changes" / "README.md").read_text(encoding="utf-8")
    assert "## Days\n\n- [2026-11-26](2026-11-26.md)" in hub


def test_install_merges_the_three_hooks_once_and_keeps_existing_settings(tmp_path):
    settings = tmp_path / "settings.json"
    before = json.loads((ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
    for event in list(before.get("hooks", {})):  # the real file has them since the owner's install: start without
        kept = [e for e in before["hooks"][event] if not any("vault_log" in h["command"] for h in e["hooks"])]
        if kept:
            before["hooks"][event] = kept
        else:
            del before["hooks"][event]
    settings.write_text(json.dumps(before, indent=2), encoding="utf-8")

    assert vl.install(settings) == ["PostToolUse", "Stop", "SessionStart"]
    assert vl.install(settings) == []

    after = json.loads(settings.read_text(encoding="utf-8"))
    assert after["permissions"] == before["permissions"]
    for event, entries in before["hooks"].items():
        assert after["hooks"][event][: len(entries)] == entries
    cmds = [h["command"] for e in after["hooks"]["Stop"] for h in e["hooks"]]
    assert cmds[-1] == 'python -I "$CLAUDE_PROJECT_DIR/tools/vault_log.py" stop'
