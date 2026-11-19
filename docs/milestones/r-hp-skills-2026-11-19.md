---
date: 2026-11-19
type: milestone
milestone: M5 follow-up (skill shop)
branch: worktree-agent-a0ac482b9a771673f
status: done
---
# HP model for recovery skills (2026-11-19)

Branch `worktree-agent-a0ac482b9a771673f` (cut from `restart`). Gap: [M5 report](r-m5-report.md), "Recovery and
stamina skills simulate at 0". Why it matters: one Kikuka Sho was lost on stamina ([M6 report](r-m6-report.md)).

## Root cause

`tools/sim/uma-skill-tools/tools/gain.ts` built both solvers with `hp: NoopHpPolicy`. That policy's `recover()` does
nothing, `hasRemainingHp()` is always true and the last spurt is always full. So a heal changes nothing and its gain is
exactly 0 at any stamina. A stamina shortfall costs nothing either: a speed skill's gain was the same at Stamina 500
and 1100.

The other two suspects were ruled out:
- The adapter passes the trainee's real stats (`umabot/policy/skills/pick.py` `skill_gains`).
- The bot doesn't drop heals before the sim. It skips only negative, skip-listed and unknown skills.

The tool already has the game's model, `GameHpPolicy` in `HpPolicy.ts`. Its own `RaceSolverBuilder` uses it by
default; only `gain.ts` didn't. It matches [05 race mechanics](../reference/game-knowledge/05_race_mechanics.md):
- max HP = distance + 0.8 × stamina × style coefficient;
- HP per second = 20 × (v − v_base + 12)² / 144, × the guts term in the late race;
- the slower-spurt pick when HP can't cover a full spurt (15 + 0.05 × Wit % per candidate).

Heals use the skill data's own size (white 1.5 %, gold 5.5 % of max HP).

Reproduction (Kyoto 3000, Pace, Speed 1100, Power 900, Guts 400, Wit 500, 100 samples, seed 1):

| | Stamina 500 | Stamina 1100 |
|---|---|---|
| Corner Recovery ○, before | 0.00 | 0.00 |
| Straightaway Adept, before | 0.67 | 0.67 |
| Corner Recovery ○, `--hp` | 1.20 | 4.36 |
| Straightaway Adept, `--hp` | 0.33 | 0.47 |

## What was built

- `gain.ts --hp` races both umas with `GameHpPolicy`. Its random number generator is seeded from `--seed` without
  drawing on the tool's other streams. Without `--hp` the tool runs exactly as upstream (UMABOT.md records the change).
- `SkillGainSim(hp=..., stamina_bonus=...)` (`umabot/sim/skill_gain.py`) passes `--hp` and adds `stamina_bonus` to
  the trainee's Stamina. The cache key carries the HP model, so the old cache rows stay valid for the switch-off path.
- The switch is `kb.hp_skills` (`umabot/policy/scenarios/kb.py`): `enabled: false` and `stamina_bonus: 400`.
  `umabot/supervisor/wiring.py` `skill_sim()` builds the shop's simulator from it.

Where `stamina_bonus: 400` comes from: 05_race_mechanics.md, under the required-stamina chart: "In career races,
subtract ~400 (hidden bonus)". That bonus is what makes Stamina 500 short and Stamina 1100 plenty for a career race.
The bot's own career need table agrees: `CAREER_STAMINA_NEED` is 600 × 1.2 = 720 at 3200 m late in the career,
against chart 1060 − 400 = 660. Without the bonus, raw Stamina 500 on 3000 m is so short that a white heal barely
helps (1.20), and 1100 sits right at the edge (4.36).

## Skill-sim results with the switch on

(Trainee Speed 1100, Power 800, Guts 400, Wit 800, Pace A, +400 career stamina, 200 samples, gains in バ身. "off" is
the switch off at Stamina 500.)

| Course | Skill | off | Sta 300 | 500 | 700 | 900 | 1100 |
|---|---|---|---|---|---|---|---|
| Kyoto 3000 | Breath of Fresh Air (gold heal) | 0 | 21.44 | 22.08 | 12.77 | 4.97 | 2.65 |
| Kyoto 3000 | Corner Recovery ○ (white heal) | 0 | 4.03 | 8.76 | 4.21 | 2.33 | 2.65 |
| Kyoto 3000 | Straightaway Adept (speed) | 0.70 | 0.62 | 0.28 | 0.40 | 0.66 | 0.67 |
| Kyoto 3200 | Breath of Fresh Air | 0 | 8.81 | 25.66 | 22.62 | 14.06 | 8.21 |
| Kyoto 3200 | Corner Recovery ○ | 0 | 0.30 | 6.75 | 8.84 | 4.67 | 4.40 |
| Kyoto 3200 | Straightaway Adept | 0.65 | 0.51 | 0.41 | 0.33 | 0.45 | 0.51 |
| Tokyo 2400 | Breath of Fresh Air | 0 | 9.03 | 0.02 | 0 | 0 | 0 |
| Tokyo 2400 | Corner Recovery ○ | 0 | 3.50 | 0.02 | 0 | 0 | 0 |
| Tokyo 2400 | Straightaway Adept | 0.59 | 0.06 | 0.49 | 0.59 | 0.59 | 0.59 |

