# Progress

State of each milestone in [the restart design](superpowers/specs/2026-11-12-restart-design.md) §5, as of 2026-11-19.
First build: tag `pre-restart`. Branch: `restart`. Owner rulings are in [the decision log](notes/decisions.md).

Legend: done, partly, not started. Each line says what exists and links to the report.

## Checklist

- [x] **M0: research, ADRs, skeleton.** done. ADRs 0001-0012, restart design approved 2026-11-12, `restart` branch with
  tooling and `tools/check`. Left: CI on a private GitHub repo (needs the owner's OK). See [M0 plan](superpowers/plans/2026-11-12-restart-m0-m1.md).
- [x] **M1: device, capture, calibration.** done. WGC capture 27-29.5 fps, SendInput mouse, carat guard, Actor. The
  AnchoredTouch spike was rejected. [M1 report](milestones/r-m1-report.md).
- [ ] **M2: perception v1.** partly. Screen classifier, turn and training readers, golden rounds 1-5, data pipeline.
  Screens 98.5 % against the 99.5 % target; round 6 never re-measured. [M2 golden rounds](milestones/r-m2-golden.md),
  [M2 data](milestones/r-m2-data.md).
- [ ] **M3: navigation and recovery.** partly. Screen graph, dialog registry, navigator, recovery ladder, watchdog, run DB,
  replay harness with fault injection. No live verification report; about ten dialogs unverified. [M3 report](milestones/r-m3-report.md).
- [x] **M4: Grand Concert career.** done. A full career runs by itself (events, goal races, Lessons, concerts, skills,
  end screens). The 10-career benchmark bar was dropped on 2026-11-14; later careers: S, S, S+ in the soak.
  [M4.1 first career](milestones/r-m4.1-live.md), [playbook conflicts](milestones/r-m4-conflicts.md).
- [x] **M5: data, events, skills.** done. Unknown-event rate 0 of 21 on the live career; skill buys valued by the
  simulator. [M5 report](milestones/r-m5-report.md).
- [x] **M6: calibration, tuning, rollouts.** done, with caveats. Simulator calibrated, weights tuned, knowledge-base
  upgrades tested. Re-tuned on the fixed race calendar 2026-11-20: no change beat the shipped weights.
  [M6 report](milestones/r-m6-report.md), [knowledge-base report](milestones/r-kb-report.md).
- [ ] **M7: meta loop.** partly. TP by waiting and Toughness 30 items, legacy auto-select, the deck as it is, borrowed
  friend card, back-to-back careers with a daily cap. No dailies (Team Trials and the rest), no veteran management, no
  48 h soak. [M7 status](milestones/r-m7-status.md).
- [ ] **M8: other scenarios.** partly. URA Finale, Unity Cup and Trackblazer plugins built offline; every scenario
  screen is unverified and pauses. [M8 report](milestones/r-m8-report.md), [questions](milestones/m8-questions.md).
- [ ] **M9: Champions Meeting.** partly. CM22 plan, team picker from the run DB, flow of unverified steps that pause.
  Nothing live. [M9 offline report](milestones/r-m9-offline.md), [questions](milestones/m9-questions.md).
- [ ] **M10: unattended careers and the app.** partly. `umabot loop`, the app drives the bot (v0.2.1), supervised soak of
  three careers (S, S, S+); the app's Go Live ran overnight 2026-11-20 (S+, S; a third career finished S+ on a
  later resume). Misread policy and CM live open. [M10 report](milestones/r-m10-report.md),
  [shortcuts audit](milestones/m10-shortcuts-audit.md), [soak 2026-11-18](notes/soak-2026-11-18.md),
  [soak 2026-11-20](notes/soak-2026-11-20.md).

## Owner decisions that shaped the milestones

- 2026-11-13: M4 targets Our Grand Concert, not URA. "Good" means consistent S (rating 14,500 and up) and S+ (15,900 and up).
- 2026-11-13: URA, Unity Cup, Make a New Track and Grand Masters (M8) are lower priority.
- 2026-11-14: the M4 benchmark exit bar is dropped. The old UmaBot's Grand Concert code was ported instead
  (career starter, post-Finish screens, alarm-clock retry, Recreation picker, fixed event answers, scoring weights).
- 2026-11-14: code from any reference bot may be copied, with a source comment. Game mods and the project's own input
  plugin are allowed. See [CLAUDE.md](../CLAUDE.md).
- 2026-11-18: App Go Live test: not yet. Speed-up switches stay off.

## Next

- 2026-11-21: five careers unattended, 5 of 5 finished with no help (S to S+ 17,092), all taps through the plugin, the
  login bonus passed live after the daily reset ([soak](notes/soak-2026-11-21.md)). Its two fixes (the rank screen's
  confetti, the "eat a lot" events) are merged (39a63cc), not yet run live.
- Still to see live: auto-resume after an owner stop, and the "All Rewards Earned!" popup.
- After the dailies: the [speed and rank roadmap](superpowers/specs/2026-11-21-speed-and-rank-roadmap.md) (timing table
  first, then the built speed switches, SP spending, `failure_cutoff` 10 in the simulator).
- M7 dailies: the design needs the owner's rulings ([draft](superpowers/specs/2026-11-20-m7-dailies-design.md)).
- Champions Meeting (M9) live when a league opens ([M9 questions](milestones/m9-questions.md)).
- Owner questions: [inbox](notes/inbox.md). Latest soak: [2026-11-21](notes/soak-2026-11-21.md).

Home: [Home.md](../Home.md).
