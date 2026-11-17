# Knowledge-base upgrades (option B) — design

Date: 2026-11-17. Owner's choice: option B ("add the missing data, then the Grand Concert upgrades one at a time,
each tested in the simulator before it's used live").

## Intent

The owner supplied two knowledge bases on 2026-11-17:

- **A** `UMAMUSUME_BOT_KNOWLEDGE_BASE.md` (~930 KB): rules (Parts 0–10) plus data appendices D1–D14 from Global
  master.mdb (2026-09-07) and community datasets (2026-11-08..17).
- **B** `UMAMUSUME_YOUTUBE_KNOWLEDGE_BASE.md` (~110 KB): rules from 46 creator guide transcripts.

The goal is a higher Grand Concert rating: the bot averages S (~14,900 to 17,366 live), and A/B describe the path to
SS+/UG. A gap analysis (2026-11-17, this session) found that most of the data already matches the repo exactly:
stat-score table, rank thresholds, race calendar, lessons, courses and caps. It also found eight Grand Concert gaps
and a few data gaps. This design covers those.

## Goals

1. Keep both files in the repo, so later sessions and the `uma-domain` skill can use them.
2. Fill the data gaps: missing gold skills in the skill rating table, missing support-card event titles, and spark
   odds written into the docs.
3. Make eight Grand Concert policy upgrades (U1–U8 below). Each one is behind a config switch, is measured in the
   simulator against the current policy on paired seeds, and is kept only if it wins.
4. Confirm the kept set with a few live careers, the way M6 was confirmed.

## Non-goals

- Other scenarios (Trackblazer, URA Meek duels, Unity Wit-maxx, Grand Masters). That is option C, later.
- Evo skills (not on Global yet), Team Trials runner choice, deck selection, the Independent Training benchmark.
- Replacing the repo's affinity data. It is more complete than A's D10 (A lacks 5 trainees and has lower values for
  350 pairs).
- Re-tuning every scorer weight from scratch. Only weights an upgrade touches get searched.

## Anti-goals (a failure even if it "works")

- Copying a number from A or B over a simulator-tuned value without a paired test. Both files call their numbers
  heuristics (A, Provenance: "tune with logs").
- A lower goal-race completion rate. Objectives stay hard constraints. An upgrade that wins rating while losing more
  careers is rejected.
- Breaking live play. Every upgrade defaults to off until it passes, and the hard rules (carats, dry_run, stop when
  unsure) are untouched.

## Constraints

- The test harness is `umabot sim --trainee T --careers N --seed S --set k=v --compare-set k=v --deck live --jobs J`.
  It runs config A and config B on the same seeds and prints the paired difference.
- **Trainees:** test on a fixed panel of three owned trainees with different distances. Kitasan Black (medium, Front),
  El Condor Pasa (mile, Pace) and Maruzensky (sprint/mile, Front), all on the live deck. One trainee alone overfits.
- **Acceptance rule** (M6's, extended to the panel; docs/milestones/r-m6-report.md):
  - Tune on 200 seeds per trainee (1..200). Holdout on 400 fresh seeds per trainee (13001..13400).
  - Keep an upgrade only when all three hold on the holdout:
    1. the gain pooled over the panel is > 2 SE;
    2. no trainee's paired difference is below −2 SE;
    3. no trainee's completed-career count drops by more than 1%.
- **Baseline** is today's `config.yaml` (HEAD 5132ec5). The held Wit candidate (1.486 → 1.9318, r-m6-report) is not
  applied up front. It goes into U3's search.
- **Step 0, simulator sanity (before any upgrade):**
  - Run the baseline on the panel and compare goal completion with live. Live: El Condor Pasa and Maruzensky both
    completed their careers (S 15,176 and S+ 17,366).
  - If the sim fails more than 10% of a panel trainee's careers, refit `RACE_SCORE_SCALE` (`umabot/sim/mechanics.py`)
    per distance group first, using the live goal results in the run DB. The open "race_scale refit" item says the
    Kitasan-fitted 2.4 fails Mile 31/100.
  - Without this, gate 3 above measures the race model, not the upgrade.
- The simulator has known gaps (r-m6-report §1): Power runs 25–30% high, recovery skills score 0, and the fan scale is
  fitted to one live point. Also, `umabot/sim/grand_concert.py` calls itself experimental: its technique cadence
  and some weights are unverified. An upgrade whose effect depends mostly on a known gap needs a live check before
  being trusted. That applies to U1, U2 and U4 (the token block) and to U5.
- Upgrades land one at a time, in the order below, each tested on top of the ones already kept. They interact
  (tokens ↔ song planner ↔ energy lessons).
- TDD per project rules. ruff, mypy and pytest stay green. Each kept upgrade is its own commit, pushed.

## Approaches considered

1. **Copy A's Part 8 algorithm wholesale** (new scorer). Rejected: it throws away the M6-tuned scorer (+877 on
   holdout, confirmed live), and A's weights are untested guesses.
2. **Copy A/B numbers into the existing config.** Rejected: an anti-goal. Several disagree with tuned values for
   unknown reasons.
