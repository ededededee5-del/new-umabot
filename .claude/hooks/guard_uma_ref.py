"""PreToolUse guard: never run code from the downloaded third-party bots in C:\\Users\\edede\\uma_ref.

Reading them is fine (cat, grep, ls, git log/show, Python reading JSON files there).
Blocked: executing their scripts/binaries, installing their dependencies, or changing into
their folders and running something. Reads the hook JSON on stdin; prints a deny decision or nothing.
"""
import json
import re
import sys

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


def verdict(command: str) -> str | None:
    if not UMA_REF.search(command):
        return None
    if PACKAGE_TOOLS.search(command):
        return "installing or building a downloaded bot's dependencies"
    for m in CODE_FILE.finditer(command):
        before = command[: m.start()]
        segment = re.split(r"[;&|]", before)[-1]  # text since the last command separator
        invoked_directly = re.fullmatch(r"\s*['\"]?\S*", segment) is not None  # path is the command's first word
        if invoked_directly or RUNNERS.search(segment):
            return f"running a file from uma_ref ({m.group(0)})"
    cd = CD_INTO.search(command)
    if cd and RUNNERS.search(command[cd.end():]):
        return "changing into uma_ref and running a program there"
    return None


def main() -> None:
    try:
        data = json.load(sys.stdin)
    except Exception:  # noqa: BLE001 - malformed input: allow, never crash the session
        return
    command = (data.get("tool_input") or {}).get("command") or ""
    reason = verdict(command)
    if reason:
        print(json.dumps({
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": (
                    f"Blocked by project guard: {reason}. uma_ref holds downloaded, untrusted bot code; "
                    "read it (cat/grep/git show) but never run it."
                ),
            }
        }))


if __name__ == "__main__":
    main()
