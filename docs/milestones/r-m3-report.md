---
date: 2026-11-19
type: milestone
milestone: M3
branch: restart
status: partly-done
---
# M3 report: navigation and recovery (2026-11-19)

Branch `restart`. Design: [restart design](../superpowers/specs/2026-11-12-restart-design.md) (§5 row M3).
Plan: [M3 navigation plan](../superpowers/plans/2026-11-13-restart-m3-navigation.md). ADR: [0008 navigation](../adr/0008-navigation.md).

This report was written after the fact, from the plan and the git history (2026-11-13 to 11-18). The plan's last task
(Task 12: live verification and report) was never done as written.

## What was built

| Plan task | What exists | Where |
|---|---|---|
| 1 Escape key, game lifecycle, reconnectable device | Escape as the only blind input; start, close and restart of the game through Steam | `umabot/device/steam/lifecycle.py`, `umabot/platform/` |
| 2 Screen graph | Nodes are `Screen`s, edges are one input with expected destinations and a timeout; path-finding | `umabot/navigation/graph.py` |
| 3 Notifier, heartbeat, watchdog | Windows toast, heartbeat file, a parent watchdog process that kills and restarts a hung bot with `--resume` | `umabot/supervisor/notify.py`, `heartbeat.py`, `watchdog.py` |
| 4 Run DB, per-turn persistence | SQLite run DB with seen, intended, done per turn; resume reconciles a restart | `umabot/telemetry/rundb.py` |
| 5 Dialog registry | `config/dialogs.yaml`: title, prompt or template gives a kind and an action. Carat dialogs get Cancel and a pause | `umabot/navigation/dialogs.py` |
| 6 Graph catalogue | `config/graph.yaml` for every Career screen, checked against recorded transitions | `tests/navigation/test_graph_catalogue.py` |
| 7 Navigator | Acts only on still, confident frames, verifies every arrival, handles interrupts in priority order | `umabot/navigation/navigator.py`, `beats.py`, `watch.py` |
| 8 Recovery ladder | Back, then home, then restart the game via Steam, then backoff, then pause and notify; budgets in the run DB | `umabot/supervisor/recovery.py` |
| 9, 11 Replay harness, fault injection | A recorded session becomes a game model that injects frozen frame, unknown screen, closed game, popup and slow load on a simulated clock; a gate grades each run | `umabot/device/replay.py`, `device/faults.py`, `supervisor/replay_run.py`, `tests/replay/` |
| 10 Bot loop and CLI | `Bot` loop with a policy; commands `run`, `nav`, `tour`, `watch` | `umabot/supervisor/bot.py`, `umabot/cli/main.py` |

Later work that sits on top of M3:
- The career policy ([M4](r-m4.1-live.md)) became the bot loop's policy.
- [`umabot loop`](r-m10-report.md) runs careers back to back and uses the recovery ladder.
- Live careers added dialogs and graph edges: Data Download, Rewards Collected, the Career Complete second form,
  Connection Error (tap Retry twice, then restart), "Exit without learning skills?", Try Again.
- Recovery fixes after live stops: a hung game is restarted rather than clicked (95a371b), a game covered by another
  window pauses as owner activity (96405af), a crashed game is a `GameUnavailable` that recovery restarts (a2c7d6f),
  race day is re-entered after a recovery (cf2cae1).

## Not done (and why)

- **No live verification.** Plan Task 12 (live tour, crash recovery, watchdog hang, per-turn resume, toast, 2 h soak)
  has no `r-m3-live.md`. No M3 gate numbers (detection time, recovery time, replay pass rate per fault kind) were
  written down. The live careers since 11-14 did exercise recovery: the [shortcuts audit](m10-shortcuts-audit.md)
  counts 56 game restarts by the bot, about half of which worked.
- **M2 gate still open.** The plan said M3 isn't done until M2's golden gate passes. Screens were last measured at
  98.5 % against 99.5 % ([M2 golden rounds](r-m2-golden.md)).
- **Registry entries marked `verified: false`.** About ten of the 57 dialogs have guessed titles. The ones a career can
  meet (`follow_trainer`, `update`, `alarm_clock`) pause; the connection and maintenance ones restart the game. Each
  needs a real frame.
- **`docs/incidents.md`** (named in the plan) was never created. ADR 0008 still says "proposed".
- **The 48 h soak** was moved to M7 and never run (see [M7 status](r-m7-status.md)).
- **Discord webhook** for notifications: optional, not set up. The toast and the app's log are the notification.

## Verification

- Tests: `tools/check`. The navigation and supervisor suites are `tests/navigation/` and `tests/supervisor/`; the
  fault-injection gate is `pytest -m replay` (replay of dev-a and golden-b, commit 1182a81).
- Live: the supervised soak of 2026-11-18 ran three careers through the recovery ladder: [soak note](../notes/soak-2026-11-18.md).

## Questions for the owner

1. Is a live pass of the plan's Task 12 steps (crash, watchdog hang, resume) still wanted, or do the soaks count as
   the live evidence?
