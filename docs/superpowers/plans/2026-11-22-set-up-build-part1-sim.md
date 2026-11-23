# Set up build, part 1 (legacy data, ranking, simulator) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Know every candidate legacy's pink sparks, rank them for a build, model pink-spark inheritance in the
simulator, and run the paired A/B the owner required before builds go live.

**Architecture:** A small `umabot/legacy/` package decodes pink factors, keeps a local store of the owner's veterans and
the followed trainers' shared legacies (fed by the packets the bot already records), and ranks them. The simulator's
`Career` gains the two legacies and rolls their pink sparks at the start and at the Inspiration turns. `tools/sim_ab.py`
gains a build option: side A the two highest-rank legacies (Auto-Select's stand-in), side B the build's pick.

**Tech Stack:** Python 3.14, pytest, sqlite3 (master.mdb read-only copy), the existing `umabot/sim` and packet reader.

**Spec:** `docs/superpowers/specs/2026-11-22-set-up-build-design.md` (approved 2026-11-22). Part 2 (the app's Set up
build page and the career-start picker on Legacy Select) gets its own plan once this part's A/B passes and Legacy
Select frames are captured; the spec's "Simulator first" ruling gates it.

## Global Constraints

- master.mdb is opened read-only, from a copy (CLAUDE.md).
- Packets are decoded and redacted locally; nothing leaves the PC. `data/legacies.local.json` is git-ignored.
- Guests are keyed on `trained_chara_id` plus `chara_seed`; trainer names and viewer ids are redacted (spec, Data).
- Pink sparks: Turf, Dirt, Sprint, Mile, Medium, Long, Front Runner, Pace Chaser, Late Surger, End Closer
  (factor groups 11, 12, 31, 32, 33, 34, 21, 22, 23, 24; a pink factor id is `group * 100 + stars`, e.g. 1203 = Dirt 3).
- Ranking: stars per build spark summed over the legacy and its two parents (0-9), lexicographic in priority order,
  ties by total stars of all build sparks, then by rank score; at most one guest; if no guest scores above zero, the
  two best own veterans (spec, Ranking).
- Inheritance model: procs at the career start and at turns `M.INHERIT_TURNS` (31, 55); pink base chance 1/3/5 % for
  1/2/3 stars, times (1 + affinity / 100); a parent's spark at half the chance (spec, Simulator first).
- A/B: paired seeds, 300+ careers, a holdout, P(rating >= 17,500) the score and mean rating the tie-break; the pass
  rule is written in the note before the run (CLAUDE.md speed and rank standards).
- Simulator scripts run with `PYTHONPATH` set to the worktree (2026-11-22 pitfall: the editable install points at the
  main checkout).

## Review Focus

- A legacy with no pink sparks at all, or sparks only on its parents: ranks below any legacy with stars, counts 0, never
  crashes (Task 3 test `test_a_legacy_without_pinks_ranks_last`).
- No guests in the store (packets not seen yet, or `career.guest_legacy` off): the pair is two own veterans
  (Task 3 test `test_no_guest_gives_two_own`).
- An aptitude already at A when a spark procs: stays A (Task 4 test `test_a_proc_never_raises_past_a`).
- A packet record that isn't a legacy list, or a malformed one: the store ignores it and keeps the last good snapshot
  (Task 2 test `test_a_bad_record_keeps_the_store`).
- `sim.legacies` unset: the simulator behaves exactly as today, same seed same result (Task 4 test
  `test_no_legacies_is_todays_career`).

---

### Task 1: Pink factor decoding

**Files:**
- Create: `umabot/legacy/__init__.py`, `umabot/legacy/factors.py`
- Test: `tests/legacy/test_factors.py`

**Interfaces:**
- Produces: `PINK_GROUPS: dict[int, str]` (group -> spark name: `"turf"`, `"dirt"`, `"sprint"`, `"mile"`,
  `"medium"`, `"long"`, `"front"`, `"pace"`, `"late"`, `"end"`); `APT_KEY: dict[str, str]` (spark -> the plan's
  aptitude key: `"Turf"`, `"Dirt"`, `"Sprint"`, `"Mile"`, `"Medium"`, `"Long"`, `"Front"`, `"Pace"`, `"Late"`,
  `"End"`); `pink_of(factor_id: int) -> tuple[str, int] | None` (spark, stars), None for every non-pink factor.

- [ ] **Step 1: Write the failing tests**

```python
def test_pink_ids_decode_to_spark_and_stars():
    assert pink_of(1203) == ("dirt", 3)
    assert pink_of(3101) == ("sprint", 1)
    assert pink_of(2402) == ("end", 2)

def test_other_factors_are_not_pink():
    for fid in (203, 501, 10260201, 2004302, 1001201):  # blue, blue, green, white, white
        assert pink_of(fid) is None

def test_groups_match_master_mdb():  # skip when the master.mdb copy isn't found
    # every factor_type 2 row of succession_factor decodes to its group's spark and its rarity
    ...
```

- [ ] **Step 2: Run them to see them fail** — `pytest tests/legacy/test_factors.py -v`: FAIL (module missing).
- [ ] **Step 3: Implement `pink_of`** in `umabot/legacy/factors.py`: `group, stars = divmod(fid, 100)`; pink when
  `fid < 10000`, `group in PINK_GROUPS` and `1 <= stars <= 3`. The mdb test copies master.mdb to a temp dir and opens
  it `mode=ro` (the project's existing pattern for master.mdb reads).
- [ ] **Step 4: Run them to see them pass.**
- [ ] **Step 5: Commit** — `feat(legacy): decode pink factor ids`.

### Task 2: Legacy store from packets

**Files:**
- Create: `umabot/legacy/store.py`
- Modify: `umabot/cli/main.py` (`_start_packets`: feed each record to the store), `.gitignore` (`data/*.local.json`)
- Create fixtures: `tests/fixtures/packets/login_trained_chara.json`, `tests/fixtures/packets/guest_legacies.json`
  (one redacted record each, cut from `runs/20261122-165940-bfdbffa5/packets.jsonl` and
  `runs/20261122-083836-044c5554/packets.jsonl`; keep only the fields the store reads)
- Test: `tests/legacy/test_store.py`

**Interfaces:**
- Consumes: `pink_of` (Task 1).
- Produces: `@dataclass(frozen=True) class Legacy: key: str; own: bool; card_id: int; rank_score: int;
  pinks: dict[str, int]; parents: tuple[dict[str, int], dict[str, int]]`;
  `legacies_from_record(rec: Mapping[str, Any]) -> list[Legacy]` (own from `body.data.trained_chara`, guests from
  `body.data.succession_trained_chara_data.succession_trained_chara_array`; parents from `succession_chara_array`
  positions 10 and 20); `class LegacyStore: __init__(path: Path); update(legs: list[Legacy]) -> None; all() ->
  list[Legacy]` (own snapshot replaced by a new own list, guests by a new guest list; written as JSON).
  Keys: `"own:<trained_chara_id>"`, `"guest:<trained_chara_id>:<chara_seed>"`.

- [ ] **Step 1: Write the failing tests** — `test_login_record_gives_92_own_legacies` (the fixture's count; the Haru
  Urara with `pinks == {"dirt": 2}` is among them), `test_guest_record_gives_seven_guests` (keys start `guest:`, each
  with two parent dicts), `test_store_round_trips` (update, new store on the same path, `all()` equal),
  `test_a_bad_record_keeps_the_store` (a record with `body: None` or a list of junk changes nothing).
- [ ] **Step 2: Run them to see them fail.**
- [ ] **Step 3: Implement** `legacies_from_record` and `LegacyStore` in `umabot/legacy/store.py`; in
  `_start_packets` wrap the existing `on_record` so each record also goes to
  `LegacyStore(ROOT / "data" / "legacies.local.json").update(legacies_from_record(rec))` when non-empty, never
  raising into the capture.
- [ ] **Step 4: Run them to see them pass**, plus `pytest tests/cli tests/device/packets`.
- [ ] **Step 5: Commit** — `feat(legacy): keep a local store of own and guest legacies from the packets`.

### Task 3: Ranking for a build

**Files:**
- Create: `umabot/legacy/rank.py`
- Test: `tests/legacy/test_rank.py`

**Interfaces:**
- Consumes: `Legacy` (Task 2).
- Produces: `stars_for(leg: Legacy, spark: str) -> int`; `rank(legs: Sequence[Legacy], sparks: Sequence[str]) ->
  list[Legacy]`; `pick_pair(legs: Sequence[Legacy], sparks: Sequence[str], pins: Mapping[str, str | None] =
  {}) -> tuple[Legacy, Legacy]` (`pins` keys `"own"`, `"guest"` -> a legacy key; a missing pinned key falls back to the
  ranking for that slot). Raises `ValueError` when fewer than two own veterans and no guest.

- [ ] **Step 1: Write the failing tests** — `test_stars_sum_legacy_and_parents` (own 3 + parents 3 + 2 -> 8),
  `test_rank_is_lexicographic_by_priority` (Dirt 9 / Mile 0 beats Dirt 6 / Mile 9 for sparks `["dirt", "mile"]`),
  `test_ties_by_total_then_rank_score`, `test_pair_is_best_own_plus_best_guest`, `test_no_guest_gives_two_own`,
  `test_a_legacy_without_pinks_ranks_last`, `test_a_pin_wins_and_a_missing_pin_falls_back`.
- [ ] **Step 2: Run them to see them fail.**
- [ ] **Step 3: Implement** in `umabot/legacy/rank.py`; sort key `(tuple(-stars_for(l, s) for s in sparks),
  -sum(...), -l.rank_score)`.
- [ ] **Step 4: Run them to see them pass.**
- [ ] **Step 5: Commit** — `feat(legacy): rank legacies for a build`.

### Task 4: Pink-spark inheritance in the simulator

**Files:**
- Modify: `umabot/sim/career.py` (`CareerConfig`, `Career.__init__` start inheritance, the `M.INHERIT_TURNS` block),
  `umabot/sim/mechanics.py` (constants)
- Test: `tests/sim/test_inheritance.py`

**Interfaces:**
- Consumes: `Legacy` (Task 2), `APT_KEY` (Task 1).
- Produces: `CareerConfig.legacies: tuple[Legacy, ...] = ()`, `CareerConfig.affinity: int = 100` (ASSUMPTION: a
  mid ○ value until affinity is read from master.mdb's `succession_relation` tables); constants
  `M.PINK_CHANCE = {1: 0.01, 2: 0.03, 3: 0.05}`, `M.PARENT_FACTOR = 0.5`, `M.APT_ORDER = ("G", "F", "E", "D", "C",
  "B", "A")`; `Career.pink_procs: list[tuple[int, str]]` (turn, spark) for the calibration in Task 5.
  ASSUMPTION (recorded in the code and the note): a proc raises the aptitude one grade, capped at A; Task 5 checks it.

- [ ] **Step 1: Write the failing tests** — `test_no_legacies_is_todays_career` (same seed, `legacies=()` vs today's
  config: identical rating and log), `test_a_proc_raises_the_aptitude_one_grade` (a stub rng that always procs: Dirt
  `"B"` -> `"A"` after the start inheritance), `test_a_proc_never_raises_past_a`, `test_parent_sparks_roll_at_half`
  (over 20,000 seeded rolls, a parent's 3-star rate within 0.025 +- 0.004), `test_procs_happen_only_at_start_and_inherit_turns`.
- [ ] **Step 2: Run them to see them fail.**
- [ ] **Step 3: Implement** the roll in one helper `Career._pink_inheritance(turn: int) -> None` called after the
  start inheritance and in the `M.INHERIT_TURNS` block; it draws from `self.rng` only when `cfg.legacies` is non-empty
  (so `legacies=()` keeps every seed's sequence).
- [ ] **Step 4: Run them to see them pass**, plus `pytest tests/sim` (no other test changes).
- [ ] **Step 5: Commit** — `feat(sim): pink-spark inheritance from the career's legacies (off without legacies)`.

### Task 5: Calibration check against live careers

**Files:**
- Create: `tools/inherit_calibrate.py`
- Test: `tests/tools/test_inherit_calibrate.py`

**Interfaces:**
- Consumes: `legacies_from_record` (Task 2), the run folders' `packets.jsonl`.
- Produces: `observed(run_dirs: Sequence[Path]) -> list[Observed]` where `Observed(career_start_legacies:
  tuple[Legacy, ...], ups: list[tuple[int, str]])` (aptitude ups seen in `chara_info` `proper_*` fields at turns 31
  and 55 against the turn before); `expected_rate(legs, affinity) -> float` from Task 4's model; a CLI printing
  observed procs vs expected over all careers with packets (today: 13+ laptop careers).

- [ ] **Step 1: Write the failing test** — `test_observed_finds_an_aptitude_up` on a two-record synthetic run folder
  (turn 30 Dirt B, turn 31 Dirt A -> one up, spark `"dirt"`).
- [ ] **Step 2: Run it to see it fail.**
- [ ] **Step 3: Implement**; the CLI writes its table into the Task 6 note.
- [ ] **Step 4: Run it to see it pass; run the CLI** with `PYTHONPATH` set: `python tools/inherit_calibrate.py
  --runs "runs/2026112*"`. Expected: a table; if observed and expected differ by more than 2 SE, fix the model
  constants in Task 4 (ASSUMPTIONs) before Task 6 and record why.
- [ ] **Step 5: Commit** — `tools: inheritance calibration against live careers`.

### Task 6: The paired A/B

**Files:**
- Modify: `tools/sim_ab.py` (`--build SPARK[,SPARK]`: side A = the two highest-rank legacies in the store, side B =
  `pick_pair` for the build; both sides set `sim.legacies`)
- Create: `docs/notes/sim-2026-11-22-builds.md` (from `docs/templates/` as a sim note; the pass rule first)
- Test: `tests/tools/test_sim_ab_build.py`

**Interfaces:**
- Consumes: `LegacyStore`, `rank`, `pick_pair` (Tasks 2-3), `CareerConfig.legacies` (Task 4).

- [ ] **Step 1: Write the note's pass rule before any run**: per build, dev seeds 0-299 and holdout 1000-1149;
  ships if dP(>= SS) >= 0 and dMean > 0 by at least 2 SE on dev, the holdout not negative beyond 1 SE, completion not
  lower by more than 1 point. Builds: Dirt on El Condor Pasa, Late on Tosen Jordan, End on Gold Ship.
- [ ] **Step 2: Write the failing test** — `test_build_option_sets_both_sides` (A gets the two top-rank legacies, B
  the build pair; both non-empty).
- [ ] **Step 3: Implement** the option; run the test to see it pass.
- [ ] **Step 4: Run the A/B** for each build (`--jobs 6`, `PYTHONPATH` set) and fill the note's table; link it from
  Home and the roadmap.
- [ ] **Step 5: Commit** — `docs(sim): builds A/B` (plus the tool change).
