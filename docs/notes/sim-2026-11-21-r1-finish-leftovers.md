---
date: 2026-11-21
type: sim
change: R1 kb.finish_leftovers
---
# R1: spend the leftover SP at Finish (simulator A/B)

Part of the [speed and rank roadmap](../superpowers/specs/2026-11-21-speed-and-rank-roadmap.md) (R1). Back to
[Home](../../Home.md).

## Why

On 200 simulated careers (live deck, Maruzensky and Kitasan) the bot finishes with a median of 30-34 SP unspent, p90
127. The probe (`tools/measure_scan_taps.py`'s sibling, run 2026-11-21) found two causes in equal numbers: the trainee
plan's `skills_skip` skills from the owner's guide (Medium Straightaways ○, Prepared to Pass, Up-Tempo) and skills a
little dearer than what's left. `kb.finish_leftovers` (off by default) spends what the best set leaves, at the Career
complete visit only, on `skills_skip` skills that still add rating; never a × skill, never a second version.

## Pass rule (written before the run)

Paired seeds, both rotation trainees, live deck: dev seeds 0-299 (600 careers a side), holdout 1000-1149 (300 a side).
Pass: pooled mean rating up by more than 2 SE on dev and on holdout, P(rating >= SS 17,500) not lower on either, and
completion not lower. The change can only add skills at the very end, so a pass is expected; the run measures how much.
Even on a pass it stays off until the owner rules on buying skills his guide skips.

## Result

`python tools/sim_ab.py --set kb.finish_leftovers=true --seeds 0:300 --holdout 1000:1150 --jobs 6`, 2026-11-21:

| Set | Trainee | P >= SS | Mean rating | P >= SS+ | Completed |
|---|---|---|---|---|---|
| dev (300) | Maruzensky | 21.0% -> 22.7% (+1.7 +- 0.7 pp) | 16,658 -> 16,704 (+46 +- 5) | 1.7% -> 1.7% | +0 |
| dev (300) | Kitasan Black | 2.3% -> 3.7% (+1.3 +- 0.7 pp) | 15,666 -> 15,737 (+71 +- 8) | 0.0% -> 0.3% | +0 |
| **dev pooled (600)** | | **11.7% -> 13.2% (+1.5 +- 0.5 pp)** | **16,162 -> 16,220 (+59 +- 5)** | 0.8% -> 1.0% | +0 |
| holdout (150) | Maruzensky | 16.0% -> 19.3% | 16,528 -> 16,578 (+49 +- 8) | 0% -> 0% | +0 |
| holdout (150) | Kitasan Black | 2.0% -> 3.3% | 15,657 -> 15,712 (+55 +- 10) | 0% -> 0% | +0 |
| **holdout pooled (300)** | | **9.0% -> 11.3% (+2.3 +- 0.9 pp)** | **16,093 -> 16,145 (+52 +- 6)** | 0% -> 0% | +0 |

**Pass** on every part of the rule. Caveats: the simulator hasn't been calibrated against the 11-21 careers yet (roadmap
R7), and it can't say whether the skipped skills matter for the veteran's races later (Team Trials, Champions Meeting):
that is why the guide skips them. **Owner to rule**: turn `kb.finish_leftovers` on (in
`umabot/policy/scenarios/grand_concert/config.yaml`) or keep the guide's skip list absolute. Live check after: SP left
at Finish in `umabot career-report`.

## Status check (2026-12-07, master prompt item R-2)

- **On, and in effect.** The owner ruled "R1 on" on 2026-11-22 ([decision log](decisions.md)); commit `bb90e80`
  set `kb.finish_leftovers: true` in `umabot/policy/scenarios/grand_concert/config.yaml`. Loading the Grand Concert
  scenario for every distance group (none, short, mile, medium, long) gives `finish_leftovers = True`; no config file
  in `config/` overrides it. The skill flow uses it on the last visit only (`policy/flows/skills.py`,
  `where == "end"`), and the simulator does the same (`sim/adapter.py`).
- **SP left at Finish.** The main PC's run DB (`runs/umabot.sqlite`, read from a copy) has no finished career with R1
  on: its last finished careers are from 2026-11-21, before the switch, and the 11-24 career is still open at turn 42.
  The two careers played with R1 on ran on the laptop, whose run DB isn't on this PC; their run note gives the career
  report's numbers: **SP left 23** (f27d227e2836) and **SP left 4** (71d326f11115), both under 30
  ([laptop run](run-2026-11-22-laptop-first-career.md)).
- Before R1, the main PC's last 12 finished careers (2026-11-17 to 11-21, `umabot career-report --last 12`) left
  0 to 39 SP, mean 19.2; 3 of the 12 left 30 or more (36, 37, 39).
- **Verdict: R-2 done.** Two careers is thin evidence; the next finished careers' `career-report` line ("SP left")
  should stay under 30. If one doesn't, look at its last `skills:` decision row (offers and points) first.
