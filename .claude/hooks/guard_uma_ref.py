"""PreToolUse guard for the downloaded third-party bots in C:\\Users\\edede\\uma_ref.

Reading them is always fine (cat, grep, ls, git log/show, Python reading files there).
Running one (its scripts/binaries, installing its dependencies, changing into it and running something) is allowed
only for a repo that has been checked for anything harmful and recorded in .claude/uma_ref_reviewed.json, and only
while its source files are unchanged since that review (owner's decision, 2026-11-14). Everything else is denied.

Record a review (after reading the code):
    python -I .claude/hooks/guard_uma_ref.py --record C:/Users/edede/uma_ref/A/<repo> --note "what was checked"
Reads the hook JSON on stdin; prints a deny decision or nothing.
"""

import hashlib
import json
import re
import sys
from datetime import date
from pathlib import Path

UMA_REF = re.compile(r"uma_ref", re.IGNORECASE)
CODE_FILE = re.compile(
    r"uma_ref[^\s'\"]*?\.(py|pyw|js|mjs|cjs|ts|bat|cmd|ps1|psm1|sh|exe|jar|kt|kts|dll|msi|gradle)(?![\w.])",
    re.IGNORECASE,
)
PACKAGE_TOOLS = re.compile(r"\b(pip3?|npm|npx|yarn|pnpm|cargo|dotnet|uv|poetry|mvn|gradlew?|conda)\b", re.IGNORECASE)
RUNNERS = re.compile(
    # (?<![.\w/\\-]) keeps file extensions and path parts (uma_app.py, run.sh, x.cmd) from counting as commands
    r"(?<![.\w/\\-])(python[0-9.]*|pythonw|py|node|deno|bun|java|bash|sh|pwsh|powershell|cmd|start|make|"
    r"invoke-expression|iex|start-process)\b|&\s*['\"]",
    re.IGNORECASE,
)
CD_INTO = re.compile(r"\b(cd|pushd|set-location|sl|chdir)\s+['\"]?[^\s;&|]*uma_ref", re.IGNORECASE)
# a repo inside uma_ref: <...>/uma_ref/<A|C|D>/<name> or <...>/uma_ref/own/<name>
REPO = re.compile(r"([^\s'\"]*?uma_ref)[\\/]+(A|C|D|own)[\\/]+([^\\/\s'\";&|]+)", re.IGNORECASE)

REVIEWED = Path(__file__).resolve().parents[1] / "uma_ref_reviewed.json"
# what can run: code, binaries and the dependency manifests an install reads. Output files (logs, data, caches) and
# the folders a run or an install creates are left out, so running a reviewed repo doesn't make it look changed.
SOURCE_EXT = {
    ".py", ".pyw", ".pyd", ".so", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".bat", ".cmd", ".ps1", ".psm1", ".sh",
    ".exe", ".dll", ".jar", ".kt", ".kts", ".gradle", ".msi", ".cs", ".csproj", ".sln", ".lua", ".ahk",
}
MANIFESTS = {
    "package.json", "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "pyproject.toml", "setup.py", "setup.cfg",
    "pipfile", "pipfile.lock", "poetry.lock", "uv.lock", "cargo.toml", "cargo.lock", "makefile",
}
SKIP_DIRS = {
    ".git", "__pycache__", ".venv", "venv", "env", "node_modules", ".mypy_cache", ".pytest_cache", ".ruff_cache",
    "build", "dist", ".tox", ".eggs",
}


def _local(path: str) -> Path:
    """A path as Git Bash or Windows wrote it (/c/Users/..., C:\\Users\\...) as a path Python can open."""
    m = re.match(r"^/([a-zA-Z])/(.*)$", path)
    return Path(f"{m.group(1)}:/{m.group(2)}") if m else Path(path)


