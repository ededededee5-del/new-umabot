---
date: 2026-12-13
type: change
area: supervisor, cli
branch: claude/pensive-mcnulty-2fe677
commit:
files: umabot/supervisor/notify.py, umabot/supervisor/digest.py, umabot/supervisor/career_loop.py, umabot/cli/main.py, config/umabot.yaml, .gitignore
related: ../decisions.md
---
# E10: phone alerts plumbing (Discord or ntfy, from a git-ignored file)

Part of the [changes for 2026-12-13](2026-12-13.md). Back to [Changes](README.md). Master prompt 2026-12 item E10
(question O10: which channel is still the owner's call; both are built).

## What changed

- **Where the URL lives:** `config/notify.local.yaml` (git-ignored), keys `discord_webhook` and/or `ntfy_url`
  (`https://<server>/<topic>`). A file that is there but wrong is refused with the reason and the phone channels stay
  off (logged). A webhook still in the tracked `config/umabot.yaml` works but logs "move it". A test fails if any
  tracked `config/*.yaml` holds a webhook or ntfy URL.
- **ntfy** (`NtfyNotifier`): the body as the message, the title (ASCII) and a priority in headers: a pause is high
  (rings at night), a warning default, info low.
- **The paused frame:** a notification with a `frame: <path>` line (recovery's pause already writes one) goes to
  Discord with the picture attached (multipart, up to 8 MB).
- **Career summary:** `umabot loop` sends each finished career's summary line (rank, rating, minutes, SP left) as an
  info notification, not only to its log.
- **Morning digest:** `umabot digest [--hours 12] [--send]`: careers ended, game restarts, pauses with reasons and
  blind event picks (E7) from the run DB, read-only. Scheduling it each morning (Task Scheduler) is the owner's.
- Tests never read the owner's local file (`tests/cli/conftest.py`, `tests/supervisor/conftest.py`), so a test run
  can't ping the phone. All senders in tests are fakes.

## Why

- Alerts were Windows toasts only; they don't reach a phone overnight.

## Owner to do

- Pick the channel (O10): put `discord_webhook:` or `ntfy_url:` in `config/notify.local.yaml`, then
  `umabot notify "test"` once.

## Checked

- Tests: `tests/supervisor/test_notify.py`, `test_digest.py`, `test_career_loop_errors.py`,
  `tests/cli/test_digest_cmd.py` (red first), and all of `tests/cli` (115 passed). ruff, mypy clean.
- Live: none; no real message was sent.

## Related notes

- [Decision log](../decisions.md), [STATUS](../../STATUS.md), [Home](../../../Home.md)
