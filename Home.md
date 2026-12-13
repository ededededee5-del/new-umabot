# Umabot

A screen-reading bot that plays Career mode in Umamusume: Pretty Derby (Steam, Global). This note is the vault's start
page; the rules every change follows are in [CLAUDE.md](CLAUDE.md).

## Where things stand

- **[Status](docs/STATUS.md): what is in flight, what's next, what waits on you. Start here.**
- [Inbox for Claude](docs/notes/inbox.md) and [owner decisions](docs/notes/decisions.md)
- [Changes](docs/notes/changes/README.md): every change Claude makes, a log per day and a note per task
- [Claude's memory](docs/notes/claude-memory/MEMORY.md) (on this PC only; edit freely)
- [Progress](docs/PROGRESS.md): milestone checklist, M0 onwards
- [Changelog](CHANGELOG.md)
- [Features later](docs/features-later.md): the owner's parked ideas
- [Shortcuts audit after M10](docs/milestones/m10-shortcuts-audit.md): what still stops unattended careers
- [Incidents](docs/incidents.md): every live-run or PC incident, its cause, fix and test
- [Studio branch triage (2026-12)](docs/notes/studio-branch-triage-2026-12.md): what each `studio/*` and `prewipe/*`
  branch holds and what to do with it
- [Soak 2026-11-18](docs/notes/soak-2026-11-18.md): 3 live careers (S, S, S+), what stopped them and the fixes
- [Handoff 2026-11-21](docs/notes/handoff-2026-11-21.md): moving to another PC (where the code, frames and notes are)
- [Soak 2026-11-21](docs/notes/soak-2026-11-21.md): five careers unattended, 5 of 5 finished with no help
- [First laptop career, all speed-ups on](docs/notes/run-2026-11-22-laptop-first-career.md): 41 min, S 14,821, the timing table
- [Speed and rank, built on the laptop](docs/notes/2026-11-22-speed-rank-offline-build.md): S0, R0, R1, S8, S18, S16; what to check live, in order
- [Simulator calibrated (R7) and the Speed shortfall](docs/notes/sim-2026-11-22-r7-calibration-r8-speed-screen.md): the simulator fits live within 94; more Speed doesn't help, decks do
- [Set up build: simulator A/B](docs/notes/sim-2026-11-22-builds.md): a friend's 9★ Dirt or Late legacy gets the aptitude to A in ~55-60% of simulated careers, rating unharmed
- [Grandmasters vs Grand Concert (simulator)](docs/notes/sim-2026-12-07-grandmasters-vs-gc.md) and [Grandmasters data](docs/notes/grandmasters-data-2026-12-07.md): the new scenario's data, plugin (every screen pauses) and first simulated comparison
- [First career with a Set up build](docs/notes/run-2026-11-22-first-build-career.md): El Condor Pasa Dirt; slot 1 picked and checked live, slot 2 fell back (fixed, checked live), S+ 16,260
- [Soak 2026-11-20](docs/notes/soak-2026-11-20.md): the first overnight run from the app's Go Live, and two branches to review
- [Handoff 2026-12-09](docs/notes/handoff-2026-12-09.md): where the bot stands, what's done, what's next
- [Remaining work 2026-12-13](docs/notes/remaining-work-2026-12-13.md): 23 % done, what's left, Gemini/Claude split
- [Runbook: playing careers](docs/runbooks/careers.md)
- [Runbook: preparing a new Champions Meeting](docs/runbooks/new-cm.md)
- [Runbook: patch day](docs/runbooks/patch-day.md): after every game update, before playing live

## Design

- [Umabot design](docs/superpowers/specs/2026-11-12-umabot-design.md) (the original spec)
- [Restart design](docs/superpowers/specs/2026-11-12-restart-design.md) (milestones come from its §5)
- [Master prompt](docs/MASTER_PROMPT.md) and [blueprint analysis](docs/blueprint_analysis.md)
- Later designs: [M2 playing a career](docs/superpowers/specs/2026-11-12-m2-design.md),
  [M4 Grand Concert](docs/superpowers/specs/2026-11-13-m4-grand-concert-design.md),
  [knowledge-base upgrades](docs/superpowers/specs/2026-11-17-knowledge-base-upgrades-design.md),
  [M9 Champions Meeting offline](docs/superpowers/specs/2026-11-17-m9-cm-offline-design.md),
  [desktop app](docs/superpowers/specs/2026-11-12-app-design.md) ([concept](docs/app-concept/README.md)),
  [app restyle](docs/superpowers/specs/2026-11-17-app-restyle-design.md),
  [M7 dailies (draft)](docs/superpowers/specs/2026-11-20-m7-dailies-design.md),
  [Set up build revamp](docs/superpowers/specs/2026-11-23-set-up-build-revamp-design.md)
- Decisions (ADRs): [0001 Steam only](docs/adr/0001-steam-only-device.md),
  [0002 never spend carats](docs/adr/0002-never-spend-carats.md), [0003 desktop app](docs/adr/0003-desktop-app-ui.md),
  [0004 licences](docs/adr/0004-licences.md), [0005 capture and input](docs/adr/0005-capture-and-input.md),
  [0006 perception](docs/adr/0006-perception.md), [0007 OCR and runtime](docs/adr/0007-ocr-and-runtime.md),
  [0008 navigation](docs/adr/0008-navigation.md), [0009 race simulator](docs/adr/0009-race-simulator.md),
  [0010 game data](docs/adr/0010-game-data.md), [0011 tooling and config](docs/adr/0011-tooling-and-config.md),
  [0012 repo and reuse](docs/adr/0012-repo-and-reuse.md)
- Plans (one per milestone, each links its spec): [desktop app](docs/superpowers/plans/2026-11-12-desktop-app.md),
  [m2a turn loop](docs/superpowers/plans/2026-11-12-m2a-turn-loop.md),
  [milestone 1 foundation](docs/superpowers/plans/2026-11-12-milestone-1-foundation.md),
  [restart m0 m1](docs/superpowers/plans/2026-11-12-restart-m0-m1.md),
  [restart m2 perception](docs/superpowers/plans/2026-11-12-restart-m2-perception.md),
  [m4 grand concert m4.0 m4.1](docs/superpowers/plans/2026-11-13-m4-grand-concert-m4.0-m4.1.md),
  [restart m3 navigation](docs/superpowers/plans/2026-11-13-restart-m3-navigation.md),
  [restart m5 data events skills](docs/superpowers/plans/2026-11-15-restart-m5-data-events-skills.md),
  [restart m6 calibration tuning rollouts](docs/superpowers/plans/2026-11-15-restart-m6-calibration-tuning-rollouts.md),
  [app restyle](docs/superpowers/plans/2026-11-17-app-restyle.md),
  [knowledge base upgrades](docs/superpowers/plans/2026-11-17-knowledge-base-upgrades.md)

## Milestones (`docs/milestones/`)

| Milestone | Report | Owner questions |
|---|---|---|
| M1 | [M1 verification](docs/milestones/m1-verification.md), [restart M1 report](docs/milestones/r-m1-report.md) | |
| M2 | [data session A](docs/milestones/r-m2-data.md), [golden rounds](docs/milestones/r-m2-golden.md) | |
| M3 | [navigation and recovery](docs/milestones/r-m3-report.md) | |
| M4 | [playbook conflicts](docs/milestones/r-m4-conflicts.md), [M4.1 first full career](docs/milestones/r-m4.1-live.md) | |
| M5 | [events, skills, catalogs](docs/milestones/r-m5-report.md), [HP model for recovery skills](docs/milestones/r-hp-skills-2026-11-19.md) | |
| M6 | [simulator calibration and tuning](docs/milestones/r-m6-report.md) | |
| M7 | [meta loop status](docs/milestones/r-m7-status.md) | |
| M8 | [URA, Unity Cup, Trackblazer](docs/milestones/r-m8-report.md) | [M8 questions](docs/milestones/m8-questions.md) |
| M9 | [Champions Meeting offline](docs/milestones/r-m9-offline.md) | [M9 questions](docs/milestones/m9-questions.md) |
| M10 | [M10 report](docs/milestones/r-m10-report.md), [shortcuts audit](docs/milestones/m10-shortcuts-audit.md), [app verification](docs/milestones/app-verification.md) | |
| Other | [owner report 2026-11-13](docs/milestones/owner-report-2026-11-13.md), [desktop app verification](docs/milestones/app-verification.md), [knowledge-base report](docs/milestones/r-kb-report.md), [session briefs](docs/milestones/session-briefs.md) | [packets](docs/milestones/packets-questions.md) |

## Game reference (`docs/reference/`)

- [Reference README](docs/reference/README.md): what the owner sent and what each piece is for
- [Grand Concert playbook](docs/reference/grand-concert-playbook.md)
- [Game knowledge](docs/reference/game-knowledge/README.md): [training formulas](docs/reference/game-knowledge/01_training_formulas.md),
  [scenarios](docs/reference/game-knowledge/02_scenarios.md), [rating and rank](docs/reference/game-knowledge/03_rating_and_rank.md),
  [career strategy](docs/reference/game-knowledge/04_career_strategy.md), [race mechanics](docs/reference/game-knowledge/05_race_mechanics.md),
  [inheritance and skills](docs/reference/game-knowledge/06_inheritance_and_skills.md), [master.mdb](docs/reference/game-knowledge/10_game_data_master_mdb.md)
- [Knowledge bases 2026-11-17](docs/reference/knowledge-base-2026-11-17/README.md)
- [master.mdb findings](docs/reference/master-mdb-findings.md)
- Erzzy's Global reference document: `docs/reference/umamusume-global-reference-document.txt` (plain text, open it
  from the file list)

