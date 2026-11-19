# M6: Simulator Calibration, Tuning, Rollout Planner Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Meet the M6 exit: rating at least the greedy policy's plus a measurable gain on the simulator benchmark, confirmed by live careers.

**Architecture:** First make the simulator trustworthy: record the live deck, compare live careers (run DB turn states) with simulated ones turn by turn, and fit the simulator's knobs until the curves agree. Then tune the greedy scorer's weights offline on the calibrated simulator (paired, common-random-number comparisons). Then try a rollout decider in the simulator (each candidate action played out with the greedy policy); it goes live only if its simulated gain is clearly above noise. Live careers from the back-to-back loop confirm the result.

**Tech Stack:** Python 3.12, the existing simulator (`umabot/sim`), `umabot sim`, the run DB (`runs/umabot.sqlite`), autoresearch-agent for the weight search.

**Spec:** [`docs/superpowers/specs/2026-11-12-restart-design.md`](../specs/2026-11-12-restart-design.md) (M6 row: "rating ≥ greedy + measurable gain on the simulator benchmark, confirmed by a few live careers"; Benchmark: "the career simulator is the benchmark, confirmed with a few live careers"), `docs/MASTER_PROMPT.md` (M6 row).

## Global Constraints

- Never spend carats; nothing here adds an input path. The live bot changes only through the scenario config (weights) and, if Task 5 passes its gate, a decider behind a config flag that defaults off.
- A tuned weight set ships only if its paired gain over the current config is > 2 standard errors on >= 400 simulated careers AND the next live careers are not worse than the M5 baseline (A+ 13,591 and 13,720).
- master.mdb read-only from a copy; copied code names its source.
- Commits pass ruff, ruff format, mypy. `datasets/` and `runs/` stay git-ignored.

## Review Focus

1. A live career with gaps in its turn states (resumes, recoveries): the comparison skips missing turns, never interpolates.
2. Simulated careers that fail a goal (end early): excluded from per-turn medians after their last turn, counted separately.
3. Overfitting the simulator to two careers: a knob change is kept only when it improves the fit on every live career, and each knob stays within a documented plausible range.
4. A rollout decider slower than the watchdog allows (90 s hang): its per-turn budget stays <= 30 s.
5. Tuned weights that win on the simulator by exploiting a simulator flaw (e.g. the HP-less skill values): live confirmation is required before shipping.

---

### Task 1: Live-vs-simulator comparison report

**Files:** Create `umabot/sim/calibrate.py`, command `umabot sim-calibrate` in `umabot/cli/main.py`; test `tests/sim/test_calibrate.py`.

**Interfaces:**
- `live_curve(db: Path, career_id: str) -> dict[int, Point]` where `Point = {stats: dict[str,int], skill_pts: int, energy: int}` from `turns.state_json` (latest row per turn).
- `sim_curve(trainee: str, deck: str, n: int, seed: int) -> dict[int, Band]` (`Band`: p10/p50/p90 per stat and skill points per turn) from `Career` runs, careers that ended counted out after their last turn.
- `compare(live: list[dict[int, Point]], sim: dict[int, Band], checkpoints=(12,24,36,48,60,72,77)) -> list[Row]` with per-stat ratio live/sim-median and whether live is inside p10-p90.
- CLI prints the table and an overall fit score: mean |log(live/sim_p50)| over checkpoints x stats.

- [ ] Tests on a temp run DB with a fake curve and a two-career fake sim: ratios, missing turns skipped, ended careers dropped. RED, implement, GREEN, commit `feat(sim): sim-calibrate compares live careers with simulated ones`.

### Task 2: Record the live deck

**Files:** Modify `umabot/policy/start.py` (Support Formation: save the frame to the run folder as `support_formation.png` before Start Career!); the deck identified by eye goes into `config/sim_live_deck.yaml` (card ids or names with limit breaks, comment naming the frame).

- [ ] Test: the starter's Support Formation step writes the frame (fake run dir). RED, implement, GREEN, commit.
- [ ] After the next live career start, read the frame, write `config/sim_live_deck.yaml`, commit `data(sim): the live deck`.

### Task 3: Calibrate the simulator

**Files:** Modify `umabot/sim/mechanics.py` / `career.py` knobs (only ones marked ASSUMPTION or with a stated range), `docs/milestones/r-m6-calibration.md`.

- [ ] Run `umabot sim-calibrate` for e64b14974f80 and 78ff236629ca with the live deck; record the table.
- [ ] Change one knob at a time; keep it only if the fit score improves on both careers (Review Focus 3). Each kept change gets a test pinning the new value with its reason, and a line in the calibration doc. Target: every checkpoint stat within 15 % of the live value, skill points within 25 %.
- [ ] Commit per knob: `fix(sim): calibrate <knob> to live careers`.

### Task 4: Tune the scorer weights on the calibrated simulator

**Files:** autoresearch setup under `.autoresearch/` (git-ignored); the winning overrides into `umabot/policy/scenarios/grand_concert/config.yaml`; results in `docs/milestones/r-m6-report.md`.

- [ ] `/autoresearch-agent:setup` with target `umabot/policy/scenarios/grand_concert/config.yaml` (scorer and gates sections only) and eval `umabot sim --trainee "Gilded Shrine" --careers 400 --deck <live> --compare-config <candidate>` (metric: paired mean rating difference; direction: up).
- [ ] Run the loop; keep the best set that passes the ship rule (Global Constraints). Commit `tune(gc): scorer weights from the calibrated simulator (+N rating, SE M)`.

### Task 5: Rollout decider (simulator first)

**Files:** Create `umabot/sim/rollout.py` (`RolloutDecider(base, n_rollouts, budget_s)`: for each candidate action from the turn's options, copy the career (`copy.deepcopy`), take the action, play to the end with the base (greedy) policy, mean rating; pick the best); flag in `umabot sim` (`--rollouts N`); tests `tests/sim/test_rollout.py`.

- [ ] Tests: deterministic seeds give the same pick; the decider never returns an action outside the options; it stops at its time budget and falls back to the base pick. RED, implement, GREEN, commit.
- [ ] Measure on 200 seeds vs greedy (paired). Record in the M6 report. If the gain is > 2 SE and the per-turn time fits 30 s, write a follow-up plan for the live state mapping (live reads -> simulator state); otherwise record the result and stop here.

### Task 6: Live confirmation

- [ ] With the tuned config, let the back-to-back loop play >= 2 live careers; record ranks and ratings against the M5 baseline in `docs/milestones/r-m6-report.md`. If live is worse, revert the weights (one commit) and record why.
