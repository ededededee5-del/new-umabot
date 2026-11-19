# Knowledge-base upgrades (option B) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Raise the bot's Grand Concert rating using the owner's two knowledge bases. First add the missing data, then
add eight policy upgrades. Each upgrade sits behind a switch and is kept only if a paired simulator test says it wins.

**Architecture:** The new data goes into the existing files (skill rating CSV, `data/events.json`, docs). Each policy
upgrade adds a mechanism to the tuned scorer and planners (`umabot/policy/...`) under a new `kb:` section of the Grand
Concert `config.yaml`, and every switch defaults to off. A new panel tool runs config A against config B on three
trainees and applies the acceptance rule. Kept upgrades flip their switch on in `config.yaml`.

**Tech Stack:** Python 3.12, pydantic, pytest, ruff, mypy. The simulator is `umabot.sim` (`umabot sim`) and the
skill sim is the Node `tools/sim/uma-skill-tools`. master.mdb is read from a read-only copy.

**Spec:** [`docs/superpowers/specs/2026-11-17-knowledge-base-upgrades-design.md`](../specs/2026-11-17-knowledge-base-upgrades-design.md) (approved by the owner 2026-11-17,
including the mid-plan live career). Knowledge files: A = `UMAMUSUME_BOT_KNOWLEDGE_BASE.md`, B =
`UMAMUSUME_YOUTUBE_KNOWLEDGE_BASE.md`, both saved in `docs/reference/knowledge-base-2026-11-17/` by Task 2.

## Global Constraints

- Never spend carats. Never weaken the carat guard or `Actor` checks.
- `config/umabot.yaml` keeps `dry_run: true`. Live runs use the scratchpad tap config, and only with the owner's OK
  for that run.
- master.mdb is opened read-only, from a copy (`?mode=ro`).
- When unsure: stop and save the frame, never guess. A new term whose input is unknown contributes 0, and it logs why.
- Every upgrade switch defaults to off (`enabled: false` or the old behaviour) until its acceptance test passes.
- **Acceptance rule (spec):**
  - Panel: `[Gilded Shrine to Glory] Kitasan Black`, El Condor Pasa and Maruzensky, all on `--deck live`.
  - Tune on seeds 1..200 per trainee. Holdout on seeds 13001..13400 per trainee.
  - Keep an upgrade only when all three hold on the holdout:
    1. the pooled paired gain is > 2 SE;
    2. no trainee's paired difference is below −2 SE;
    3. no trainee's completion drops by more than 1%.
- Copy nothing from A/B over a tuned value without that test. Cite the source section (for example
  `# KB-A 8.3`) on every number taken from the files.
