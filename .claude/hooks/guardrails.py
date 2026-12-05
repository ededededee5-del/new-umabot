"""Claude Code guardrails for UmaBot (/uma setup, proposed 2026-11-25). Standard library only.

One script, four hook events (the mode is the first argument; the hook JSON arrives on stdin):

    pre     PreToolUse (Bash, PowerShell, Edit, Write, MultiEdit): deny or ask on dangerous actions
    post    PostToolUse (Edit, Write, MultiEdit): LF line endings, ruff format, ruff check --fix on the changed file
    stop    Stop: ruff on every changed Python file (main checkout and .claude/worktrees); block once if it fails
    notify  Notification: Windows toast, plus the Discord webhook from config/app_live.yaml when one is set

Never touches the game, the account or the network beyond the owner's own webhook.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

ROOT = Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path(__file__).resolve().parents[2])
VENV_PY = ROOT / ".venv" / "Scripts" / "python.exe"
SCRATCH = re.compile(r"appdata[\\/]+local[\\/]+temp[\\/]+claude", re.IGNORECASE)  # session scratchpads: fine to clean
TEXT_EXT = {".py", ".yaml", ".yml", ".toml", ".md", ".json", ".txt", ".jsonl", ".cfg", ".ini", ".rs"}

# --- pre: what is denied or asked ------------------------------------------------------------------------------
FORCE_PUSH = re.compile(
    r"\bgit\b[^|;&\n]*\bpush\b[^|;&\n]*(\s--force(-with-lease|-if-includes)?\b|\s-[a-zA-Z]*f\b|\s\+\S)"
)
ANY_PUSH = re.compile(r"\bgit\b[^|;&\n]*\bpush\b")
BRANCH_DELETE = re.compile(
    r"\bgit\b[^|;&\n]*\bbranch\b[^|;&\n]*\s(-d|-D|--delete)\b|\bgit\b[^|;&\n]*\bpush\b[^|;&\n]*\s(--delete|:\S)"
)
TEST_PATH = re.compile(r"(^|[\s'\"/\\])tests[\\/]", re.IGNORECASE)
DELETE_CMD = re.compile(r"(^|[\s;&|(])(rm|del|erase|rmdir|rd|remove-item|ri|git\s+rm)\b", re.IGNORECASE)
RECURSIVE_RM = re.compile(
    r"(^|[\s;&|(])rm\s+(-[a-zA-Z]*[rR][a-zA-Z]*|--recursive)\b|remove-item\b[^|;&\n]*-recurse", re.IGNORECASE
)
GUARDED_CFG = re.compile(r"\.claude[\\/]+(settings(\.local)?\.json|hooks[\\/])", re.IGNORECASE)
SHELL_WRITE = re.compile(
    r">|\bsed\s+-i|\b(set-content|add-content|out-file|copy-item|move-item|remove-item|new-item|cp|mv|rm|del|tee)\b",
    re.IGNORECASE,
)
SKIP_MARKS = re.compile(
    r"pytest\.mark\.(skip|skipif|xfail)\b|pytest\.(skip|xfail)\(|@unittest\.skip|\bxfail\s*=\s*True"
)


def _decide(decision: str, reason: str) -> None:
    print(
        json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": decision,
                    "permissionDecisionReason": reason,
                }
            }
        )
    )
    sys.exit(0)


def _outside_repo(token: str) -> bool:
    t = token.strip("'\"")
    if not t or t.startswith("-") or SCRATCH.search(t):
        return False
    if t in {"/", "~", "*", ".."} or t.startswith(("~", "..", "$HOME", "$env:", "%")):
        return True
    p = Path(t)
    if re.match(r"^/[a-zA-Z]/", t):  # Git Bash /c/... paths
        p = Path(f"{t[1]}:/{t[3:]}")
    if not p.is_absolute():
        return False  # relative paths resolve inside the repo (the hook's cwd is the project)
    try:
        p.resolve().relative_to(ROOT.resolve())
        return False
    except ValueError:
        return True


def pre(data: dict) -> None:
    tool, inp = data.get("tool_name", ""), data.get("tool_input") or {}
    if tool in ("Bash", "PowerShell"):
        cmd = str(inp.get("command", ""))
        if FORCE_PUSH.search(cmd):
            _decide("deny", "Force-push is never allowed here (owner rule). Ask the owner to do it themselves.")
        if BRANCH_DELETE.search(cmd):
            _decide("ask", "Deleting a branch needs the owner's explicit yes.")
        if ANY_PUSH.search(cmd):
            _decide("ask", "Pushing needs the owner's explicit yes for this push.")
        if DELETE_CMD.search(cmd) and TEST_PATH.search(cmd):
            _decide("deny", "Deleting tests is blocked. If a test is wrong, explain why and ask the owner.")
        if RECURSIVE_RM.search(cmd):
            try:
                tokens = shlex.split(cmd, posix=tool == "Bash")
            except ValueError:
                tokens = cmd.split()
            if any(_outside_repo(t) for t in tokens):
                _decide("deny", "Recursive delete outside the repo (or of ~, /, ..) is blocked.")
        if GUARDED_CFG.search(cmd) and SHELL_WRITE.search(cmd):
            _decide("deny", "Claude settings and hooks are the owner's to change: show the change and ask.")
        return
    if tool in ("Edit", "Write", "MultiEdit", "NotebookEdit"):
        path = str(inp.get("file_path") or inp.get("notebook_path") or "")
        if GUARDED_CFG.search(path):
            _decide("deny", "Claude settings and hooks are the owner's to change: show the change and ask.")
        if not TEST_PATH.search("/" + path.replace("\\", "/")):
            return
        if tool == "Write":
            new = str(inp.get("content", ""))
            try:
                old = Path(path).read_text(encoding="utf-8")
            except OSError:
                old = ""
        else:
            edits = inp.get("edits") or [inp]
            old = "".join(str(e.get("old_string", "")) for e in edits)
            new = "".join(str(e.get("new_string", "")) for e in edits)
        if len(SKIP_MARKS.findall(new)) > len(SKIP_MARKS.findall(old)):
            _decide("deny", "Adding skip/xfail to a test is blocked. If the test is wrong, explain why and ask.")
        if len(re.findall(r"\bassert\b", old)) > len(re.findall(r"\bassert\b", new)):
            _decide("ask", "This edit removes test asserts. Confirm it is not loosening a test to get a pass.")


# --- post and stop: formatting and lint --------------------------------------------------------------------------
def _repo_of(path: Path) -> Path | None:
    for parent in [path, *path.parents]:
        if (parent / ".git").exists():
            return parent
    return None


def _ours(repo: Path) -> bool:
    """This repo or one of its worktrees (`.claude/worktrees/*`). Another repo's files (Studio) are never touched:
    without its own ruff config, ruff's defaults rewrote 1,700 lines of Studio's tests (2026-11-28)."""
    try:
        repo.resolve().relative_to(ROOT.resolve())
        return True
    except ValueError:
        return False


def _to_lf(path: Path, repo: Path) -> None:
    if path.suffix.lower() not in TEXT_EXT or not path.is_file():
        return
    rel = path.resolve().relative_to(repo.resolve()).as_posix()
    eol = subprocess.run(
        ["git", "-C", str(repo), "ls-files", "--eol", "--", rel], check=False, capture_output=True, text=True
    ).stdout
    if eol.startswith("i/crlf"):
        return  # the repo keeps this one in CRLF
    raw = path.read_bytes()
    if b"\r\n" in raw:
        path.write_bytes(raw.replace(b"\r\n", b"\n"))


def _ruff(repo: Path, files: list[str], fix: bool) -> str:
    if not files or not VENV_PY.exists():
        return ""
    py = str(VENV_PY)
    if fix:
        subprocess.run([py, "-m", "ruff", "format", "-q", *files], cwd=repo, check=False, capture_output=True)
        # F401 left alone mid-task: an import added one edit before its first use must survive; the Stop gate checks it
        res = subprocess.run(
            [py, "-m", "ruff", "check", "--fix", "--extend-ignore", "F401", "-q", *files],
            cwd=repo,
            check=False,
            capture_output=True,
            text=True,
        )
    else:
        fmt = subprocess.run(
            [py, "-m", "ruff", "format", "--check", "-q", *files], cwd=repo, check=False, capture_output=True, text=True
        )
        res = subprocess.run(
            [py, "-m", "ruff", "check", "-q", *files], cwd=repo, check=False, capture_output=True, text=True
        )
        if fmt.returncode:
            return (fmt.stdout + fmt.stderr + res.stdout).strip() or "ruff format --check failed"
    return res.stdout.strip() if res.returncode else ""


def post(data: dict) -> None:
    inp = data.get("tool_input") or {}
    path = Path(str(inp.get("file_path", "")))
    repo = _repo_of(path.parent) if str(path) else None
    if repo is None or not path.exists() or not _ours(repo):
        return
    _to_lf(path, repo)
    if path.suffix == ".py":
        out = _ruff(repo, [str(path)], fix=True)
        if out:
            print(f"ruff still reports on {path.name} after --fix:\n{out}", file=sys.stderr)
            sys.exit(2)  # PostToolUse exit 2: Claude sees this and fixes it


def _changed_py(repo: Path) -> list[str]:
    git = ["git", "-C", str(repo)]
    names = subprocess.run(
        [*git, "diff", "--name-only", "HEAD"], check=False, capture_output=True, text=True
    ).stdout.split()
    names += subprocess.run(
        [*git, "ls-files", "--others", "--exclude-standard"], check=False, capture_output=True, text=True
    ).stdout.split()
    return sorted({n for n in names if n.endswith(".py") and (repo / n).exists()})


def stop(data: dict) -> None:
    if data.get("stop_hook_active"):
        return  # already blocked once this turn: never loop
    out = subprocess.run(
        ["git", "-C", str(ROOT), "worktree", "list", "--porcelain"], check=False, capture_output=True, text=True
    ).stdout
    repos = [Path(line[9:]) for line in out.splitlines() if line.startswith("worktree ")] or [ROOT]
    problems = []
    for repo in repos:
        msg = _ruff(repo, _changed_py(repo), fix=False)
        if msg:
            problems.append(f"{repo}:\n{msg}")
    if problems:
        print(
            json.dumps(
                {
                    "decision": "block",
                    "reason": "Quick gate (ruff on changed files) fails:\n" + "\n".join(problems)[:4000],
                }
            )
        )


# --- notify: toast + the owner's Discord webhook -------------------------------------------------------------------
def notify(data: dict) -> None:
    msg = str(data.get("message") or "Claude is waiting")
    script = (
        "import sys, yaml\n"
        "from pathlib import Path\n"
        "from umabot.supervisor.notify import DiscordWebhook, WindowsToast\n"
        "cfg = (yaml.safe_load(Path('config/app_live.yaml').read_text(encoding='utf-8')) or {}).get('notify', {})\n"
        "title, body = 'Claude Code (UmaBot)', sys.argv[1]\n"
        "if cfg.get('windows', True): WindowsToast().notify(title, body, 'info')\n"
        "if cfg.get('discord_webhook'): DiscordWebhook(cfg['discord_webhook']).notify(title, body, 'info')\n"
    )
    if VENV_PY.exists():
        try:
            subprocess.run(
                [str(VENV_PY), "-c", script, msg[:300]], cwd=ROOT, check=False, capture_output=True, timeout=12
            )
        except subprocess.TimeoutExpired:
            pass  # a slow toast or webhook never holds Claude up


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        data = json.load(sys.stdin)
    except ValueError:
        data = {}
    {"pre": pre, "post": post, "stop": stop, "notify": notify}.get(mode, lambda _d: None)(data)


if __name__ == "__main__":
    main()
