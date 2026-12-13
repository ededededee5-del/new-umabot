---
date: 2026-12-13
type: change
area: supervisor, cli
branch: claude/pensive-mcnulty-2fe677
commit:
files: umabot/supervisor/hygiene.py, umabot/cli/main.py, tests/cli/conftest.py, tests/supervisor/conftest.py, pyproject.toml
related: ../decisions.md
---
# E12: locked-PC and long-run hygiene in `umabot checkup`

Part of the [changes for 2026-12-13](2026-12-13.md). Back to [Changes](README.md). Master prompt 2026-12 item E12.

## What changed

- New `umabot/supervisor/hygiene.py`, read-only. `umabot checkup` prints its findings after the speed checkup's, and
  `umabot loop` logs them at its start. It warns about:
  - the session locked now (the input desktop is the secure one: the game stops rendering);
  - sleep or hibernate timers on mains (`powercfg /q`), a screen saver that locks, a machine inactivity-lock policy;
  - Windows Update active hours that leave night hours (00-08) open, or a restart already pending;
  - under 10 GB free on the `runs/` drive, or `runs/` over 4 GB;
  - Discord in front or open and not minimised ("minimise it, never close it", owner 11-13);
  - the game minimised.
- A reading that fails is unknown, never a stop. Tests in `tests/cli` and `tests/supervisor` get an all-unknown probe
  (no `powercfg` from tests); `@pytest.mark.real_hygiene` runs the real one once.

## Why

- A locked session stops rendering (research note 13); a night run also dies to sleep, an update restart, a full
  disk, or Discord coming to the front.

## Checked

- Tests: `tests/supervisor/test_hygiene.py` (23), `tests/cli/test_checkup_hygiene.py` (red first), plus
  `test_career_loop_errors.py`, `test_live_approval.py`. ruff, mypy clean.
- On this PC (read-only probe, 2026-12-13): unlocked, Sleep and Hibernate never, 266 GB free, `runs/` 0.1 GB.
  Two findings for the owner: **Windows Update active hours 13-2 leave 02:00-08:00 open**, and **Discord is open,
  not minimised**.
- Live: none.

## Related notes

- [Decision log](../decisions.md) (2026-11-13 Discord rule), [STATUS](../../STATUS.md), [Home](../../../Home.md)