3. **Chosen: add each missing *mechanism* to the current scorer behind a switch, then let the simulator pick its
   weight.** A/B give the mechanism and a starting value. The paired test decides the rest.

## Part 1 — Knowledge and data (no behaviour change)

- **D-1** Copy both files to `docs/reference/knowledge-base-2026-11-17/` and add a README with what each holds,
  provenance, and the known errors found in review: D4's rest rows (+30/+20/+10) contradict A's own Part 4.3; B's
  summer rest +50 is wrong (master.mdb says +40); D10 affinity is incomplete. Point `docs/reference/README.md` and the
  `uma-domain` skill at it.
- **D-2** Skills: add the gold skills A's D8 has and `docs/reference/game-knowledge/data/skill_rating_global.csv` lacks
  (the review named Crescent Gale, Sharp Arc and Master of Declines, 508 each; 10 skills in all). The source of truth
  is the local master.mdb copy (`tools/export_catalog.py` or the CSV's own exporter). Use A's D8 only to cross-check.
  If master.mdb lacks a skill, it isn't on the owner's client, so leave it out.
- **D-3** Events: import the D14 titles missing from `data/events.json` (107), but only Global trainee and support
  events. Skip the JP-only Grand Masters/L'Arc ones. Reuse `tools/import_events.py`'s format. Existing entries win
  when both have a title.
- **D-4** Spark odds (B Part G: blue-star odds by final stat <600 / 600–1099 / ≥1100; white odds about 20%, ◎ 25%,
  gold-to-white 40%) go into `docs/reference/game-knowledge/06_inheritance_and_skills.md`. Docs only for now. They
  matter for farming our own parents, which is out of scope.

## Part 2 — Grand Concert upgrades

Each upgrade gets a config switch under the Grand Concert `config.yaml` (`scorer.kb.<name>.enabled`, default
`false`) plus its weights. The decision log records its term, so live decisions can be audited.

**U1 — Token value in training.** Today `TurnDecider.train_terms` ignores `FacilityRead.performance_gain`, and event
"perf" lines score 0.
- New term `tokens`: Σ type points × value_per_point(turn) × scarcity(type).
- `value_per_point` starts at A's 0.6 stat-equivalent early, falling to 0.3 late, converted to rating like the other
  terms. Zero after the last concert (T72).
- `scarcity` raises a type the next song is short of, and Visual (no card earns it, per lessons.py).
- The same value replaces `events.token_value` for event lines.
- Search: the value scale and the early/late split.

**U2 — Song planner.** It replaces the greedy "any learnable song first" in `planner/lessons.py` with a plan per
concert period. The live flow (`flows/lessons.py`) stays the executor.
- Aim for ≥3 songs before each concert (Great Success, +10 all stats). Don't start techniques when the period's song
  pattern can't be finished before the concert (B Part C lesson-count rule).
- Allow holding a song bought right after a concert to count toward the next pattern.
- Cap Classic at about 4 songs per period and bank tokens (A 6.4).
- Track songs learned toward 16 (lyric gold hint) and 18 (I Wanna Win with You) by their deadlines (Senior early Nov,
  Senior late Dec).
  - "18" means 18 *bought* songs. That is 20 on the in-game album count ("Learned x/23"), which also counts Make
    Debut! and GIRLS' LEGEND U.
  - Settled in `docs/reference/master-mdb-findings.md` C-13. `concerts.json`'s `special_songs: 20` is the album
    count.
- Track friendship-song % against B's targets (≥10% by end of Junior, ≥35% by Senior). This one is a logged measure
  only, not a hard rule.
- Pattern data: `grand_concert/data/lessons.json` and `songs.json` (same as A's D12).
- **Open for the builder:** whether the live Lessons screen shows the technique count toward the next song. If not,
  the planner keeps its own count from the decision log, and when that count is unsure it pauses and saves a frame.

**U3 — Guts and Wit weights.** A's Grand Concert UG builds want Guts 1000–1300 and Wit 1100–1150. The repo has
`stat_weight.guts 0.1513` and `wit_soft_cap 765`. Search `stat_weight.guts`, `wit_soft_cap` and the per-trainee
targets' Guts/Wit on the panel. No new code, only a config search, so it runs after U1/U2 change the token flow.
Only the shared Grand Concert scorer weights (`stat_weight.*`, `wit_soft_cap`, and the held Wit candidate) are
searched. The 115 per-trainee plans (`data/trainee_plans.json`) are left alone. Fitting them on three trainees and
shipping the result to all 115 would be guesswork.

**U4 — Energy lessons over rest; lessons after the scan.**
- Today lessons are bought before the training scan, and energy lessons rank below stats.
- New: when the decider would Rest (or Recreation for energy), and an energy technique is learnable and its cost
  doesn't break U2's plan, learn it and train instead.
- B: use them from Year 2. Hold one for a surprise 3-Speed rainbow.
- Needs the lesson decision to be able to run after the turn decision. Both live (`flows/turn.py:70`) and the sim
  (`sim/adapter.py:296` before `:328`) buy lessons first today. Change both in the same commit, so the sim keeps
  testing what live plays.

**U5 — Unique-level fan milestones and Akikawa.**
- Each unique level is +170 rating (A 2.3). The checks are 60k fans by Senior early Feb, 70k plus Akikawa green bond
  by Senior early Apr, and 120k at Senior year-end.
- The live bot reads fans (`TurnState.fans`) and has a fan-race planner for fan goals (`planner/races.py`). Add
  "virtual fan goals" for these checks, so the race planner schedules G1/G2 races in A-aptitude categories when behind
  pace.
- Akikawa's bond: value training on Akikawa's facility until green (the sim has `AKIKAWA_GREEN = 60`).
  - The screen read can't tell her bar apart (`FacilityRead.bonds` is unlabelled).
  - The packets do: partner ids above 100 are scenario NPCs (`device/packets/turn.py:59`). CLAUDE.md allows packets
    as a state source (owner, 2026-11-14), with screen reading as the fallback.
  - So the Akikawa term reads her bond from packets when `packets.read_state` is on. When it's off, or her bond isn't
    in the packet, the term is 0: no guess. This is the first decision input taken from packets, so it gets its own
    tests and a decision-log line naming the source.
  - The fan part works from the screen either way.
- **Builder checks** the 120k check's turn (repo flags turn 71 as unconfirmed, C-05).
- The sim's fan scale is fitted to one live point, so U5 needs a live check before its sim gain is trusted.

**U6 — Longer bond value.** `old_bot.early_turns 17` fades bond value to 26% by turn 17. A says every card should
reach 80 bond by turn 24–30. B: three not-yet-orange cards on one facility = take it.
- Search `early_turns` (17 → 24/30) and `bond_late_factor`.
- Add an optional "multi-bond" bonus: n non-orange cards ≥ 3 adds a term. Searched, not assumed.

**U7 — Mood and failure rules.** Repo: Recreation only at Bad mood (Normal before camp or a goal race); failure
cutoff 7% (20% with 2+ rainbows; hard cap 20). A: outing when mood ≤ Good and no training is ≥ 1.3× an average turn;
failure ≤ 10% default, 20% exceptional, never above 25% except Wit. Search `recreation_mood_max` (BAD → NORMAL) and
`failure_cutoff` (7 → 10). **The hard cap of 20 stays.** Raising it is not in scope.

**U8 — Skill shop.** In `skills/pick.py` and `data/skills.py`:
- The aptitude multipliers already exist (`data/skills.py:28,99-104`), and the sim already scores with them. What
  drops B/C skills is the A/S filter in `matches_aptitudes` (`skills.py:107-111`).
- Relax that filter so the multiplier does the work: B/C ×0.9, D–F ×0.8, G ×0.7.
- The filter also checks surface, which the multiplier ignores. Test relaxing distance/style only, and also
  relaxing surface.
- The three new golds come from D-2.
- No Lucky Seven rule: B says never buy it, but for rating alone it scores 174 like any white. Leave it buyable for
  rating careers, and exclude it only in CM builds (config/cm).
- Tested with the sim's skill purchase on, as M6 did.

## Order of work

D-1 → D-2 → D-3 → D-4 (data, one commit each), then U8 (small, independent), U1, U2, U4, U3, U6, U7, U5. Reasons:
tokens and the song planner change what training is worth, so the weight searches (U3, U6, U7) come after them. U5
comes last because its sim result is the least trustworthy and it needs a live check.

## Live confirmation

- **Mid-plan check:** after the token block (U1, U2, U4) is kept in the sim, run one live Grand Concert career with
  the owner's OK, before the weight searches build on it. The decision log should show token terms and planned songs
  doing what the sim says. Three or more songs should be bought before each concert.
- **Final check:** once all the kept upgrades are in, run 3–4 live careers with the owner's OK (one per panel trainee,
  plus one more).
Compare with the post-M6 live baseline (S, mean 14,923; best S+ 17,366). The loop stays off until the owner restarts
it.

## Left to the builder

- Exact term formulas, file layout and test design, inside the switches and acceptance rule above.
- Search grids (M6 used ×0.7/×1.3 coordinate steps).
- Whether an upgrade needs a new reader. If so: fixtures from `tests/fixtures/`, and unverified screens pause.

## Calls made in this design (owner may overrule)

- The test panel is Kitasan Black, El Condor Pasa and Maruzensky. Acceptance needs three things: a pooled gain, no
  trainee worse by more than 2 SE, and completion not down by more than 1%. Tune on 200 seeds per trainee, holdout on
  400.
- Step 0 refits the sim's race model first, if the panel's simulated goal completion is far from live.
- The baseline is today's config. The held Wit candidate goes into U3's search.
- U3 searches the shared weights only. The per-trainee plans are left alone.
- Akikawa's bond comes from packets when they're on. With packets off, there's no Akikawa term.
- One live career goes in mid-plan, after the token block.
- The failure hard cap of 20 stays.
- Lucky Seven stays buyable for rating careers.
- Spark odds are docs only.
- The affinity data stays as it is.
