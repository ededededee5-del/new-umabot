---
date: 2026-12-13
type: change
area: tests (master prompt T1)
branch: claude/hopeful-heyrovsky-7c3b91
commit: see `git log restart..claude/hopeful-heyrovsky-7c3b91`
files: tests/navigation/test_live_failure_reads.py
related: [2026-12-13-e3-windowed-home-exit-game.md, ../../incidents.md, ../remaining-work-2026-12-13.md]
---
# T1: live failures replayed from the run logs

Part of the [changes for 2026-12-13](2026-12-13.md). Back to [Changes](README.md).

## What changed

- `tests/navigation/test_live_failure_reads.py`: the 25 distinct "dialog: unidentified on <screen> (read {...})" lines
  with any text in them, from the 195 run logs on disk (2026-11-14 to 11-26). Each is replayed on a real dialog frame
  with a text reader that answers exactly what the log says was read. The registry must name the six it now knows
  (`consecutive_races`, `insufficient_fans` twice, `song_acquired`, `unlock_requirements`, `data_update`,
  `exit_game`) and name nothing for the other 19 (garbled OCR such as "Cudn" / "LandscapePortrait", a bare "Confirm",
  "Career Complete" on an unknown screen): the navigator then pauses, never guesses.
- No personal data: the reads are the game's own dialog texts; no packets are used.

## Which failures could not become replays, and why

The only frames that survived the 11-24 wipe are the 24 anomaly frames of the 11-26 dailies run; they became fixtures
in [E3](2026-12-13-e3-windowed-home-exit-game.md). Every other anomaly frame named in the logs is gone, so these stay
log-only (counts over all 195 logs):

| Failure in the logs | Count | Replay possible? |
|---|---|---|
| `nav: unknown: unknown screen, still for N s` | 190 | Only the 11-26 ones (frames); the rest need new frames |
| `nav: unregistered_dialog` | 307 | The reads are in the new test; frames gone |
| `dialog: unidentified ... (read {'title': ''})` (nothing read) | ~9,800 | No: an empty read says nothing |
| `nav: no_target: ... not found` (next_button, career_button, race_day_race) | ~830 | Needs the frames |
| `date_changed` / `data_update` restarts with frames | 4 | Frames gone (anomalies of 11-15, 11-17, 11-20, 11-21) |

Earlier sessions already turned the failures they had frames for into fixtures (see `tests/fixtures/README.md`, the
`live-*` files). Going forward: a live stop's anomaly frame goes into `tests/fixtures/` with a test before the fix.

## Checked

- Tests: `tests/navigation/test_live_failure_reads.py` 26 passed (25 reads + the table check). The Exit Game read failed
  before E3's registry entry (the replay script returned None for it), passes after.
- Live: none.

## Related notes

- [E3 change](2026-12-13-e3-windowed-home-exit-game.md), [Incidents](../../incidents.md),
  [remaining work](../remaining-work-2026-12-13.md), [Home](../../../Home.md)
