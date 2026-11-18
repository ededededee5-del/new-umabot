# Features later

Ideas the owner wants, parked until the bot runs careers unattended and the app is up (owner, 2026-11-17: "refine
over everything and add features at a later date"). Newest at the bottom. Each entry says where the idea comes from and
what it would touch.

## Career goals: Rank, Ace, Parent (from the old UmaBot) — added 2026-11-18

The old bot (`C:\Users\edede\uma_ref\own\umabot`) had a Goal setting per run plan: `race` (default) plus three others.
Today the new bot plays one way, close to Rank: it maximises the final rating (weights tuned in the simulator) while
clearing the career's goal races. Ace and Parent don't exist yet.

| Goal | What it changes in the old bot | Where (old bot) |
|---|---|---|
| **Rank**: final career rating | Training blends from race value to rating value between turns 48 and 72 (rating from turn 1 failed the Classic goals in 84 % of simulated Special Week careers). A stat point is valued by the rating it adds at the stat's *expected end* value (the score curve is convex). Skill points are valued as rating; skills are bought as a knapsack on real rating points, removing a negative (x) skill counts as the best deal. No shopping before the last Inspiration (hints keep stacking), except before a goal race. Optional Power target (Speed + Power route). | `uma_bot/game/decide/training.py` (`_stat_value_base`, `_rating_value`), `decide/skills.py`, `decide/home.py`; weights `rank_from_turn` 48, `rank_full_turn` 72, `power_target` in `rules_base.py` |
| **Ace**: a racer for Team Trials / Champions Meeting | Stamina floor by distance without the career's +400 (short 300, mile/dirt 600, medium 800, long 1000) and Wit at least 400; +100 skill value for every gold skill. | `uma_bot/game/planner.py` (`ACE_STAMINA`, `goal_targets`), `decide/skills.py` (`ace_gold_bonus`) |
| **Parent**: legacy / spark farming | Stat floors Speed 1100, Stamina 600, Power 600 (600+ can give a 3-star blue spark, past 1100 the chance doubles). Buys as many skills as the points allow (each is a white-spark chance; gold counts double, uniques never). Adds G1 races for affinity and sparks, even in Grand Concert. | `planner.py` (`PARENT_FLOOR`), `decide/skills.py` (`parent_skill_value`), `game/indie.py` (agenda `parent`) |

For the new bot this would be a per-profile `goal` (`config/profiles/*.toml`), read by the Grand Concert scenario's
scoring (`umabot/policy/scenarios/grand_concert/`) and the skill shop (`umabot/policy/flows/skills.py`), plus a picker
in the app. Each goal needs its own simulator check (`umabot/sim/`) before it plays live: Ace and Parent trade rating
for other things, so "better" needs its own measure (race stats at the floors; sparks for Parent).
