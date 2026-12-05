"""Vault log: every change Claude makes lands in the Obsidian vault, linked, so the graph grows (owner, 2026-11-26).

Standard library only; meant to run as a Claude Code hook (`python -I tools/vault_log.py <mode>`, hook JSON on stdin):

    post     PostToolUse (Edit, Write, MultiEdit, NotebookEdit, Bash, PowerShell): append the changed file, or a fresh
             `git commit`, to today's log `docs/notes/changes/YYYY-MM-DD.md` (created with properties, linked from the
             Changes hub and to the previous day, so the days form a chain in the graph)
    stop     Stop: once per turn, ask for a change note (`docs/notes/changes/YYYY-MM-DD-<slug>.md`, from
             `docs/templates/Change.md`) when this session changed files other than notes since its last change note.
             Only files in this repo count: another repo's files (Studio) are logged but keep their own log
    session  SessionStart: remind Claude that the vault is its second brain and list the latest change notes

The log always lands in the main checkout's vault, also from a worktree session. A hook failure never stops the work:
every mode swallows its own errors. Files changed by shell commands (sed, scripts) are not seen; commits are.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

CHANGES = Path("docs") / "notes" / "changes"
NOTES = Path("docs") / "notes"
MEMORY = NOTES / "claude-memory"
DAY = re.compile(r"^\d{4}-\d{2}-\d{2}\.md$")
CHANGE_NOTE = re.compile(r"^\d{4}-\d{2}-\d{2}-.+\.md$")
GIT_COMMIT = re.compile(r"\bgit\b[^|;&\n]*\bcommit\b")
SCRATCH = re.compile(r"appdata/+local/+temp/+claude/", re.IGNORECASE)  # as .claude/hooks/guardrails.py
STATE = Path(os.environ.get("TEMP") or os.environ.get("TMP") or "/tmp") / "umabot-vault-log"


# --- where things are -------------------------------------------------------------------------------------------
def find_vault(cwd: str | None) -> Path:
    """The main checkout (the owner's vault), also when Claude works in a worktree."""
    start = cwd or os.environ.get("CLAUDE_PROJECT_DIR") or str(Path(__file__).resolve().parents[1])
    try:
        common = subprocess.run(
            ["git", "-C", start, "rev-parse", "--path-format=absolute", "--git-common-dir"],
            check=False,
            capture_output=True,
            text=True,
            timeout=5,
        ).stdout.strip()
        if common:
            return Path(common).parent
    except (OSError, subprocess.TimeoutExpired):
        pass
    return Path(start)


def studio_copies() -> Path:
    """Where Studio (the owner's agent-team app) keeps a mission's isolated copy: `<STUDIO_HOME>/worktrees`."""
    return Path(os.environ.get("STUDIO_HOME") or Path.home() / ".studio") / "worktrees"


def in_studio_copy(path: str | Path | None) -> bool:
    """A Studio mission works in its own copy until the owner presses Apply. Logging from there would write into the
    owner's real folder, and the Stop block would take over the Lead's final report (seen 2026-11-27)."""
    if not path:
        return False
    here = os.path.normcase(os.path.abspath(path))
    root = os.path.normcase(os.path.abspath(studio_copies()))
    return here == root or here.startswith(root + os.sep)


def _inside(path: Path, root: Path) -> Path | None:
    try:
        return path.relative_to(root)
    except ValueError:
        return None


def _vault_rel(vault: Path, path: Path) -> Path | None:
    """`path` as the vault sees it: memory files are reached through the `claude-memory` junction."""
    path = Path(os.path.abspath(path))
    rel = _inside(path, Path(os.path.abspath(vault)))
    if rel is not None:
        return rel
    mem = vault / MEMORY
    if mem.exists():
        try:
            real_mem, real_path = mem.resolve(), path.resolve()
        except OSError:
            return None
        sub = _inside(real_path, real_mem)
        if sub is not None:
            return MEMORY / sub
    return None


def _entry(vault: Path, path: Path) -> tuple[str, str, bool]:
    """(dedup key, Markdown for the log line, whether it is a note edit that needs no change note)."""
    rel = _vault_rel(vault, path)
    if rel is None:
        shown, home = Path(os.path.abspath(path)).as_posix(), Path.home().as_posix()
        if shown.lower().startswith(home.lower() + "/"):
            shown = "~" + shown[len(home) :]
        return path.as_posix(), f"`{shown}`", False
    parts = rel.parts
    if len(parts) > 3 and parts[0] == ".claude" and parts[1] == "worktrees":
        rest = Path(*parts[3:]).as_posix()
        return rel.as_posix(), f"`worktree {parts[2]}: {rest}`", _inside(Path(*parts[3:]), NOTES) is not None
    if any(p.startswith(".") for p in parts):
        return rel.as_posix(), f"`{rel.as_posix()}`", False  # Obsidian hides dot folders: a link would dangle
    label = rel.as_posix()
    for prefix in (CHANGES.as_posix() + "/", NOTES.as_posix() + "/"):
        if label.startswith(prefix):
            short = label[len(prefix) :]
            label = label if short == "README.md" else short  # a bare README.md says nothing
            break
    target = Path(os.path.relpath(vault / rel, vault / CHANGES)).as_posix()
    return rel.as_posix(), f"[{label}]({quote(target)})", _inside(rel, NOTES) is not None


# --- state per session ------------------------------------------------------------------------------------------
def _state_file(state: Path, session: str) -> Path:
    return state / (re.sub(r"[^A-Za-z0-9_-]", "_", session or "unknown") + ".json")


def _load(state: Path, session: str) -> dict:
    try:
        return json.loads(_state_file(state, session).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"logged": [], "pending": []}


def _save(state: Path, session: str, data: dict) -> None:
    state.mkdir(parents=True, exist_ok=True)
    data["logged"] = data["logged"][-2000:]
    _state_file(state, session).write_text(json.dumps(data), encoding="utf-8")


# --- the day log ------------------------------------------------------------------------------------------------
def _day_note(vault: Path, now: datetime) -> Path:
    changes = vault / CHANGES
    changes.mkdir(parents=True, exist_ok=True)
    day = now.strftime("%Y-%m-%d")
    note = changes / f"{day}.md"
    if note.exists():
        return note
    earlier = sorted(p.stem for p in changes.iterdir() if DAY.match(p.name) and p.stem < day)
    prev = f" Previous day: [{earlier[-1]}]({earlier[-1]}.md)." if earlier else ""
    head = (
        f"---\ndate: {day}\ntype: changes\ntags:\n  - changes\n---\n"
        f"# Changes {day}\n\n"
        f"Every file Claude changed on {day}, logged by the vault hook (see [Changes](README.md)).{prev}\n"
        "Change notes (what and why) are the `change note` lines.\n\n## Log\n\n"
    )
    try:
        with note.open("x", encoding="utf-8", newline="\n") as f:
            f.write(head)
    except FileExistsError:
        return note  # another session made it first
    hub = changes / "README.md"
    line = f"- [{day}]({day}.md)\n"
    try:
        text = hub.read_text(encoding="utf-8") if hub.exists() else "# Changes\n\n## Days\n\n"
        if line not in text:
            body = text.rstrip("\n")
            sep = "\n\n" if body.endswith("## Days") else "\n"
            hub.write_text(body + sep + line, encoding="utf-8", newline="\n")
    except OSError:
        pass
    return note


def _append(vault: Path, now: datetime, session: str, text: str) -> None:
    note = _day_note(vault, now)
    with note.open("rb") as f:
        size = f.seek(0, 2)
        last = b"\n"
        if size:
            f.seek(-1, 2)
            last = f.read(1)
    cut = last != b"\n"  # edited by hand, no final newline
    with note.open("a", encoding="utf-8", newline="\n") as f:
        f.write(("\n" if cut else "") + f"- {now:%H:%M} · `{(session or 'unknown')[:8]}` · {text}\n")


def _in_tree(rel: Path | None) -> Path | None:
    """A vault path as its checkout sees it: `.claude/worktrees/<name>/x` is `x` (a worktree's change note is a change
    note: that branch becomes the trunk), any other path is itself."""
    if rel is None:
        return None
    parts = rel.parts
    if len(parts) > 3 and parts[0] == ".claude" and parts[1] == "worktrees":
        return Path(*parts[3:])
    return rel


def log_edit(vault: Path, path: Path, session: str, now: datetime, state: Path) -> None:
    path = Path(path)
    if SCRATCH.search(path.as_posix()):
        return  # session scratchpads and Claude's temp files are working files, not changes
    rel = _vault_rel(vault, path)
    inner = _in_tree(rel)  # where the file sits in its checkout: the main folder's or a worktree's
    if inner is not None and _inside(inner, CHANGES) is not None and not CHANGE_NOTE.match(inner.name):
        return  # the day logs and the hub themselves
    key, link, is_note = _entry(vault, path)
    data = _load(state, session)
    is_change_note = inner is not None and _inside(inner, CHANGES) is not None and CHANGE_NOTE.match(inner.name)
    if is_change_note:
        data["pending"] = []
    elif not is_note and rel is not None:  # another repo (Studio) keeps its own log: logged here, never asked for
        label = key if rel is None else rel.as_posix()
        if label not in data["pending"]:
            data["pending"].append(label)
    tag = f"{now:%Y-%m-%d}|{key}"
    if tag not in data["logged"]:
        data["logged"].append(tag)
        _append(vault, now, session, ("change note " if is_change_note else "edited ") + link)
    _save(state, session, data)


def log_commit(vault: Path, repo: str, session: str, now: datetime, state: Path) -> None:
    """Log the commits of the last 5 minutes not logged yet, oldest first: one command can make several."""
    out = subprocess.run(
        ["git", "-C", repo, "log", "-20", "--format=%h%x09%ct%x09%s"],
        check=False,
        capture_output=True,
        text=True,
        timeout=5,
    ).stdout.strip()
    data = _load(state, session)
    fresh = []
    for line in out.splitlines():
        if line.count("\t") < 2:
            continue
        sha, when, subject = line.split("\t", 2)
        if now.timestamp() - int(when) > 300:
            break  # older than this command: a failed commit leaves HEAD on an old one
        if f"commit|{sha}" not in data["logged"]:
            fresh.append((sha, subject))
    where = Path(repo).name
    for sha, subject in reversed(fresh):
        data["logged"].append(f"commit|{sha}")
        _append(vault, now, session, f"commit `{sha}` {subject} ({where})")
    if fresh:
        _save(state, session, data)


def stop_reason(session: str, state: Path) -> str | None:
    pending = _load(state, session)["pending"]
    if not pending:
        return None
    files = "\n".join(f"- {p}" for p in pending[:15]) + (
        f"\n- ... and {len(pending) - 15} more" if len(pending) > 15 else ""
    )
    return (
        "Vault log: this session changed files since its last change note. Write one now, or update this session's "
        "change note if it covers this work: "
        "docs/notes/changes/YYYY-MM-DD-<slug>.md from docs/templates/Change.md (properties filled), saying what "
        "changed and why, with relative Markdown links to the notes it relates to (spec, milestone, decision, run, "
        "memory) and from at least one of them back to it, so the owner's graph grows. Files:\n" + files
    )


def _title(note: Path) -> str:
    try:
        for line in note.read_text(encoding="utf-8").splitlines():
            if line.startswith("# "):
                return line[2:].strip()
    except OSError:
        pass
    return note.stem


def session_context(vault: Path) -> str:
    changes = vault / CHANGES
    notes = sorted((p for p in changes.glob("*.md") if CHANGE_NOTE.match(p.name)), key=lambda p: p.name, reverse=True)
    latest = "\n".join(f"- {_title(p)}: {(CHANGES / p.name).as_posix()}" for p in notes[:5]) or "- (none yet)"
    return (
        f"Second brain: the Obsidian vault at {vault} (Home.md is its start page). Before starting a task, search the "
        "vault for its topic (Grep over docs/ and Home.md) and read the related notes, decisions and change notes; "
        "write what you learn back into notes. Every file you change is logged to docs/notes/changes/<day>.md by the "
        "vault hook. After each task, write a change note docs/notes/changes/YYYY-MM-DD-<slug>.md from "
        "docs/templates/Change.md, linking the notes it relates to with relative Markdown links (the Stop hook asks "
        "for it). Latest change notes:\n" + latest
    )


# --- install (the owner runs this: the guardrails keep .claude/settings.json the owner's to change) ---------------
def _hook(mode: str, timeout: int, status: str) -> dict:
    cmd = f'python -I "$CLAUDE_PROJECT_DIR/tools/vault_log.py" {mode}'
    return {"type": "command", "command": cmd, "timeout": timeout, "statusMessage": status}


HOOKS = {
    "PostToolUse": {
        "matcher": "Edit|Write|MultiEdit|NotebookEdit|Bash|PowerShell",
        "hooks": [_hook("post", 10, "Logging the change to the vault")],
    },
    "Stop": {"hooks": [_hook("stop", 10, "Checking for a change note")]},
    "SessionStart": {"hooks": [_hook("session", 10, "Loading the vault's latest change notes")]},
}


def install(settings: Path) -> list[str]:
    """Add the vault hooks to a settings file, keeping everything in it; returns the events added."""
    data = json.loads(settings.read_text(encoding="utf-8")) if settings.exists() else {}
    hooks = data.setdefault("hooks", {})
    added = []
    for event, entry in HOOKS.items():
        mode = entry["hooks"][0]["command"].rsplit(" ", 1)[1]
        mine = f'tools/vault_log.py" {mode}'
        have = any(mine in h.get("command", "") for e in hooks.get(event, []) for h in e.get("hooks", []))
        if not have:
            hooks.setdefault(event, []).append(json.loads(json.dumps(entry)))
            added.append(event)
    if added:
        settings.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")
    return added


# --- hook entry -------------------------------------------------------------------------------------------------
def run(mode: str, data: dict, *, vault: Path | None = None, state: Path | None = None, now: datetime | None = None):
    """Do one hook event; returns what to print on stdout, or None."""
    try:
        data = data if isinstance(data, dict) else {}
        session = str(data.get("session_id") or "unknown")
        vault = vault or find_vault(data.get("cwd"))
        state = state or STATE
        now = now or datetime.now()
        inp = data.get("tool_input") or {}
        studio = in_studio_copy(data.get("cwd"))  # Studio missions keep their own log (mission notes, feed)
        if mode == "post":
            tool = data.get("tool_name", "")
            if tool in ("Bash", "PowerShell"):
                if GIT_COMMIT.search(str(inp.get("command", ""))) and not studio:
                    log_commit(vault, str(data.get("cwd") or vault), session, now, state)
                return None
            path = inp.get("file_path") or inp.get("notebook_path")
            if path and not studio and not in_studio_copy(str(path)):
                log_edit(vault, Path(str(path)), session, now, state)
            return None
        if mode == "stop":
            if data.get("stop_hook_active") or studio:
                return None  # already blocked once this turn: never loop
            reason = stop_reason(session, state)
            return json.dumps({"decision": "block", "reason": reason}) if reason else None
        if mode == "session":
            ctx = session_context(vault)
            return json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": ctx}})
    except Exception as exc:
        print(f"vault_log {mode}: {exc!r}", file=sys.stderr)
    return None


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "install":
        settings = Path(__file__).resolve().parents[1] / ".claude" / "settings.json"
        added = install(settings)
        print(
            f"Added the vault hooks to {settings}: {', '.join(added)}" if added else "The vault hooks are already in."
        )
        return
    try:
        data = json.load(sys.stdin)
    except ValueError:
        data = {}
    out = run(mode, data)
    if out:
        print(out)


if __name__ == "__main__":
    main()
