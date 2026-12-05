---
date: 2026-11-28
type: change
area: tooling (not bot code)
branch: restart
commit:
files: none in the repo; this note only
related: free-claude-code (github.com/alishahryar1/free-claude-code)
---
# Safety review of free-claude-code (FCC)

Part of the [changes for 2026-11-28](2026-11-28.md). Back to [Changes](README.md).

## What changed

- Nothing in the bot. Read-only review of the FCC source (GitHub HEAD, 2026-11-28) in a scratch folder. Nothing was
  installed or run.

## Why

- The owner asked whether FCC is a safe way to keep coding when Claude limits run out. FCC is a local proxy that points
  Claude Code (and 11 other coding agents) at other AI providers, many with free tiers.

## Findings

- No tracking or analytics. It turns telemetry *off* in the tools it launches. No obfuscated code and no hidden
  downloads. Every hostname in the source belongs to an AI provider, a docs page, or DuckDuckGo (its local web-search
  tool).
- Admin UI (where the API keys are entered) and the browser "code sessions" accept requests from this PC only.
- **The model API listens on every network interface** (`HOST=0.0.0.0`, port 8082), and proxy auth is **off by
  default**. Anyone on the same Wi-Fi could use the proxy and spend the owner's provider quotas. Fix: set `HOST` to
  `127.0.0.1` or turn on Proxy Authentication, and don't allow it through Windows Firewall.
- **Phone control (Telegram/Discord) runs Claude Code with `--dangerously-skip-permissions`.** With no Telegram
  "Allowed User ID", *anyone* who messages the bot can run commands on the PC. Discord refuses everyone if no channel is
  listed. Fix: leave messaging off, or always set the allowed ID.
- API keys are stored in plain text in `%USERPROFILE%\.fcc\.env`.
- The installer downloads each agent from its official site, checks the RTK binary's SHA-256, installs FCC from PyPI at
  a pinned release (so the code installed is not exactly the code reviewed), and adds Desktop and Start-menu shortcuts.
  `fcc-update` runs the installer from the unpinned `main` branch. The installer has a `-DryRun` switch.
- Not covered: all ~466 Python files line by line, and the PyPI package itself.

## Checked

- Tests: n/a (review only).
- Live: n/a.

## Related notes

- [Home](../../../Home.md)