Crowded Calm (the "Calm in a Crowd" kind of white heal) gave the same numbers as Corner Recovery ○. The tool rolls
`is_surrounded` at random (`ActivationConditions.ts`), and a mid-race heal is worth the same wherever it fires.

What it shows:
- **Long races:** heals now have a real value when Stamina is short. Kyoto 3200 is the plan's Long course, and the
  heals there still count at Stamina 1100. The chart's 3200 m rows already assume two or three gold heals.
- **Medium:** heals are about 0 once Stamina is plenty for the course (Tokyo 2400 from 500 up).
- **Speed skills:** they're worth less when the trainee runs out of HP (2400 m at 300: 0.06 against 0.59). Where
  Stamina is enough, they're unchanged.
- **Heal value peaks near the edge of running out.** A trainee far short gets less from one white heal than one a
  little short. That is the game's behaviour too: she runs out either way.

## Simulator panel

`python tools/sim_panel.py --compare-set kb.hp_skills.enabled=true --jobs 4` (no live bot was running):

| Seeds | Kitasan | El Condor Pasa | Maruzensky | Pooled | Verdict |
|---|---|---|---|---|---|
| tune 1..200 | +0 ± 0 | +0 ± 0 | +0 ± 0 | +0 ± 0 | REJECT |
| holdout 13001..13400 | +0 ± 0 | +0 ± 0 | +0 ± 0 | +0 ± 0 | REJECT |

Completion was +0 % throughout.

**The panel can't see this change.** The career simulator's skill visit (`umabot/sim/adapter.py` `visit_skills`)
calls `plan_skills` with no gains at all: it never runs uma-skill-tools. Its race model (`umabot/sim/career.py`
`race_score`) also ignores the skills a trainee owns. So "B better in 0 %" is exactly what should happen, and the
acceptance rule's first condition (a gain over 2 SE) can't be met.

The panel also has no long-distance trainee. Its three are medium, mile and sprint.

**Verdict: REJECT under the acceptance rule; the switch stays off.** The code is in, and it can't change anything
while `kb.hp_skills.enabled` is false.

## Not done (and why)

- Wiring the gains into the career simulator. It needs both:
  - a Node call per offer per visit: about 4 s each, and 1,200 careers per panel;
  - a race model in which owned skills change the result.

  That is new model work, not a fix.
- `GAIN_RATING` (60 per バ身) wasn't retuned. With the HP model, a gold heal on 3000-3200 m can simulate at 10-25
  バ身, which is 600-1,500 rating points. That outweighs every other term in the shop. It's the right direction for a
  stamina-short long-distance career, but it hasn't been tested. A cap on the gain, or a separate weight for heals, may
  be needed before the switch goes on.
- The Long course is always Kyoto 3200 (`config/sim_courses.yaml`), not the career's actual long goal (Kikuka 3000,
  Arima 2500).

## Verification

- Tests (new):
  - `tests/sim/test_skill_gain.py`:
    - `test_without_the_hp_model_the_tool_runs_as_before`
    - `test_the_hp_model_passes_the_hp_flag_and_the_career_stamina_bonus`
    - `test_gains_with_and_without_the_hp_model_are_cached_apart`
    - slow, real tool:
      - `test_a_recovery_skill_is_worth_more_at_stamina_500_than_1100_on_3000_m` (6.47 against 3.30)
      - `test_a_recovery_skill_stays_near_zero_when_stamina_is_plenty`
      - `test_without_the_hp_model_a_recovery_skill_is_worth_nothing`
      - `test_the_hp_model_leaves_a_speed_skill_unchanged_when_stamina_is_plenty` (exactly equal at 2400 m, Stamina 1200)
  - `tests/supervisor/test_bot.py`:
    - `test_the_skill_sim_follows_the_hp_skills_switch`
    - `test_hp_skills_is_off_by_default`
- `pytest tests/sim tests/policy tests/supervisor/test_bot.py`: 770 passed, 1 failed. The failure is
  `test_calibrate.py::test_a_support_event_raises_the_stats_of_that_cards_own_events`, which already fails on
  `restart`.
- The slow tests pass with `-m "slow or not slow"`.
- Pre-commit (ruff, ruff format, mypy) passed.
- No live run. Nothing was run against the game.

## Questions for the owner

1. Turn `kb.hp_skills.enabled` on (in `umabot/policy/scenarios/grand_concert/config.yaml`) for long-distance trainees,
   even though the panel can't measure it? If so, should the heal gain be capped first (see `GAIN_RATING` above)?
   The real test would be a live long-distance career that reaches Kikuka Sho.
