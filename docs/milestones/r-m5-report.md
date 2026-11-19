# M5 report: event resolver, sim-valued skills, catalogs

Plan: `docs/superpowers/plans/2026-11-15-restart-m5-data-events-skills.md` (commits 93a07b3..b34252e). Exit: unknown-event
rate < 2 %; skill buys valued by the simulator. **Both met on the live career e64b14974f80.**

## Live career e64b14974f80 (plugin, Kitasan Black, Grand Concert, 2026-11-15)

- Rank **A+, rating 13,720** (stat score 8,467). Previous plugin career 78ff236629ca: A+ 13,591.
- Turns 1-30 ran on the pre-M5 code; the bot was restarted with `--resume` at turn 30 and played turns 31-77 (about
  55 min) on the M5 code, unattended.
- Unknown-event rate (`umabot event-report`): **0 of 21 (0.0 %)**.
- Skill shop: every visit from turn 41 carried simulated gains (cache `runs/skill_gain.sqlite`), no simulator errors.
  Biggest gains on the plan's course (Turf Long: Kyoto 3200): Angling and Scheming 8.62 バ身, Nimble Navigator 3.03,
  Pressure 1.92, Maverick ◎ 1.08, Mad Dash 0.99.

## Unknown-event rate by career

| Career | Events | Defaults | Rate | Note |
|---|---|---|---|---|
| d1151ae07d59 (mouse, 2026-11-14) | 625 | 609 | 97.4 % | 601 "the Choices view is not shown": the side panel wasn't open |
| 78ff236629ca (plugin, overnight) | 15 | 1 | 6.7 % | the post-race Victory! panel (fixed: Tasks 1-2, override M5-EVENT-VICTORY) |
| e64b14974f80 (plugin, M5) | 21 | 0 | 0.0 % | |

## Open gaps

- Recovery and stamina skills simulate at 0 (uma-skill-tools runs with no HP model, `NoopHpPolicy`): they are valued by
  rating alone, so speed skills win ties. Weigh it in M6 tuning (`GAIN_RATING`, now 60 per バ身).
  2026-11-19: the HP model is in, behind a switch that is off for now ([r-hp-skills](r-hp-skills-2026-11-19.md)).
- Ground and season skills (Firm Conditions, Spring/Fall Runner) simulate at 0 on the default ground and season.
- Upgrade gains are counted in full (the simulated uma owns no skills): M6.
- Career start: the inheritance scene with "Skip Off" timed out (15 s) and the "N Turns to Reach Goal / Start!" splash
  is unknown; a game restart got past both. The "Uma Outing! Outing Login Bonus" page after a restart is unknown too
  (tapped by hand on 2026-11-15). Teach the bot these screens.
- Deferred review minors (final review, 2026-11-15):
  - `SimUma.to_json` raises KeyError for a plan style outside Front/Pace/Late/End (none in today's 115 plans).
  - SQLite URIs built with `as_posix()` (`catalog.py`, `event_report.py`): a `#` in the path drops `?mode=ro`; use
    `Path.as_uri()`.
  - `export_catalog.py` diffs against the last folder by name: two data versions on one day order by hash, not time.
  - Effects listed after the last branch block are charged at 1/n (the panel has no closing marker).
