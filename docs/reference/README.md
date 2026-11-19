# Reference material from the owner (2026-11-13)

Read-only knowledge for building and tuning the bot's decisions (M4 onwards). Nothing here is code the bot runs.

| What | Where | Use it for |
|---|---|---|
| **Trainee guide**, filled by the owner: all 115 Global trainees with running style, distance, surface, stat targets, training priority, skills to buy and skip, deck (main, budget and alternates), parents and sparks, extra races, notes with hidden events, and a "Grand Concert reference" sheet (stat caps, rating formula, rank thresholds, deck templates, lesson and song plan, stamina by distance, sources) | `data/trainee_guide.xlsx`; machine-readable copy `data/trainee_plans.json` (`tools/trainee_guide_to_json.py`) | The per-trainee plan M4 follows. The owner chose (2026-11-13) to treat all 115 as fair game: a blank "Use? (Y)" means yes, and only N excludes one. |
| **Game knowledge** (compiled 2026-11-03, Global client about 1.35.3): training, failure and energy formulas, scenarios (Grand Concert tokens and songs, Unity, Trackblazer, Grand Masters), the exact rating formula and rank thresholds, turn-by-turn career strategy, race mechanics, inheritance and skills, and a prioritised improvement list | `docs/reference/game-knowledge/` (10 notes plus `data/`: stat score table, rank thresholds, skill rating per SP for 742 Global skills, base training tables) | The M4 value function (score actions by rating gain), the failure and gain formulas, energy and race planning, skill buying. |
| **Umamusume Reference Document, Global Edition** by Erzzy (terms with Kireina), CC BY-NC | `docs/reference/umamusume-global-reference-document.txt` | Community strategy and mechanics: training strategy, required stamina, racing styles, skills, support cards, uma-specific tips, Team Trials and Champions Meeting. Banner reviews and tier lists in it are dated. |
| **Grand Concert playbook**, merged from 5 owner-sent guide videos, 3 full UG runs found on YouTube, the trainee guide and the game-knowledge notes: 91 rules with confidence and sources, the turn map, a song table, checkpoint targets for S/S+, restart signals (owner decisions), 22 source conflicts, and 20 new screen readings | `docs/reference/grand-concert-playbook.md`; per-video notes in `docs/reference/videos/` | The starting rule set for M4. Resolve the conflicts table with master.mdb, on-screen checks or test runs before relying on those rules. |

| **Knowledge bases** sent by the owner on 2026-11-17: A (rules, plus master.mdb data appendices D1–D14) and B (46 creator guide transcripts) | `docs/reference/knowledge-base-2026-11-17/` (its README lists what matches the repo, the known errors, and how to use them) | The knowledge-base upgrades (`docs/superpowers/specs/2026-11-17-knowledge-base-upgrades-design.md`), Grand Masters, Trackblazer, CM, parents. |

## Cautions
- **Licences.** The game-knowledge zip also held AGPL-3 source (mee1080/umasim, Kotlin) and GPL-3 data (UmaTools), plus a master.mdb export script. They are kept outside the project, in the read-only reference library at `C:\Users\edede\uma_ref\D\game-knowledge-2026-11-03\`. CLAUDE.md's rule stands: GPL and AGPL code is ideas only, never copied. Note 07's remark that AGPL is "fine for a private bot" is not this project's rule unless the owner changes it.
- **Numbers.** These are community reverse-engineering and may be JP-tuned (umasim). Confirm against master.mdb or what the bot reads on screen before relying on them. The game's own data wins over any guide.
- **Old bot.** The game-knowledge notes refer to the owner's old UmaBot (`uma-data`, `rules v7`, `RunPlan`). Those names don't exist in this build; read them as ideas.

## Video notes (`docs/reference/videos/`)

Per-video notes behind the [Grand Concert playbook](grand-concert-playbook.md):

- [How To Make Good Umas in Grand Live (LWcPt4Oxblw)](videos/LWcPt4Oxblw.md)
- [BEST Grand Live Guide! (EVERYTHING Explained) (mIB8xBRyK1Q)](videos/mIB8xBRyK1Q.md)
- [Simple Fixes To Get Better Grand Live Runs (oKgEfnwMXIc)](videos/oKgEfnwMXIc.md)
- [7 Essential Tips To Get Higher Rating In Grand Concert (Live) Scenario](videos/Rgrwkf8fjSQ.md)
- [Run: Oguri Cap [Starlight Beat] (Mile), Grand Concert, UG4 21,449, mostly-SR deck](videos/run-kdsnygXu6dI.md)
- [Run: Grass Wonder [Saintly Jade Cleric] (Long, Late Surger), Grand Concert, UG8 23,393](videos/run-mFAAdyQvFrI.md)
- [Run: Mejiro McQueen (Long, Pace), Grand Concert, UG5 22,014](videos/run-pa784w7_9bE.md)
- [Grand Concert career runs on YouTube: search log (2026-11-13)](videos/runs-search.md)
- [Grand Concert Career Guide - How to Optimize and get Higher Ratings (tkPmZLgA6sc)](videos/tkPmZLgA6sc.md)
