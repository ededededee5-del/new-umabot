---
date: 2026-12-13
type: change
area: supervisor, cli
branch: claude/pensive-mcnulty-2fe677
commit:
files: umabot/supervisor/approval.py, umabot/supervisor/instance.py, umabot/cli/main.py, tests/cli/conftest.py, tests/supervisor/conftest.py, .gitignore, pyproject.toml
related: ../decisions.md
---
# E9: "no live run without the owner's yes" is a code gate

Part of the [changes for 2026-12-13](2026-12-13.md). Back to [Changes](README.md). Master prompt 2026-12 item E9
(question O8).

## What changed

- New `umabot/supervisor/approval.py`: a one-run approval token, `config/live_approval.json` (git-ignored), with
  issued, expires, a random nonce and an HMAC-SHA256 signed by a key outside the repo
  (`%LOCALAPPDATA%\umabot\approval.key`, made on the first approval). Used once: the bot deletes it on start and
  records the nonce, so a copy put back is refused. Expiry 12 h by default, a week at most.
- Every live command refuses without it, before reaching the game: `run`, `dailies`, `tour`, `nav`, `tap` with
  `--live`, `loop`, and `watch` of a live command or a loop (all through `_take_live_lock` → `require_live_approval`).
- `umabot loop` and `umabot watch` use one approval for their whole run and name themselves in
  `UMABOT_APPROVAL_OWNER` for their children, believed only when it is the child's parent (the lock's own check, now
  `instance.parent_named_in`). So the loop holds it for all its careers, not per career.
- `umabot approve-live [--hours N]`: the owner's one action. It needs a real terminal (stdin a TTY) and the typed word
  `yes`, so an agent's shell can't click through it.
- Tests that predate the gate (`tests/cli`, `tests/supervisor`) bypass it through a folder `conftest.py`; the gate's own
  tests carry `@pytest.mark.real_approval` and use the real one. No existing test was edited.

## Why

- Studio's full autonomy runs with permissions off, so the live-game rule rested on prompts only.
- Limit, written down: whoever can read the key folder can sign a token. It stops a live run nobody approved, not
  someone who sets out to defeat it.

## For the owner and Gemini

- **The app's Go Live now needs an approval** until the app writes one: run `umabot approve-live` in a terminal
  before Go Live. Gemini (owner of `umabot/app/`): the Go Live button should call `approval.issue(...)` after the
  owner's click (the window's per-launch proof), then start the loop.
- The first-build entry `python -m umabot run --live` (`umabot/__main__.py`, outside the gates per ADR 0012, and it
  only watches) is not gated.

## Checked

- Tests: `tests/supervisor/test_approval.py`, `tests/cli/test_live_approval.py` (37, red first: no module), and
  `tests/cli`, `tests/supervisor/test_instance.py`, `test_career_loop_errors.py`, `test_bot.py`: all passed (122 +
  66). ruff and mypy clean on the touched files.
- Live: none.

## Related notes

- [Decision log](../decisions.md), [STATUS](../../STATUS.md), [Home](../../../Home.md)