## Research (`docs/research/`)

- [First research round](docs/research/2026-11-12-research.md), [community sites](docs/research/2026-11-16-community-sites.md)
- [Speed-ups summary](docs/research/umabot-speedups/00-SUMMARY.md) ([folder README](docs/research/umabot-speedups/README.md))
- Logic survey: [training](docs/research/logic-survey/01-training.md), [events, races, skills](docs/research/logic-survey/02-events-races-skills.md),
  [Grand Concert and URA](docs/research/logic-survey/03-grand-concert-ura.md), [Unity and Trackblazer](docs/research/logic-survey/04-unity-trackblazer.md),
  [simulators](docs/research/logic-survey/05-simulators.md)
- Other bots (blueprints): [Umaplay](docs/research/blueprints/01-umaplay.md), [UAT](docs/research/blueprints/02-uat-samsulpanjul.md),
  [AutoDerby](docs/research/blueprints/03-steve1316-autoderby.md), [MAA sim data](docs/research/blueprints/04-maa-sim-data.md)
- [A run plan for each owned trainee](docs/reference/trainee-runs.md): the decks to set up, each trainee's deck, readiness and fixes (2026-11-22)
- [Guide pile per owned trainee](docs/reference/trainee-guides/README.md) (29 notes, 2026-11-22) and [Grand Concert guides](docs/reference/grand-concert-guides.md)
- [Trainee guides](docs/research/trainee-guides.md), [weak trainees](docs/research/weak-trainees.md),
  [CM22 advice](docs/research/cm22-advice.md), [CM23 advice](docs/research/cm23-advice.md), [CM24 advice](docs/research/cm24-advice.md), [Real app style](docs/research/real-app-style.md)

## Tools

- [Simulator](docs/simulator.md), [deck optimizer](docs/tools/deck_optimizer.md), [parent advisor](docs/tools/parent_advisor.md)
- [Code health](docs/code-health.md)
- [Input plugin `umabot_input`](plugins/umabot_input/README.md), [test fixtures](tests/fixtures/README.md),
  [community roster summary](data/roster_community_README.md)

## Notes

New notes go in [docs/notes](docs/notes/README.md). Templates (run, soak, milestone) are in `docs/templates/`: in a new
note, run **Templates: Insert template** from the command palette (Ctrl+P).