- TDD. `.venv\Scripts\python -m pytest -q` passes; ruff and mypy pass (pre-commit).
- Every commit ends with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`. Push after every commit with
  `git push github restart:refs/heads/new-umabot/restart`.
- Simulator results go into `docs/milestones/r-kb-report.md`: one section per task, with the command, n, mean ± SE
  per trainee, pooled, completion and the verdict.

## Review Focus

1. **The token wallet is unknown.** `state.performance` is None whenever Lessons aren't open. The token term must
   still value gains, with only Visual treated as scarce, and must not raise. Test in Task 6.
2. **The bot wants an energy lesson but none is learnable when Lessons opens.** It must come back, decide again once,
   and Rest. No second visit, no loop. Test in Task 8.
3. **A resume or recovery in the middle of the energy-lesson detour.** The scratch is lost. The memory flag
   `energy_lesson_turn` must stop a second visit on the same turn. Test in Task 8.
4. **A concert boundary.** The per-period song and technique counters must reset when the concert turn passes, and
   also on a career resumed from memory saved before the concert. Test in Task 7.
5. **Packets off, stale, or missing Akikawa.** The Akikawa term is 0 and the decision log records `source: none`.
   A packet from another turn is never used. Test in Task 13.

---

### Task 1: Panel harness and simulator sanity (spec Step 0)

**Files:**
- Create: `tools/sim_panel.py`
- Create: `docs/milestones/r-kb-report.md`
- Test: `tests/tools/test_sim_panel.py`
- Possibly modify: `umabot/sim/mechanics.py` (`RACE_SCORE_SCALE`), `umabot/sim/career.py` config (see Step 6)

**Interfaces:**
- Consumes: `umabot.sim.runner.build_config`, `run_many`, `compare` (returns `n`, `rating_diff`, `rating_diff_se`,
  `complete_diff`, ...), and `_sim_deck` from `umabot/cli/main.py` for `--deck live`. Move it to `umabot/sim/deck.py`
  if it can't be imported cleanly.
- Produces:
  - `PANEL: tuple[str, ...]`, the three trainee cards.
  - `Verdict(keep: bool, pooled: float, pooled_se: float, per_trainee: dict[str, dict[str, float]], reasons:
    list[str])`.
  - `verdict(per_trainee: Mapping[str, Mapping[str, float]]) -> Verdict`, where each value is a `compare()` dict.
  - CLI: `python tools/sim_panel.py --set k=v ... --compare-set k=v ... --seeds tune|holdout [--jobs N]
    [--trainees all|NAME]`, which prints the per-trainee lines, the pooled line and `KEEP` or `REJECT: <reasons>`.
  - `--baseline-only` prints `summarize()` per trainee, with completion and mean rating.

- [ ] **Step 1: Write the failing tests** in `tests/tools/test_sim_panel.py`.
  - `test_keep_when_pooled_gain_clears_two_se_and_nobody_loses`: three dicts with `rating_diff` 120, 90, 60,
    `rating_diff_se` 40 each, `complete_diff` 0. Expect `keep is True`.
    - Pooled is the n-weighted mean of the diffs. Its SE is `sqrt(Σ n_i² se_i²) / Σ n_i`.
  - `test_reject_when_one_trainee_is_worse_by_two_se`: diffs 300, 300, −90 with SE 40. Expect `keep is False` and a
    reason naming the third trainee.
  - `test_reject_when_completion_drops_over_one_percent`: `complete_diff` −0.015 on one trainee. Expect `keep is
    False`.
  - `test_reject_when_pooled_gain_is_noise`: diffs 30, 20, 10 with SE 40. Expect `keep is False`.
- [ ] **Step 2: Run them and see them fail.**
  `.venv\Scripts\python -m pytest tests/tools/test_sim_panel.py -q` fails with an ImportError.
- [ ] **Step 3: Implement `verdict` and the CLI** in `tools/sim_panel.py`.
  - Seed ranges: tune `range(1, 201)`, holdout `range(13001, 13401)`.
  - `--trainees NAME` runs one trainee, for quick looks. A verdict needs all three.
- [ ] **Step 4: Run the tests and see them pass.**
- [ ] **Step 5: Baseline sanity.**
  - Run: `python tools/sim_panel.py --baseline-only --seeds tune --jobs 6`.
  - Record completion per trainee in `r-kb-report.md` §0. Live reference from the run DB: every finished career of
    each panel trainee completed (El Condor Pasa S 15,176, Maruzensky S+ 17,366, the Kitasan careers in r-m6-report).
- [ ] **Step 6: Refit only if needed.**
  - If every trainee completes ≥ 90%, record "no refit" and skip this step.
  - Otherwise, add `race_scale_by_distance: dict[str, float]` (short, mile, medium, long) to the sim Career config.
    Its default is today's `RACE_SCORE_SCALE` (2.4) for every group, so nothing changes until it's set.
  - Then fit the failing trainee's distance group. Pick the smallest scale whose baseline completion reaches ≥ 90% on
    seeds 1..200. Confirm it on seeds 13001..13400.
  - Test: `tests/sim/test_mechanics.py::test_race_scale_by_distance_defaults_to_the_global_scale`.
  - Record the new value and both completion rates.
- [ ] **Step 7: Commit and push.**
  Message: `feat(sim): panel harness with the knowledge-base acceptance rule; baseline sanity`.

### Task 2: Knowledge files and spark odds in the docs (spec D-1, D-4)

**Files:**
- Create: `docs/reference/knowledge-base-2026-11-17/UMAMUSUME_BOT_KNOWLEDGE_BASE.md`, copied byte for byte from
  `C:\Users\edede\.claude\uploads\fbd890a7-9a39-4dbd-a878-3bcf0c1b2a1e\3df7e0a1-UMAMUSUME_BOT_KNOWLEDGE_BASE.md`
- Create: `docs/reference/knowledge-base-2026-11-17/UMAMUSUME_YOUTUBE_KNOWLEDGE_BASE.md`, from `...\92e59cd6-...`
- Create: `docs/reference/knowledge-base-2026-11-17/README.md`
- Modify: `docs/reference/README.md`, `docs/reference/game-knowledge/06_inheritance_and_skills.md`,
  `.claude/skills/uma-domain/SKILL.md` (wherever the skill lists its references)

- [ ] **Step 1: Copy both files and check the hashes.** `sha256sum` of each copy must equal its source.
- [ ] **Step 2: Write the README.**
  - What each file holds: A Parts 0–10 are rules, D1–D14 are data; B Parts A–N.
  - Provenance, from each file's own notes.
  - Which repo file each appendix matches (from the gap analysis): D2/D3/D5/D12/D13 are identical to the repo, D8 is
    newer, D10 is less complete.
  - Known errors: D4's rest rows (+30/+20/+10) contradict A 4.3. B's summer rest +50 is wrong (master.mdb +40). D10
    lacks 5 trainees, and the repo's `data/affinity.json` wins.
  - The rule: where they disagree, master.mdb-derived data beats creator numbers, and simulator-tuned values change
    only through the acceptance rule.
- [ ] **Step 3: Write the spark odds** into `06_inheritance_and_skills.md` as a new section citing B Part G.
  - Blue stars by final stat: < 600 → 90/10/0 %; 600–1099 → 50/45/5 %; ≥ 1100 → 20/70/10 % for 1/2/3★.
  - Each stat has about a 20% chance of being the one that sparks.
  - White about 20% per skill or G1 win, ◎ 25%, gold-to-white 40%.
  - Pink about 25% per A-aptitude.
- [ ] **Step 4: Link them.** Add a line in `docs/reference/README.md` and in the `uma-domain` skill's reference list.
- [ ] **Step 5: Commit and push.** Message: `docs(reference): the owner's two knowledge bases (2026-11-17) and spark odds`.

