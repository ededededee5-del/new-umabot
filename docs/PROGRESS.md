# Progress

Milestones from [the restart design](superpowers/specs/2026-11-12-restart-design.md) §5. First build: tag `pre-restart`.

## M0: Research, ADRs, skeleton

- [x] Owner's answers recorded ([MASTER_PROMPT.md](MASTER_PROMPT.md)): Steam only, restart, never carats, desktop app UI
- [x] Blueprints studied ([research/blueprints/](research/blueprints/)), compared in [blueprint_analysis.md](blueprint_analysis.md)
- [x] ADRs 0001–0012 written ([adr/](adr/))
- [x] Restart design written
- [x] Design and ADRs approved by the owner (2026-11-12, "Approve, start M0")
- [x] `restart` branch with the prompt's §5 layout, uv + ruff + mypy + pytest + pre-commit, `tools/check` green
- [x] YAML config (`config/umabot.yaml`), JSON run logs, `umabot` CLI
- [ ] CI: private GitHub repository (needs the owner's OK)

## M1: Device, capture, calibration

- [x] Normalised geometry, viewport detection, `calibrate` (live: game 0,0 1920x1080)
- [x] Device port + fake device; Steam window, WGC capture with PrintWindow fallback (live: 27–29.5 fps, p95 ≤ 63 ms)
- [x] SendInput mouse with failsafe, focus, covered-point and owner-activity checks; F8/F9 hotkeys
- [x] Templates, OCR, carat guard (taps and confirms), Actor (live tap landed)
- [x] `bench-capture`, `tap`, `capture` commands; RAM 122 MB
- [x] AnchoredTouch spike: rejected ([r-m1-report.md](milestones/r-m1-report.md))
- [x] Final whole-branch review (fresh reviewer; 4 Important + 1 re-graded fixed, minors deferred)

## M2–M10
- [ ] not started (M2 and M3 in progress on `restart`; see docs/milestones/r-m2-golden.md and the M3 plan)

Owner decisions, 2026-11-13:
- **M4 targets Our Grand Concert, not URA.** It's the owner's main scenario, and all perception data is Grand Concert.
- **What "good" means:** consistent S (rating ≥ 14,500) and S+ (≥ 15,900) on Grand Concert careers. This is M4 and M6's success measure: median final rating over a benchmark set of careers.
- **URA, Unity Cup, Make a New Track and Grand Masters (M8) reuse other bots' code from uma_ref.** The owner calls
  them lower priority ("get us lower rank umas"). The CLAUDE.md licence rule still applies: MIT code may be copied
  with attribution; GPL and unlicensed code is ideas only.
- **M4 design approved as written** (`docs/superpowers/specs/2026-11-13-m4-grand-concert-design.md`): hybrid
  decision core; M4 exits at ≥ 8/10 careers S or better, median ≥ 14,500, ≥ 3/10 S+, and consistent S+ is M6's bar;
  benchmark on Kitasan Black plus two setups the owner picks; the owner (or Claude in development) starts each career
  and the bot pauses after a bad-start give-up; the career simulator moves to M6.

Owner decision, 2026-11-14: **the M4 milestone and its benchmark exit bar are dropped.** The owner's reason: the
benchmark only stretches the time to completion, and porting the old UmaBot's Grand Concert code (which reached S+ on
Maruzensky, per the owner) gets there anyway. Next: fill the remaining gaps by porting the old UmaBot v3.3.62
(career starter `launch.py`, post-Finish screens, alarm-clock retry, Recreation picker, Grand Concert final, fixed event
answers, scoring weights), with tests and source comments. The first full career (B+ 9,560) is logged in
`milestones/r-m4.1-live.md`.

Old UmaBot port, career starter (2026-11-14): `umabot run --live --trainee CARD --new-career` walks Home -> Scenario
Select -> Trainee Select -> Legacy Select -> Support Formation (Borrow Card) -> Final Confirmation -> the opening skip,
then the career policy plays (umabot/policy/start.py, from uma_bot/game/launch.py). Pauses where no frame exists yet:
TP below 30 (the Toughness 30 refill's confirm and result were never recorded), another scenario's page, a trainee
other than the plan's. Not yet run against the live game.

M4 progress, as of the drop ([plan](superpowers/plans/2026-11-13-m4-grand-concert-m4.0-m4.1.md)):
- [x] M4.0: Grand Concert facts, rating model, career memory, scenario plugin, career policy and decision log, shadow
  mode (`umabot shadow SESSION --trainee CARD`; `umabot run --trainee CARD` without `--live`). Shadow over golden-c
  and golden-e: every Career turn beat decided, 0 refused.
- [ ] M4.1: the first full career (Tasks 7–15).