def fingerprint(repo: Path) -> str:
    """sha256 over every source file and dependency manifest under `repo` (relative path + content)."""
    h = hashlib.sha256()
    files = []
    for p in repo.rglob("*"):
        if any(part.lower() in SKIP_DIRS for part in p.relative_to(repo).parts[:-1]) or not p.is_file():
            continue
        name = p.name.lower()
        if p.suffix.lower() in SOURCE_EXT or name in MANIFESTS or re.match(r"requirements.*\.txt$", name):
            files.append(p)
    for p in sorted(files, key=lambda q: q.relative_to(repo).as_posix()):
        h.update(p.relative_to(repo).as_posix().encode())
        h.update(b"\0")
        h.update(p.read_bytes())
        h.update(b"\0")
    return h.hexdigest()


def _key(repo: Path) -> str:
    return f"{repo.parent.name}/{repo.name}"


def _load(reviewed: Path) -> dict[str, dict[str, str]]:
    try:
        return json.loads(reviewed.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def record(repo: Path, reviewed: Path = REVIEWED, note: str = "") -> None:
    """Mark `repo` as checked: its current source fingerprint may be run."""
    if not note.strip():
        raise ValueError("say what was checked")
    data = _load(reviewed)
    data[_key(repo)] = {"fingerprint": fingerprint(repo), "reviewed": date.today().isoformat(), "note": note}
    reviewed.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _runs_something(command: str) -> str | None:
    """Why `command` runs code from uma_ref (None: it only reads)."""
    if PACKAGE_TOOLS.search(command):
        return "installing or building a downloaded bot's dependencies"
    for m in CODE_FILE.finditer(command):
        segment = re.split(r"[;&|]", command[: m.start()])[-1]  # text since the last command separator
        invoked_directly = re.fullmatch(r"\s*['\"]?\S*", segment) is not None  # path is the command's first word
        if invoked_directly or RUNNERS.search(segment):
            return f"running a file from uma_ref ({m.group(0)})"
    cd = CD_INTO.search(command)
    if cd and RUNNERS.search(command[cd.end() :]):
        return "changing into uma_ref and running a program there"
    return None


def verdict(command: str, reviewed: Path = REVIEWED) -> str | None:
    # this guard's own file name ends in "uma_ref.py": running it (e.g. --record) is not running a downloaded bot
    command = re.sub(r"guard_uma_ref\.py", "guard_hook.py", command, flags=re.IGNORECASE)
    if not UMA_REF.search(command):
        return None
    why = _runs_something(command)
    if why is None:
        return None
    repos = {_local(f"{m.group(1)}/{m.group(2)}/{m.group(3)}") for m in REPO.finditer(command)}
    if not repos:
        return f"{why}, outside any one reviewed repo"
    data = _load(reviewed)
    for repo in sorted(repos):
        entry = data.get(_key(repo))
        if entry is None:
            return f"{why}: {_key(repo)} is not reviewed yet (check its code, then record it)"
        try:
            now = fingerprint(repo)
        except OSError as e:
            return f"{why}: {_key(repo)} could not be fingerprinted ({e})"
        if now != entry.get("fingerprint"):
            return f"{why}: {_key(repo)} changed since its review on {entry.get('reviewed')} (review it again)"
    return None


def main() -> None:
    if len(sys.argv) >= 3 and sys.argv[1] == "--record":
        note = sys.argv[sys.argv.index("--note") + 1] if "--note" in sys.argv else ""
        record(_local(sys.argv[2]), note=note)
        print(f"recorded {_key(_local(sys.argv[2]))}")
        return
    try:
        data = json.load(sys.stdin)
    except Exception:  # noqa: BLE001 - malformed input: allow, never crash the session
        return
    command = (data.get("tool_input") or {}).get("command") or ""
    reason = verdict(command)
    if reason:
        print(
            json.dumps(
                {
                    "hookSpecificOutput": {
                        "hookEventName": "PreToolUse",
                        "permissionDecision": "deny",
                        "permissionDecisionReason": (
                            f"Blocked by project guard: {reason}. uma_ref holds downloaded, untrusted bot code: "
                            "check a repo for anything harmful, record the review "
                            "(.claude/hooks/guard_uma_ref.py --record), then it may run."
                        ),
                    }
                }
            )
        )


if __name__ == "__main__":
    main()
