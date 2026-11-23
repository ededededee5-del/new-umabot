---
date: 2026-11-22
type: milestone
branch: claude/go-speed-7a3afd
---
# Speed and rank: what was built on the laptop (2026-11-21/22)

Built on the laptop, which has no game and no run logs: everything here is proven offline (tests, the fixture replay,
the simulator) and still needs its live check on the main PC. The work list is the
[speed and rank roadmap](../superpowers/specs/2026-11-21-speed-and-rank-roadmap.md); the rules are CLAUDE.md's speed
and rank standards. Back to [Home](../../Home.md).

Branch `claude/go-speed-7a3afd` (pushed). Commits: `cfa8f99` (S0), `ac16c00` (R0). The rest is uncommitted in the
laptop's worktree until the owner says (owner, 2026-11-22: "build everything and then once i get back home, we commit
and push it to the main version on my main computer").

## Built

| Item | What | Switch (default) | Proof here | Live check at home |
|---|---|---|---|---|
| S0 | Step timing (`timing.jsonl`) and `umabot timing` | `telemetry.timing` (off; app: Settings > Bot > Measuring) | Fixture replay identical with it on and off; 0.8 µs a timed call | `umabot timing --run "runs/20261121-*"` = the baseline; one career with Measuring on |
| R0 | `umabot career-report`; the loop's line after each career | always on (a report) | Tests on a built run DB | `umabot career-report --last 5` on the 11-21 careers |
| S3/S11 | Measured, **not built**: a bound saves 3-6 selects a career, a perfect order 16-17 | — | `tools/measure_scan_taps.py` | — |
| R1 | Spend leftover SP at Finish on the guide's skipped skills | `kb.finish_leftovers` (off) | Simulator: +59 ± 5 rating, P≥SS +1.5 pp; holdout +52 ± 6, +2.3 pp ([note](sim-2026-11-21-r1-finish-leftovers.md)) | **Owner rules** on the skip list first |
| R2 | `failure_cutoff` 10 | — | **Rejected**: −3 ± 18, P≥SS +0.0 ([note](sim-2026-11-21-r2-failure-cutoff.md)) | — |
| S8 | Loop detection: back out once, then pause | always on | The 11-08 loops caught in tests; nothing else trips it (4,000+ tests) | `pytest -m replay` on the recorded sessions (not on the laptop) |
| S2 | Covered by `nav.reuse_obs_s` (S1 switch 3); the other two captures are safety checks and stay | — | — | — |
| S18 | `umabot checkup`; the loop logs it at its start | always on (read-only) | Tests; the laptop reads clean | `umabot checkup` with the game open |
| S16 | Hachimi Edge `target_fps` / `ui_animation_scale` in the checkup and the runbook | Hachimi's own config | Docs ([Hachimi config](https://hachimi.leadrdrk.com/docs/hachimi/config.html)) | One career each, after the S1 switches |
| R6 | Mood as a multiplier on the training still to come | `events.mood_horizon` (0 = off) | **Rejected**: once the simulator played real events, -9 +- 7 rating ([note](sim-2026-11-22-r6-mood-multiplier.md)) | — |
| Sim events | The simulator plays the cards' real events through the bot's chooser | `sim.choice_events` (off) | With card and trainee events it runs ~350-600 below live, off runs ~300-700 above ([note](sim-2026-11-22-choice-events.md)) | R7: calibrate both against the run DB, keep the better fit |

Not built, with why: R3 and R5 overlap the KB upgrades the simulator rejected on 11-17 (U1, U2, U5); R4 changes the
trainee guide's targets (the owner's call); R7/R8 need the live careers' run DB; R9/R10, S4-S7, S9-S15 and S17 need the
timing table or live frames first (measure first).

## At home, in order

Status on the main PC (2026-11-23): steps 1-2 done. Branch merged into `restart` (from the laptop) and into
`m7-dailies`. On the main PC, `restart` passes the template and graph tests (398); `pytest -m replay` has one failure, golden-b (a restart at 304.7 s), there since `588cb1b` (11-20, `result_next` 15 -> 25 s; bisected), before this branch. `uv sync` refuses the glob key in `tool.setuptools.package-data` with the newest setuptools; the existing `.venv` is fine. Before numbers:
[timing baseline](timing-baseline-2026-11-21.md) (5 careers, mean 118.5 min) and
[career report](career-report-2026-11-21.md) (SP left 0-36). Step 3 is superseded by the owner's 2026-11-22 ruling
(all speed-ups on together): the laptop's set is now in this PC's app settings and live config, and Hachimi
`target_fps` 690 / `ui_animation_scale` 1.5 in the game's Hachimi config. Not yet run live on this PC.

1. Pull `claude/go-speed-7a3afd`, commit what the laptop left, run the full suite with the hooks (`pytest`, then
   `pytest -m replay`), merge into `restart` (owner).
2. `umabot timing --run "runs/20261121-*" --out docs/notes/timing-baseline-2026-11-21.md` and
   `umabot career-report --last 5`: the before numbers.
3. Settings > Bot > Measuring on. Then the S1 switches, one supervised career each: `skip_empty_lessons`, `still_s` 0.3,
   `reuse_obs_s` 1.5, packets + `packet_facilities`. After each: `umabot timing` on that career's run folder.
4. Rule on R1 (buy the guide's skipped skills with leftover SP at Finish?).
5. Then Hachimi `target_fps`, then `ui_animation_scale`, one career each.
