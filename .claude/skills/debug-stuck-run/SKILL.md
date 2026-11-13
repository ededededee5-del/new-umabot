---
name: debug-stuck-run
description: Root-cause and fix an UmaBot failure — stuck screen, wrong action, crash, bad training decision, failed goal, or recovery loop — using the run DB, anomaly screenshots and the replay harness. Use whenever a live run, soak test or replay misbehaves.
---

# Debug a failed or stuck run

Use together with Superpowers' `systematic-debugging`. No fix without a reproduced failure and a regression test.

## 1. Gather evidence
- `umabot report --run <run_id>` → timeline, last 20 turns, recovery events.
- Anomaly screenshots in `telemetry/<run_id>/anomalies/` plus the frame sequence around the failure.
- Run DB for that turn: perceived state + confidences, options with each utility term, chosen action, expected vs. actual next screen.

## 2. Classify (pick exactly one)
| Class | Signal |
|---|---|
| Perception | wrong value / wrong screen class / low confidence acted on |
| Navigation | unknown screen, missing edge, wrong expected destination, timeout |
| Interrupt | unhandled popup or dialog |
| Decision | perceived state correct, chosen action bad |
| Environment | emulator/game crash, network, maintenance, update |
| Data | event/skill/race missing or wrong in catalog |

## 3. Reproduce offline
- `umabot replay --from <run_id> --turns <a>-<b>` and save it as `tests/replay/<short_name>/`.
- The replay must fail the same way before you change any code.

## 4. Fix by class
- Perception → follow `add-perception-reader`; add the failing frames to the golden set.
- Navigation / Interrupt → add the screen, edge or handler; add a fault-injection case.
- Decision → unit test with the exact `CareerState`; change weights only in config; re-run the career benchmark to confirm no global regression.
- Environment → extend the recovery playbooks; test via fault injection (kill app, drop network) in replay.
- Data → fix the scraper or add an override in `data/overrides/`; never inline game data.

## 5. Verify
Replay case passes, full suite green, career benchmark not lower. For Environment/Navigation fixes, ask the user for a 2-hour live soak and wait for the result.

## 6. Record
Append to `docs/incidents.md`: date, run_id, class, root cause, fix, test added.
