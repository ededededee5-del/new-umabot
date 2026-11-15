# Planner / decision AI

## hzyhhzy/UmaAi  — https://github.com/hzyhhzy/UmaAi
- What: open-source Umamusume scenario simulator and decision analyser. Evaluates training, rest, outing, race and scenario-specific actions and suggests moves for the highest final career score (score-maximisation, not racehorse building).
- Contents: career simulator, hand-written policy, Monte Carlo search, neural-network inference, training-data generation and model-training code.
- Method (from README): generate many varied mid-career positions → run MCTS on each to get policy + value labels → train a net → replace the hand policy in rollouts with the net and repeat. README says 1–2 generations are usually enough; the value head lets searches stop early and cuts per-turn cost a lot.
- Track record: README says some scenarios' high-score records were based on this repo (results not detailed for compliance reasons).
- State input: does NOT read the game itself. Main program accepts structured state from a local `thisTurn.json`, the UmamusumeResponseAnalyzer data dir ("urafile" mode), or a local websocket. Users supply state via OCR, manual input, or other means.
- License: MIT.
- Status: author quit the game in early 2026; unmaintained; others invited to continue.
- Branches (via GitHub API): BuZheng, Cook, Cook2, LArc, Legend, NNInputV2, UAF, Uaf_testcard, grandMasters, highpt1, master, test1, testmarkdown1, backup*. README recommends `UAF` as the most complete base for new work.
- Weights: not stated whether trained weights are included.
- JP-only numbers; Global calibration required (stat caps and some mechanics differ, e.g. Global per-scenario caps since 2026-07-01).

### Integration idea for UmaBot
1. Guard-review + pin `grandMasters` and `UAF` branches. Build in their own env.
2. Write an adapter: UmaBot's parsed turn state → UmaAi `thisTurn.json` schema; UmaAi's chosen action → UmaBot action.
3. Cross-check UmaAi's simulator against umasim's scenario calculators (already planned in M6) on the same seeds/turns.
4. Run its NN training offline overnight on Global-calibrated sims.

## xulai1001/UmaSimulator — https://github.com/xulai1001/UmaSimulator
- Fork of UmaAi. MIT. README mentions a manual-input version (2024-06) and OCR as an unfinished task. Scenario list not stated. Used as the source for UmaGrandMaster.

## KevinPoteau/UmaGrandMaster — https://github.com/KevinPoteau/UmaGrandMaster
- Browser (JS) turn-by-turn Grand Masters career sim with Oguri Cap and a fixed deck.
- Scenario logic adapted from UmaAi `grandMasters` via the xulai1001 fork (MIT, credited).
- Covers: card placement, training gains, energy/failure/mood/bonds/hints, facility levels, Knowledge Fragments/Table, Goddess' Wisdom, year-end GM races, racing-streak penalty, card chain events.
- Use: readable JS reference for Grand Masters rules; good test oracle for M8.

## Already in use by the project (for reference)
- mee1080 umasim (scenario calculators) — planned cross-check in M6.
