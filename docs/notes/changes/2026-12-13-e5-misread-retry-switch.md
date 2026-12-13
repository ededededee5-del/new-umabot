---
date: 2026-12-13
type: change
area: supervisor
branch: claude/pensive-mcnulty-2fe677
commit:
files: umabot/supervisor/bot.py, umabot/supervisor/wiring.py, umabot/core/config.py, config/umabot.yaml
related: ../decisions.md
---
# E5: one retry for a misread, behind a switch that is off (O2)

Part of the [changes for 2026-12-13](2026-12-13.md). Back to [Changes](README.md). Master prompt 2026-12 item E5;
question O2 is still the owner's.

## What changed

- `safety.misread_retry_once` (default **false**) and `safety.misread_settle_s` (1.0 s).
- With it on, when the career policy stops for a misread (its reason says unreadable, could not be read, not
  understood, unsure, `read '...'`, misread), the bot waits the settle, takes a fresh observation and asks the policy
  again, once. The same misread again (numbers ignored) before anything really changes stops as before; the retry
  is written to the run DB (`misread_retry`) and the log. It sends no input.
- Never: on a screen with a dialog (a confirm), or for a stop that mentions carat, confirm, learn, spend or price.
- With it off nothing changes (the existing bot tests pass unchanged).

## Not done here

- Cutting the misreads themselves (gold boosted digits, skill points, Lessons cost, rank badge readers) is
  perception's area (`umabot/perception/`), left to that session.
- Replay: the replay policy (`FollowScript`) never stops for a misread, so a replay can't exercise the switch; with it
  off the replay suite is unchanged by construction. A real check needs the owner's ruling and a live run.

## Checked

- Tests: `tests/supervisor/test_misread_retry.py` (8; red first, and the dialog test was shown red with the dialog
  check removed), `tests/supervisor/test_bot.py`, `tests/test_config.py`: 76 passed. ruff, mypy clean.
- Live: none.

## Related notes

- [Decision log](../decisions.md), [STATUS](../../STATUS.md), [Home](../../../Home.md)