### Task 3: Missing skills in the rating table (spec D-2)

**Files:**
- Create: `tools/add_missing_skills.py`
- Modify: `docs/reference/game-knowledge/data/skill_rating_global.csv` (rows appended)
- Test: `tests/tools/test_add_missing_skills.py`

**Interfaces:**
- Produces: `missing_rows(con: sqlite3.Connection, have: set[int]) -> list[dict[str, str]]`, returning rows in the
  CSV's columns: `id,name,rarity,grade_value,base_cost,rating_per_sp,group_id,disabled_in_career,condition_1,
  description`.
  - Sources: `skill_data` (`id`, `rarity`, `grade_value`, `group_id`, `condition_1`, `disable_singlemode`) and
    `text_data` (category 47 is the name, 48 the description).
  - `single_mode_skill_need_point.need_skill_point` gives `base_cost`.
  - `rating_per_sp = round(grade_value / base_cost, 3)`. It's blank when the cost is blank.
- CLI: `python tools/add_missing_skills.py --mdb COPY [--write]`. Without `--write` it only prints.

- [ ] **Step 1: Make a fresh read-only copy.** Copy the game's master.mdb (path in CLAUDE.md) to the scratchpad, then
  open it with `file:...?mode=ro`.
- [ ] **Step 2: Write the failing test** against a tiny SQLite built in the test with the four tables and two
  skills, one of them already in `have`.
  - `test_missing_rows_returns_only_new_ids_in_csv_columns` checks the name, the grade, the cost and
    `rating_per_sp`.
  - `test_missing_rows_skips_skills_without_a_name`.
- [ ] **Step 3: Run it and see it fail. Implement. Run it and see it pass.**
- [ ] **Step 4: Run it against the copy without `--write`.**
  - Crescent Gale, Sharp Arc and Master of Declines must appear, or be reported missing from master.mdb. A skill that
    isn't in master.mdb isn't on the owner's client, so leave it out.
  - Cross-check the grade and cost of each new row against A's D8 (grep the name). A difference is a stop: report it
    and don't write.
- [ ] **Step 5: Run with `--write`, then check the catalogue.**
  - Run `.venv\Scripts\python -m pytest tests/data tests/policy/test_skills_flow.py -q`.
  - Add `tests/data/test_skills.py::test_new_golds_are_in_the_catalogue`, which asserts the three names, or the
    subset found, load with grade 508.
- [ ] **Step 6: Commit and push.** Message: `data(skills): gold skills master.mdb has and the rating table lacked`.

### Task 4: Missing event titles (spec D-3)

**Files:**
- Create: `tools/import_kb_events.py`
- Modify: `data/events.json` (records appended, `meta.kb_import` added)
- Test: `tests/tools/test_import_kb_events.py`

**Interfaces:**
- Produces: `parse_d14_line(line: str) -> dict | None`.
  - Input: a D14 bullet such as `- **Title** — Top: Speed +10; Etsuko Otonashi bond +5 || Bottom: Guts +10`.
  - Output: an `events.json` record `{"title", "owner", "owner_type", "story_id": null, "source": "KB-A D14",
    "choices": [{"index", "text": null, "outcomes": [[kind, value], ...]}]}`, with `owner` and `owner_type` taken from
    the D14 subsection header.
  - Outcome kinds are the ones `tools/import_events.py` writes: `speed`, `stamina`, `power`, `guts`, `wit`, `energy`,
    `mood`, `sp`, `hint`, `bond`, `all_stats`. Read that module and the chooser's `_effect` for the exact
    spellings, and reuse its helpers where possible.
  - It returns None, and the line is skipped, when any outcome text isn't one of those patterns, or the line holds a
    `※` condition, or it holds CJK characters. No guessed outcomes.
- CLI: `python tools/import_kb_events.py KB_A_PATH [--write]`. It prints the count added, the count skipped and the
  reasons.

- [ ] **Step 1: Write the failing tests.**
  - `test_parses_two_choice_line`: the "Exhilarating! What a Scoop!" line gives two choices, `[["stamina","+10"],
    ["bond","+5"]]` and `[["guts","+10"],["bond","+5"]]`.
  - `test_conditional_line_is_skipped`: the "A Three-Legged Race" line returns None.
  - `test_existing_titles_win`: merging a parsed record whose title is already in `events.json` leaves the existing
    record unchanged.
  - `test_cjk_line_is_skipped`.
- [ ] **Step 2: Run them and see them fail. Implement. Run them and see them pass.**
- [ ] **Step 3: Dry run against `docs/reference/knowledge-base-2026-11-17/UMAMUSUME_BOT_KNOWLEDGE_BASE.md`.**
  - Expect at most 107 added. The JP-only Grand Masters and L'Arc lines should be skipped.
  - Record the counts in `r-kb-report.md` §D-3.
- [ ] **Step 4: Write, then run the event-chooser tests.** `.venv\Scripts\python -m pytest tests/policy -q -k event`
- [ ] **Step 5: Commit and push.** Message: `data(events): support and trainee events from KB-A D14 that events.json lacked`.

### Task 5: U8 — the skill shop scores B/C aptitude skills instead of dropping them

**Files:**
- Modify: `umabot/data/skills.py:107-111` (`matches_aptitudes`)
- Modify: `umabot/policy/skills/pick.py` (`plan_skills`), its callers in `umabot/policy/flows/skills.py` and
  `umabot/sim/adapter.py:227`
- Modify: `umabot/policy/scenarios/grand_concert/config.py` and `config.yaml`, adding a new `kb:` section
- Test: `tests/data/test_skills.py`, `tests/policy/test_skill_pick.py` (create it if no pick test file exists)

**Interfaces:**
- Produces the `KbConfig` pydantic model on `GCConfig.kb`. Every later task adds its sub-model here. This task adds
  `skill_filter: Literal["strict", "multiplier", "multiplier_surface"] = "strict"`.
- `matches_aptitudes(info, aptitudes, rule: str = "strict") -> bool`:
  - `strict` is today's behaviour.
  - `multiplier` accepts a style or distance condition at any grade from B up. The rating is already scaled by
    `apt_mult`. Ground still needs A/S.
  - `multiplier_surface` relaxes ground to B too.
- `plan_skills(..., apt_rule: str = "strict")` passes the rule through. The live and sim callers read
  `config.kb.skill_filter`.

- [ ] **Step 1: Write the failing tests.**
  - `test_strict_drops_a_b_distance_skill`.
  - `test_multiplier_keeps_a_b_distance_skill_at_point_nine`: the skill is accepted, and `apt_mult` is 0.9.
  - `test_multiplier_still_drops_c_ground_unless_surface_rule`.
  - `test_kb_section_defaults_leave_behaviour_unchanged`: `GCConfig.load().kb.skill_filter == "strict"`.
- [ ] **Step 2: Run them and see them fail. Implement. Run them and see them pass.**
- [ ] **Step 3: CM builds never buy Lucky Seven.**
  - If `config/cm/*.yaml` or the M9 skill pick has an exclusion list, add `Lucky Seven` there, with a test, citing
    `# KB-B H.4`.
  - If it has none, append the item to `docs/milestones/m9-questions.md`. Don't build a new mechanism.
- [ ] **Step 4: Run the panel.**
  - Tune: `python tools/sim_panel.py --compare-set kb.skill_filter=multiplier --seeds tune --jobs 6`, then the same
    with `multiplier_surface`.
  - Holdout: take the better one to `--seeds holdout`.
- [ ] **Step 5: Apply the verdict.** If KEEP, set `kb.skill_filter` in `config.yaml` to the winner. Record it in the
  report either way.
- [ ] **Step 6: Commit and push.** Message: `feat(skills): B/C-aptitude skills scored at their multiplier (KB U8; <verdict>)`.

### Task 6: U1 — token value in training and events

**Files:**
- Create: `umabot/policy/value/tokens.py`
- Modify: `umabot/policy/planner/turn.py` (`TurnDecider.train_terms`)
- Modify: `umabot/policy/events/chooser.py:186-188`
- Modify: the GC `config.py` and `config.yaml` (`kb.tokens`)
- Test: `tests/policy/test_tokens.py`, `tests/policy/test_turn_decider.py` (or the existing turn-decider test file)

**Interfaces:**
- Produces `TokensConfig`: `enabled: bool = False`, `early_value: float = 2.4`, `late_value: float = 1.2`,
  `scarce_mult: float = 1.5`.
  - 2.4 and 1.2 are KB-A 8.3's 0.6 / 0.3 stat-equivalent × `points_to_rating` 4.0.
  - `scarce_mult` is a start value, searched in Step 5.
- `token_price(turn: int, last_concert: int, cfg: TokensConfig) -> float`: rating points per token. It falls
  linearly from `early_value` at turn 1 to `late_value` at `last_concert`, and is 0 after `last_concert` (72).
- `token_value(gain: Mapping[str, int], wallet: Mapping[str, int] | None, turn: int, last_concert: int, cfg:
  TokensConfig) -> float`.
  - It sums points × price, multiplying a type by `scarce_mult` when it's `vi` (Visual) or the wallet's lowest type.
  - With `wallet=None`, only `vi` counts as scarce.
- `train_terms` adds `terms["tokens"]` when `kb.tokens.enabled` and `read.performance_gain` is non-empty.
  - The wallet is `state.performance`, or `memory`'s last known wallet if one exists. Don't add a new reader.
- The chooser scores `performance` outcome lines with the same `token_price`, when enabled. Today they score 0.

- [ ] **Step 1: Write the failing tests.**
  - `test_price_falls_from_early_to_late_and_is_zero_after_the_last_concert`: turn 1 → 2.4, turn 72 → 1.2,
    turn 73 → 0.
  - `test_visual_and_the_scarcest_type_count_more`.
  - `test_unknown_wallet_only_visual_is_scarce`. This is Review Focus 1.
  - `test_train_terms_has_no_token_term_when_disabled`, which pins the baseline.
  - `test_train_terms_adds_tokens_for_a_rainbow_read`.
  - `test_event_performance_line_scores_when_enabled`.
- [ ] **Step 2: Run them and see them fail. Implement. Run them and see them pass.**
- [ ] **Step 3: Check that the sim supplies the inputs.** `FacilityRead.performance_gain` is filled by
  `sim/adapter.py:162`, and the wallet by `:144`. Assert both in `tests/sim/test_adapter.py` with one simulated
  turn.
- [ ] **Step 4: Run the panel on tune seeds** with `--compare-set kb.tokens.enabled=true`.
- [ ] **Step 5: Small search.** Try `early_value` ×0.5/×1/×1.5 and `scarce_mult` 1.0/1.5/2.0 on the tune seeds, one
  key at a time. Take the best to the holdout.
- [ ] **Step 6: Apply the verdict.** If KEEP, turn it on in `config.yaml` with the searched values and a comment
  citing KB-A 8.3 and the report.
- [ ] **Step 7: Commit and push.** Message: `feat(policy): performance tokens valued in training and events (KB U1; <verdict>)`.

### Task 7: U2 — song planner

**Files:**
- Modify: `umabot/policy/planner/lessons.py` (`lesson_pick`)
- Modify: `umabot/policy/memory.py`, adding period counters
- Modify: `umabot/policy/flows/lessons.py`, which builds the context and counts per period
- Modify: `umabot/sim/adapter.py:212-222` (`spend_lessons`), which builds the same context from `car.gc`
- Modify: the GC `config.py` and `config.yaml` (`kb.songs`)
- Test: `tests/policy/test_lesson_planner.py` (extend the existing lesson-pick tests if they live elsewhere)

**Interfaces:**
- Produces the frozen dataclass `LessonContext` in `planner/lessons.py`:
  `points: Mapping[str,int]`, `energy: int | None`, `turn: int | None`, `concert_turns: Sequence[int]`,
  `period_songs: int`, `period_techniques: int`, `songs_total: int`, `cfg: SongsConfig | None`,
  `tokens: TokensConfig | None` (Task 6; the waste guard prices tokens with it, and it's skipped when None).
- `lesson_pick(cards: Sequence[LessonCard], ctx: LessonContext) -> LessonCard | None`.
  - With `cfg` None or `cfg.enabled` false it is exactly today's greedy pick. Every existing lesson-pick test must
    still pass, only with the call shape updated.
- Produces `SongsConfig`: `enabled: bool = False`, `classic_song_cap: int = 4` (KB-A 6.4),
  `classic_turns: tuple[int,int] = (25, 48)`, `cap_exempt_tiers: int = 2` (the friendship and SP song tiers of
  `SONG_TIERS` stay buyable past the cap), `waste_guard: bool = True`.
- Memory: `period_songs: int = 0`, `period_techniques: int = 0`, `period_concert: int | None = None` (the concert turn
  these counts lead up to). When the next concert turn differs from `period_concert`, both counts reset. The live flow
  and the sim do this identically.
- Planner rules when enabled, in order:
  1. A learnable song is bought while `period_songs < 3`, as today (Great Success, KB-A 6.4).
  2. In the Classic turns, a song past `classic_song_cap` is held unless it's in an exempt tier. Tokens are banked.
  3. Waste guard, when `period_songs >= 3` and the concert is ≤ 1 turn away: a technique is bought only if
     `technique_value` beats the tokens it costs at `token_price` (Task 6). Its progress toward a song resets at the
     concert (KB-B Part C).
  4. From turn 49 there is no cap. Songs are bought whenever learnable, toward 18 (spec U2).
- Decision-log inputs add `period_songs`, `period_techniques`, `songs_total`, and the friendship % from the bought
  friendship songs: +5 or +10 per song by title, from `data/songs.json`. That last one is a measure only.
- Out of scope, with a comment in `lessons.py`: reserving a song through "Schedule this song?". That dialog is
  unrecorded, so the bot must never open it.

- [ ] **Step 1: Write the failing tests.**
  - `test_disabled_planner_is_the_greedy_pick`, parametrized over the existing cases.
  - `test_third_song_before_concert_is_bought`.
  - `test_classic_fifth_song_is_held_unless_friendship_or_sp`.
  - `test_waste_guard_skips_a_cheap_technique_on_concert_eve`.
  - `test_senior_has_no_song_cap`.
  - `test_period_counters_reset_after_a_concert`, including a memory saved at turn 23 and resumed at turn 25. This is
    Review Focus 4.
- [ ] **Step 2: Run them and see them fail. Implement. Run them and see them pass.**
- [ ] **Step 3: Run the whole policy and sim suites.** `.venv\Scripts\python -m pytest tests/policy tests/sim -q`
- [ ] **Step 4: Run the panel.** First `--compare-set kb.songs.enabled=true` on tune seeds with Task 6's kept config
  as the base. Then search `classic_song_cap` 3/4/5, then the holdout.
- [ ] **Step 5: Apply the verdict, commit and push.** Message: `feat(lessons): song planner per concert period (KB U2; <verdict>)`.

### Task 8: U4 — an energy lesson instead of a Rest

**Files:**
- Modify: `umabot/policy/flows/turn.py`, `umabot/policy/flows/lessons.py`, `umabot/policy/flows/base.py` (scratch)
- Modify: the training-scan flow file that turns a scan into a Rest decision (find it from `TrainScanFlow`)
- Modify: `umabot/policy/memory.py`, adding `energy_lesson_turn: int | None = None`
- Modify: `umabot/policy/planner/lessons.py`, adding `energy_pick(cards, ctx) -> LessonCard | None` (the best
  learnable energy technique, or None)
- Modify: `umabot/sim/adapter.py` `_turn`
- Modify: the GC `config.py` and `config.yaml` (`kb.energy_lessons`)
- Test: `tests/policy/test_turn_flow.py` (or the existing flow test file), `tests/policy/test_lesson_planner.py`,
  `tests/sim/test_adapter.py`

**Interfaces:**
- Produces `EnergyLessonsConfig`: `enabled: bool = False`, `from_turn: int = 25` (Year 2, KB-B Part C).
- Behaviour when enabled and `turn >= from_turn`:
  - A decision whose chosen kind is `rest` or `rest_recreation`, whether from a gate or from the scan, is replaced,
    but only if both hold: `memory.energy_lesson_turn != turn`, and the last Lessons read this turn saw a learnable
    energy technique.
  - The replacement: set `energy_lesson_turn = turn` in memory before navigating, open Lessons again (scratch key
    `"energy"`), buy only `energy_pick`, Back, then decide again from the turn screen.
  - If Lessons shows no learnable energy technique, Back and decide again. With `energy_lesson_turn == turn` set, the
    second decision is final. That's the Rest.
  - `hold_energy_technique` keeps energy techniques out of the before-scan purchase while this is enabled, so one is
    left for the rest-replacement.
- Sim: in `_turn`, after `decision`, the same rule applies: buy via `energy_pick`, rebuild `state`, decide again once.

- [ ] **Step 1: Write the failing tests.**
  - `test_rest_decision_becomes_energy_lesson_visit`.
  - `test_no_energy_lesson_on_screen_rests_after_one_visit`. This is Review Focus 2.
  - `test_resume_mid_detour_does_not_visit_twice`: the memory flag is set and the scratch is empty. This is Review
    Focus 3.
  - `test_disabled_leaves_rest_unchanged`.
  - `test_before_scan_holds_energy_technique_when_enabled`.
  - `test_sim_turn_buys_energy_lesson_instead_of_resting`.
- [ ] **Step 2: Run them and see them fail. Implement. Run them and see them pass.** The navigation must use only
  existing graph edges (`open_lessons`, `back_lessons`, `open_training`). If a new edge is needed, stop and report
  it: it must be verified live first.
- [ ] **Step 3: Run the full suite.** `.venv\Scripts\python -m pytest -q`
- [ ] **Step 4: Run the panel** with `--compare-set kb.energy_lessons.enabled=true`, then try `from_turn` 13/25/37.
  Then the holdout.
- [ ] **Step 5: Apply the verdict, commit and push.** Message: `feat(lessons): an energy lesson replaces a Rest from Year 2 (KB U4; <verdict>)`.

### Task 9: Mid-plan live career (needs the owner's OK)

- [ ] **Step 1: Ask the owner for the run.** Name the trainee (Kitasan Black), the config (the scratchpad tap config
  plus the kept `kb.*` switches), and the length: one full career, about 2 hours.
- [ ] **Step 2: After the OK, run** `umabot run --live --new-career --trainee "[Gilded Shrine to Glory] Kitasan Black"
  --config <scratchpad tap config>`.
  - Minimise Discord first (owner-approved setup step).
- [ ] **Step 3: Check the decision log.**
  - Token terms are present on training candidates.
  - ≥ 3 songs were bought before each of T24/T36/T48/T60/T72.
  - Any energy-lesson detours finished in one visit.
  - Record the result, rank and songs per period in `r-kb-report.md` §live-1.
- [ ] **Step 4: Fix any live misbehaviour before Task 10.** Use `superpowers:systematic-debugging`, a fixture from the
  saved frame, and a test. Commit and push each fix.

### Task 10: U3 — Guts and Wit weights (config search only)

**Files:** Modify `umabot/policy/scenarios/grand_concert/config.yaml` (`scorer.old_bot.stat_weight.guts`,
`stat_weight.wit`, `wit_soft_cap`) only if the verdict is KEEP. Also check `groups.yaml` for per-distance overrides
of these keys and search those the same way.

- [ ] **Step 1: Coordinate search on the tune seeds.**
  - `stat_weight.guts`: ×0.7 / ×1.3 / ×2 / ×4. Today it's 0.1513; KB-A 6.4 wants Guts 1000–1300.
  - `stat_weight.wit`: 1.486 → 1.9318, the held M6 candidate.
  - `wit_soft_cap`: 765 → 900 / 1100. KB-A 2.5 has Wit 1100–1150.
  - One key at a time on top of the best so far, kept when the tune gain is > 2 SE.
- [ ] **Step 2: Holdout of the combined set.** Apply the verdict.
- [ ] **Step 3: Commit and push.** Message: `config(gc): Guts/Wit weights re-searched (KB U3; <verdict>)`.

### Task 11: U6 — longer bond value and the multi-bond bonus

**Files:**
- Modify: `umabot/policy/value/old_bot.py` (`support_points`)
- Modify: the GC `config.py` and `config.yaml` (`kb.bond`)
- Test: `tests/policy/test_old_bot.py` (or the existing file)

**Interfaces:**
- Produces `BondConfig`: `enabled: bool = False`, `multi_bond_min: int = 3` (KB-B F.2 #4),
  `multi_bond_value: float = 0.0`, in old score points, searched.
- When enabled and a facility has ≥ `multi_bond_min` cards below `bond_cap`, `support_points` adds
  `multi_bond_value` to its bond points.

- [ ] **Step 1: Write the failing tests.**
  - `test_multi_bond_bonus_needs_three_unorange_cards`.
  - `test_multi_bond_disabled_is_unchanged`.
- [ ] **Step 2: Run them and see them fail. Implement. Run them and see them pass.**
- [ ] **Step 3: Search on the tune seeds.**
  - `old_bot.early_turns` 17 → 24 / 30 (KB-A 4.2).
  - `old_bot.bond_late_factor` ×0.7 / ×1.3.
  - With `kb.bond.enabled=true`: `multi_bond_value` 5 / 10 / 20.
  - Holdout of the combined set, then apply the verdict.
- [ ] **Step 4: Commit and push.** Message: `feat(policy): bond value window and multi-bond bonus (KB U6; <verdict>)`.

### Task 12: U7 — mood and failure thresholds (config search only)

**Files:** Modify the GC `config.yaml` (`gates.recreation_mood_max`, `scorer.old_bot.failure_cutoff`) only on KEEP.
**`hard_failure_cap` stays 20** (spec).

- [ ] **Step 1: Search on the tune seeds.**
  - `gates.recreation_mood_max` BAD → NORMAL (KB-A 4.3).
  - `old_bot.failure_cutoff` 7 → 10 (KB-A 4.3), and 5 as the control.
  - `old_bot.failure_cutoff_exceptional` stays ≤ 20.
- [ ] **Step 2: Holdout, apply the verdict, commit and push.** Message: `config(gc): mood and failure thresholds re-searched (KB U7; <verdict>)`.

### Task 13: U5 — unique-level fan milestones and Akikawa's bond

**Files:**
- Modify: `umabot/policy/planner/races.py` (`GoalPlanner`)
- Modify: `umabot/policy/planner/turn.py` (the Akikawa term)
- Modify: `umabot/sim/adapter.py` (the same virtual goals and Akikawa bond from `car`)
- Modify: the GC `config.py` and `config.yaml` (`kb.fan_milestones`)
- Possibly modify: `umabot/device/packets/turn.py` (expose a facility's NPC partner bonds)
- Test: `tests/policy/test_race_planner.py`, `tests/policy/test_turn_decider.py`, `tests/device/test_packet_turn.py`

**Interfaces:**
- Produces `FanMilestonesConfig`:
  - `enabled: bool = False`.
  - `checks: tuple[tuple[int, int], ...] = ((51, 60000), (55, 70000), (71, 120000))`, as (turn, fans), the same turns
    as `playbook.yaml:42-47`. Verify the 120k turn against C-05 and A 2.3 ("Senior year-end"), and record the answer.
  - `akikawa_weight: float = 0.0` (rating points per bond point below 60, searched).
  - `akikawa_green: int = 60`.
- `GoalPlanner.virtual_fan_goals(turn: int, fans: int) -> Goal | None`: returns a `fans` goal for the nearest check
  still ahead whose fans aren't met. That makes `needs_fan_check`/`fan_choice` schedule races with the existing
  `fan_check_turns` lead. Only A-aptitude races (the existing `races.min_aptitude`) count. A real goal from the screen
  always takes precedence.
- The Akikawa term in `train_terms`:
  `akikawa_weight × max(0, akikawa_green − bond)` on a facility whose packet partners include Akikawa (an NPC id above
  100; find her id in UmaLauncher's constants, cite it, and add it to `device/packets/turn.py`).
  - It's used only when `packets.read_state` is on and the packet's `turn` equals the screen's `state.turn`.
  - Otherwise the term is absent, and the decision log carries `akikawa_source: "none"`. This is Review Focus 5.

- [ ] **Step 1: Write the failing tests.**
  - `test_virtual_fan_goal_before_the_feb_check`.
  - `test_real_goal_beats_virtual_goal`.
  - `test_met_checks_give_no_virtual_goal`.
  - `test_akikawa_term_from_packet_of_the_same_turn`.
  - `test_akikawa_term_absent_when_packets_off_or_stale`.
- [ ] **Step 2: Run them and see them fail. Implement. Run them and see them pass.**
- [ ] **Step 3: Run the panel** with `kb.fan_milestones.enabled=true` (fan part only, `akikawa_weight` 0). Then search
  `akikawa_weight` 1 / 3 / 6, where the sim has `AKIKAWA_GREEN` and NPC bonds. Then the holdout.
  - The sim's fan scale is fitted to one live point. Mark a KEEP as "sim-kept, live check pending" in the report.
- [ ] **Step 4: Apply the verdict, commit and push.** Message: `feat(races): unique-level fan milestones and Akikawa's bond (KB U5; <verdict>)`.

### Task 14: Final live confirmation and wrap-up (needs the owner's OK)

- [ ] **Step 1: Ask the owner for 3–4 live careers.** One per panel trainee plus one more, with the full kept config.
  Mention that U5 is sim-kept and needs this check.
- [ ] **Step 2: Run them one at a time after the OK.** Record the rank, rating, songs per period, fan checks reached
  and unique level in `r-kb-report.md` §live-final.
  - Compare against the post-M6 live baseline: S mean 14,923, best S+ 17,366.
- [ ] **Step 3: If a live result contradicts a sim-kept upgrade,** for example fewer careers completed or fan races
  that cost goals, turn that switch off. Record why.
- [ ] **Step 4: Update the records.**
  - `docs/PROGRESS.md`: a short "Knowledge-base upgrades" entry.
  - The `umabot-progress` memory file.
  - The `uma-domain` skill, adding the rules now in code.
- [ ] **Step 5: Run the milestone gate.** Use the `milestone-gate` skill. Then commit and push. Message:
  `docs(kb): knowledge-base upgrades report and live confirmation`.
