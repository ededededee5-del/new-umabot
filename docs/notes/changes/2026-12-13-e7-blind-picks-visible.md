---
date: 2026-12-13
type: change
area: supervisor, cli
branch: claude/pensive-mcnulty-2fe677
commit:
files: umabot/supervisor/digest.py, umabot/cli/main.py
related: 2026-12-13-e10-phone-alerts.md
---
# E7 (part): blind event picks are counted and reported, never silent

Part of the [changes for 2026-12-13](2026-12-13.md). Back to [Changes](README.md). Master prompt 2026-12 item E7.

## What changed

- An event the policy can't read takes choice 1 (`policy/flows/event.py`, rule `EVENT-DEFAULT`). It was already a
  `default` decision in the run DB and an `event_default` anomaly frame, but nobody was told. Now:
  - `supervisor/digest.blind_picks(db, career=..., since_t=...)` counts them from the run DB (read-only);
  - the loop's career summary line ends with "; N blind event picks" (so the loop log and the phone report show it);
  - the morning digest (`umabot digest`) lists them;
  - the app's Problems tab (U3, Gemini) can call `blind_picks` for its count.
- The blind pick itself is kept, as the master prompt says.

## Not done (and why)

- **`umabot run` without `--trainee` refusing:** today it prints a notice and holds on the turn screen. Making it
  refuse breaks tests that pin "a live `run` without a trainee goes on to the game" (`tests/cli/test_live_lock_all_commands.py`,
  the loop-child cases). Changing those tests' command lines is editing a test to make a change pass, which the rules
  forbid without the owner: **owner's call** (yes = those tests get `--trainee`).
- **Quick toggle at career start** (`flows/event.py:49-51`) and **reading a TP item's quantity**: policy and perception
  files, other sessions' areas; Quick also needs a recorded "on" look of the toggle (live).
- **Swallowed exceptions:** the `except Exception` sites in `supervisor/`, `navigation/`, `device/` were read; each
  logs or turns into `GameUnavailable`, or is a window that vanished mid-enumeration. None needed a change.

## Checked

- Tests: `tests/supervisor/test_digest.py`, `tests/cli/test_blind_picks_reported.py` (red first), plus the digest and
  loop tests: 49 passed. ruff, mypy clean.
- Live: none.

## Related notes

- [E10 phone alerts](2026-12-13-e10-phone-alerts.md), [STATUS](../../STATUS.md), [Home](../../../Home.md)
