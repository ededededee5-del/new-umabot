# UmaBot game knowledge (compiled 2026-11-03, Global client ~1.35.3)

Research on Umamusume: Pretty Derby (Global/Steam) gathered from wikis, databases, community spreadsheets and docs, YouTube transcripts, and open-source simulators' code.
Written so Claude Code can use it to make UmaBot smarter. Start with [`07_bot_improvements.md`](07_bot_improvements.md).

| File | What's in it |
|---|---|
| [`01_training_formulas.md`](01_training_formulas.md) | Stat-gain formula, failure-rate formula, energy, card placement and hint odds, rest/recreation odds, race rewards, consecutive-race penalties |
| [`02_scenarios.md`](02_scenarios.md) | URA, Unity Cup, Trackblazer (full shop table), Grand Concert (tokens, songs), Grand Masters (coming to Global in December) |
| [`03_rating_and_rank.md`](03_rating_and_rank.md) | **Exact rating formula, stat score curve, skill rating per SP, rank thresholds up to Legend, every known way to raise rank, UG/UF checkpoints** |
| [`04_career_strategy.md`](04_career_strategy.md) | Turn-by-turn rules: bonding, rainbows, summer, energy, mood, races, conditions, acupuncturist, raffle, uma-specific secrets, when to restart |
| [`05_race_mechanics.md`](05_race_mechanics.md) | Race formulas (HP, spurt speed, acceleration, skill activation, rushing), required stamina chart, aptitude multipliers |
| [`06_inheritance_and_skills.md`](06_inheritance_and_skills.md) | Spark odds, affinity, what a finished career generates, skill buying for racing strength |
| [`07_bot_improvements.md`](07_bot_improvements.md) | Prioritised list of changes to UmaBot backed by this research |
| [`08_videos.md`](08_videos.md) | Notes from 4 transcribed rank videos, plus ~35 more guide videos by topic, and how to pull more transcripts |
| [`09_sources_and_tools.md`](09_sources_and_tools.md) | Every source: wikis, spreadsheets, tools, code repos, news |
| [`10_game_data_master_mdb.md`](10_game_data_master_mdb.md) | Reading exact Global data from the game's own master.mdb on your PC |

## data/
- `stat_score_table.csv`: exact rating score for every stat value 0–2500, plus the marginal value of each point (verified against GameWith and UmaTools anchors).
- `rank_thresholds.csv`: G … SS+, UG–US with sub-tiers, Legend family bounds.
- `skill_rating_global.csv`: 742 Global skills with official `grade_value` (rating points), base SP cost and rating per SP (from Global master data v1.35.3 via UmaTools).
- `training_tables_umasim_JP.csv`: base training values and failure constants per facility and level for URA, Unity, Trackblazer, Grand Concert and Grand Masters (JP balance; see the caveats in `01`).

## tools/ and reference/ (not in this folder)
In this project these live in the read-only reference library, `C:\Users\edede\uma_ref\D\game-knowledge-2026-11-03\`
(AGPL and GPL material: ideas only, see `docs/reference/README.md`).

## tools/
- `extract_master_mdb.py`: read-only exporter for the game's master.mdb (tested on a synthetic DB).

## reference/
- `umasim/`: key Kotlin source from mee1080/umasim (AGPL-3): training calculator, failure and rest/outing/race prediction, support card math, race formulas and constants, and the calculators and stores for Unity (aoharu), Trackblazer (climax, incl. shop items), Grand Live (live) and Grand Masters (gm).
  Also JP scenario research memos (`scenario_memos_JP/`).
- `umatools/`: UmaTools' Global master skill snapshot and skill rating by aptitude CSV (GPL-3).

## Caveats
- Formulas are community reverse-engineering. umasim values are tuned to JP. Global Unity Cup was rebalanced on 2026-07-01, so confirm numbers against master.mdb or on-screen readings before relying on them.
- UmaBot's `uma-data` already holds GameTora's events, skills, cards, races and calendar, uma.moe's career statistics, and UmaTools' skill values. This folder adds mechanics, formulas, strategy and rank knowledge on top, and doesn't duplicate those.
