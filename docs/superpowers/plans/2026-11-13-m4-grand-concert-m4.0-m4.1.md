# M4.0 and M4.1: Grand Concert facts, scaffolding and the first full career — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** M4.0 puts the Grand Concert game facts in data files, adds the scenario plugin skeleton, career memory, the
`decisions` table and a `CareerPolicy` that logs a decision on every turn screen in shadow mode. M4.1 adds the flows,
readers and a minimal scorer that play one live Grand Concert career from turn 1 to the Career Rank screen with no
input, and read its final rating.

**Architecture:** `CareerPolicy` implements M3's `Policy` and holds no game logic. It sends each observation to the
flow that owns its screen (`policy/flows/`). Flows read through injected `CareerReaders` and decide from the screen
plus persisted `CareerMemory` and a per-turn `TurnScratch`, never from "what I sent last". So the same code runs live,
after a resume and in shadow mode. Turn choices go gates (rules) → candidates → minimal value (SST gain, SP, failure)
→ weak-turn recovery, all logged as `decisions` rows. Game facts live in the Grand Concert plugin's `data/` (exported
from a read-only copy of master.mdb). Weights live in its `config.yaml`. Everything acts through the M3 navigator,
graph, registry and `Actor`.

**Tech Stack:** Python 3.12, pydantic v2, PyYAML, sqlite3, OpenCV, numpy, RapidOCR, rapidfuzz, typer, pytest; computer
use for the [LIVE] steps.

**Spec:** [`docs/superpowers/specs/2026-11-13-m4-grand-concert-design.md`](../specs/2026-11-13-m4-grand-concert-design.md) (approved 2026-11-13 as written, §11 answers
recorded). Read with: `docs/reference/grand-concert-playbook.md` (rule ids `GC-*`, conflicts `C-NN`, readings `R#`),
`docs/reference/master-mdb-findings.md` (re-run with `tools/gc_master_findings.py`), `data/trainee_plans.json`,
`docs/reference/game-knowledge/03_rating_and_rank.md` (GK03), `docs/milestones/r-m2-golden.md` (labelling convention,
golden rounds), the M3 plan `docs/superpowers/plans/2026-11-13-restart-m3-navigation.md`. Code: `supervisor/bot.py`
(`Policy`, `Go/Do/Confirm/Cancel/Hold/Done`, `BotContext`, `Bot`), `supervisor/wiring.py` (`real_perception`,
`build_bot`), `navigation/` (`graph.py`, `navigator.py`, `dialogs.py`, `beats.py`, `watch.py`), `core/state.py`
(`TurnState`, `FacilityRead`), `perception/` (`classify/screens.py`, `readers/turn.py`, `readers/training.py`,
`bench.py`, `dataset.py`), `telemetry/rundb.py`, `config/graph.yaml`, `config/dialogs.yaml`, `config/screens.yaml`,
`assets/templates/templates.toml`.

## Rulings on spec gaps and conflicts

Each: the ruling, why, and the cost if it is wrong. The report lists them for the owner.

1. **Fan goals are handled in M4.1, not M4.4.** The design puts R14 (fans) and GC-RACE-02 in M4.4. Kitasan Black's
   goals include "by Classic Late Mar: 5,000 fans" (`trainee_plans.json`), so without them the first career can fail at
   turn 30. The race list shows the fan count ("33,639 Fans", golden-b `51f5615aca40`). M4.1 reads it there (Task 11) and
   adds a minimal GC-RACE-02. *Why:* M4.1's done criterion is a full career on that trainee. *If wrong:* a few extra
   race-list visits.
2. **The active Infirmary is read in M4.1.** `read_turn` returns `infirmary_active=False` and raises `Unsure` when the
   greyed button is missing ("active button not catalogued yet"), so every turn with a bad condition pauses. The design's
   M4.1 reader list doesn't name it, but its §4.3 gate needs it. Task 8 adds it.
3. **No Escape after a goal race.** A lost goal race replaces Next with a "Try Again" screen (AkiraVD's notes: career 5
   lost a goal there). M4 has no frame of it, and recovery's BACK rung would press Escape there, which may decline the
   retry and end the career. The edges `view_results` and `tap_placing` get `on_unknown: pause` (Task 7): an
   uncatalogued screen there pauses with the frame instead.
4. **Alarm-clock retry and goal failed have no frames.** They pause in M4.1 (ruling 3). They are built from the first
   real frame (Task 14), with `alarm_retry` behind the carat guard. AkiraVD's MIT `try_again_btn.png` is used only if
   it scores at or above its threshold on our own frame (with attribution).
5. **The career ends at the Career Rank screen.** After Complete Career → Finish, the bot reads "Rating" and the rank,
   writes the result, ends the career row and returns `Done` (dev-d `494168f9d1fc`). The Sparks screen that follows
   offers "Reroll Sparks (Consumes 30 TP)", and the Epithet dialog has a "Do not show again" box (dev-d
   `2b9653a7a158`, `57cb98bff1cf`). Both are left to whoever starts the next career (design Q3a). *Why:* the sparks
   choice is the owner's, and the box must not change.
6. **The Recreation chooser (R12) has no recorded frame.** It is built after the shakedown captures it (Task 14).
   Until then, a Recreation that opens an unidentified dialog is caught. The navigator saves the frame and recovery
   presses Escape, and the career policy then takes Rest for that turn (Task 9). It doesn't loop.
7. **The M4.1 golden session is recorded during the qualifying career and measured after it.** A career is the only
   source of these screens. The career counts only if the golden check then shows 0 wrong values, because a wrong
   value means the bot may have acted on it.
8. **`choose_top` stays as choice 1.** M3 Task 11's replay `FollowScript` uses it and is in flight. Task 7 adds
   `choose_2`..`choose_5`; `EventFlow` maps choice n to `CHOICE_EDGES[n-1]`.
9. **Shadow mode.** `umabot run --trainee CARD` without `--live` is shadow mode: no input at all, decisions logged
   with `shadow = 1`. `umabot run` without `--trainee` keeps M3's `HoldPolicy`, so M3's live checks are unchanged.
   `umabot shadow SESSION` runs the policy over a recorded session (Task 6).
10. **The Bot hands the policy the `TurnState` it read** (`BotContext.state`), one read per frame. `CareerReaders` (the
    policy's readers) stay separate from the navigator's `Perception`.
11. **An unknown, unused or ambiguous trainee is refused at start** (exit 1, nothing opened). The design says "pauses
    at start"; nothing has been sent either way. `"Kitasan Black"` matches two cards, so the full card name is needed.
12. **The rating tables load in place** from `docs/reference/game-knowledge/data/` (stat score, rank thresholds). They
    are not copied.
13. **Game facts that master.mdb lacks** (song periods, token caps, cadence, fan milestones) go in the plugin's
    hand-written `data/playbook.yaml`, each with its `source`. The exporter writes only what master.mdb holds.
    master.mdb's Global song names and its finale order win over the playbook: turns 73/75/77 train, 74/76/78 race
    (findings §2).
14. **Event effects are read line by line** with single-line OCR (~40 ms a line). Each line is found by an ink-row
    scan, as `prompt_box` does. Multi-line OCR (6–7 s) is only a fallback. Lines that can't be parsed make the choice
    "unparsed", and the chooser then takes design call 1 (top, `event_default`).
15. **M4.1's scorer uses the current stats (no projection).** `p_s` projection, bond and Light Hello terms and token
    shadow prices are M4.3.
16. **The M3 fault-injection gate for the new flows (design exit 7) is not part of M4.1.** Flows get `ScriptDevice`
    tests on real frames, and shadow runs over recorded sessions check every step is legal. The gate comes in M4.4–M4.5,
    on M3 Task 11's `run_replay`.
17. **The bot never starts a career** (design Q3a). On Home with no career in progress, `open_career`'s
    `career_in_progress` guard raises `NavError("no_career")`, which stops at once (today's fix). After `Done`, the next
    `run` stops there.

## Global Constraints

- **Never spend carats** (ADR 0002). `carat` stays the first entry of `config/dialogs.yaml`. A carat on screen gets
  Escape (never a click), the frame is saved, the owner is notified and the bot pauses. Every new commit edge has
  `confirm: true` or is confirmed through its registry `button` via `Actor.confirm`. Every new confirm or dialog gets a
  carat false-positive test: 0 on its fixture, and the carat fixture still fires.
- **The owner's "Do not show again" boxes stay unticked** (fact D1). Any new dialog with the box declares
  `checkbox: untick`. The End flow stops before the Epithet dialog (ruling 5).
- Screen capture and SendInput only. No memory reading, injection or game-server calls.
- **Unsure → stop and save the frame; never guess.** The only declared default is the event top choice when the
  effects can't be read (design call 1), logged as `event_default` with its frame.
- master.mdb is opened only through `tools/export_roster.open_copy` (a temp copy, `mode=ro`).
- Dry run by default. Live needs `safety.dry_run: false` **and** `--live`; without them `run --trainee` is shadow mode
  (ruling 9). `dry_run` goes back to `true` after every live session.
- GPL and AGPL code (uma-tools, Umalator, the game-knowledge simulator) are ideas only. Unlicensed repos are ideas
  only. AkiraVD (MIT) may be copied with `# Adapted from AkiraVD/uma-autoplay <path> (MIT)`. Never run anything from
  `C:\Users\edede\uma_ref`.
- **Every reader gets dev data, labels and a golden check as in M2** (`r-m2-golden.md`). Labels are set by eye on
  contact and crop sheets before any bench run, following the transition/screen convention. Golden targets: 0 wrong
  values, ≥ 99 % exact per field (≥ 98 % fuzzy for event titles), refusals only for misses, latency within the
  turn budget. Dev fixes never touch a golden session.
- Gate: `.venv/Scripts/python tools/check.py` exits 0 after every task (ruff, format, mypy --strict, pytest).
- One click path (`Actor`). The `Policy` interface stays `next(obs, ctx) -> Go | Do | Confirm | Cancel | Hold | Done`.
  Commits run only on a flow's explicit `Do`/`Confirm`; `Go` never commits.
- Game data lives in data files, never in code (uma-domain rule 3). No `if scenario == ...` outside
  `policy/scenarios/`. Every weight and threshold lives in `config.yaml` with a unit and a comment.
- Frozen pydantic types; reference-pixel (1920×1080) coordinates. `datasets/` is git-ignored, and tests that need it
  are marked `replay` or `golden`. Unit tests inject clocks and never wait more than 2 s of real time.
- Per-turn decision compute ≤ 1.5 s, excluding animations and the scan's taps (restart design §2).
- **[LIVE] steps are run by Claude through computer use** (grant `umamusumeprettyderby.exe`). The owner or Claude
  starts the career (design Q3a). While the bot runs, Claude only takes screenshots or presses keys (F9 stops it).

## Review Focus

1. **A flow keys on what it sent, not on what the screen shows.** After a resume, a recovery or in shadow mode, that
   flow repeats a commit (enters a race twice, trains twice). Expected: a race list seen again after a confirmed entry
   waits, and a resumed scan re-reads instead of training. Tests
   `test_race_list_after_confirmed_entry_waits_not_reenters` (Task 11),
   `test_resumed_turn_rescans_before_training` (Task 9).
2. **The side panel's choices don't line up with the game view's rows** (a third choice off-panel, a panel left over
   from the last event). Expected: no effect-scored pick on a mismatched read. The event falls back to the top choice,
   logged `event_default` with its frame. Test `test_panel_rows_mismatch_takes_top_default` (Task 10).
3. **The race list opens with a different race selected than the goal** (a date one turn early, a pre-selected
   recommendation). Expected: no entry, pause with the frame. Test `test_goal_race_mismatch_pauses_without_entering`
   (Task 11).
4. **A lost goal race shows a screen the bot has never seen.** Expected: pause with the frame, no Escape and no tap.
   Test `test_unknown_after_race_pauses_without_escape` (Task 7).
5. **`--resume` meets another career's memory** (another trainee, or an old run DB). Expected: pause before any input,
   nothing written. Test `test_resume_with_another_trainee_pauses` (Task 5). Its sibling, a turn whose `concert_in`
   breaks the turn map, is `test_concert_in_mismatch_is_unsure` (Task 4).

## Order and parallel work

| Wave | Tasks | Needs |
|---|---|---|
| A | 1, 2, 3, 7, 8 | nothing. 7 touches navigation, 8 the turn reader; neither touches `policy/` |
| B | 4 | 1, 2, 3 |
| C | 5 | 3, 4 |
| D | 6, 9 | 6: 5. 9: 5, 8 |
| E | 10, 11, 12 | 5, 7, 9 (11 also 8) |
| F | 13 [LIVE] | 6, 9–12; M3 Tasks 11–12 done; M2's open screen fix merged |
| G | 14 | 13 |
| H | 15 [LIVE] | 14 |

**M4.0 is Tasks 1–6** (done when Task 6's step 5 passes). **M4.1 is Tasks 7–15.** Shared files are edited by
appending a section and kept whole on merge: `core/state.py` (8, 10, 11, 12), `policy/readers.py` (5, 10, 11, 12,
14), `policy/memory.py` (3, 11, 12, 14), `config/graph.yaml`, `config/dialogs.yaml`, `config/screens.yaml`,
`assets/templates/templates.toml` (7, 10–12, 14), `perception/bench.py` (8, 10–12),
`policy/scenarios/grand_concert/config.yaml` (4, 9–11). M2's screen fix and M3 Task 11 also edit `screens.yaml`,
`templates.toml` and `cli/main.py`: rebase on them before merging.

---

### Task 1: Grand Concert facts from master.mdb

**Files:**
- Create: `tools/export_grand_concert.py`, `umabot/policy/scenarios/grand_concert/__init__.py` (empty for now),
  `umabot/policy/scenarios/grand_concert/facts.py`, `umabot/policy/scenarios/grand_concert/data/{songs,lessons,turns,concerts,scenario}.json`
  (written by the tool), `umabot/policy/scenarios/grand_concert/data/playbook.yaml` (by hand),
  `docs/milestones/r-m4-conflicts.md`
- Modify: `pyproject.toml` (package data `umabot/policy/scenarios/*/data/*`)
- Test: `tests/scenarios/__init__.py`, `tests/scenarios/grand_concert/__init__.py`,
  `tests/scenarios/grand_concert/test_facts.py`, `tests/tools/test_export_grand_concert.py`

**Interfaces:**
- Consumes: `tools/export_roster.py` `open_copy(mdb) -> sqlite3.Connection`, `DEFAULT_MDB`; the queries of
  `tools/gc_master_findings.py`.
- Produces:
  - `facts.py`: `PERF_IDS = {1: "da", 2: "pa", 3: "vo", 4: "vi", 5: "co"}` (findings: token type ids);
    `DATA_DIR = Path(__file__).parent / "data"`; `class FactsError(ValueError)`.
  - Frozen models:
    - `Song`: `id: int` (square id), `name: str` (Global), `cost: dict[str, int]` (PERF keys, nonzero only),
      `mastery: str`, `bonus: Literal["friendship", "specialty", "chain"]`, `bonus_value: int`, `period: int | None`.
    - `Lesson`: `id`, `name`, `kind: Literal["stat", "hint", "energy", "song"]` (`square_type` 1–4), `cost`,
      `energy: int | None`.
    - `TurnInfo`: `turn` 1..78, `year: Literal["junior", "classic", "senior", "finale"]`, `month: int | None`,
      `half: Literal["early", "late"] | None`, `camp: bool` (`training_set_id = 2`), `lessons: bool`
      (`unique_command = 1`), `race: bool` (`race_entry_type = 1`).
    - `Concert`: `turn`, `great_success_songs`, `special_songs`.
    - `FanMilestone`: `turn`, `fans`, `fans_dirt`, `source`.
  - `GCFacts`: `songs`, `lessons`, `turns` (78), `concerts`, `stat_caps: dict[str, int]`,
    `token_caps: tuple[int, ...]`, `cadence: dict[int, tuple[int, ...]]` (period → techniques per song),
    `fan_milestones`. Methods: `turn(n) -> TurnInfo`, `concert_turns() -> tuple[int, ...]`,
    `next_concert(turn) -> int | None`, `lessons_from() -> int`, `finale_race_turns() -> tuple[int, ...]`.
  - `load_facts(data_dir: Path = DATA_DIR) -> GCFacts`. Each check failure is a `FactsError` naming it:
    - 78 turns;
    - concerts on (24, 36, 48, 60, 72);
    - lessons from turn 5;
    - finale races (74, 76, 78);
    - camp exactly 37–40 and 61–64;
    - 21 lesson songs whose costs sum to {da 252, pa 201, vo 150, vi 275, co 196};
    - stat caps {speed 1600, stamina 1300, power 1300, guts 1500, wit 1300};
    - token caps (200, 250, 300, 350, 400);
    - every song with a period 1–4 except the two auto songs.
  - `tools/export_grand_concert.py`:
    - `export(con: sqlite3.Connection) -> dict[str, list[dict[str, object]] | dict[str, object]]` returns the
      songs, lessons, turns, concerts and scenario (stat caps = 1200 + `single_mode_scenario` column, id 3).
    - `<color=…>` tags are stripped from texts.
    - `main()` exports from `open_copy(DEFAULT_MDB)`, or from a copy passed as `argv[1]` (opened `mode=ro`), into
      `DATA_DIR`. It never writes `playbook.yaml`.
  - `playbook.yaml` (each key with `source:`):
    - `song_periods: {square id: period}` (findings §3 column "Period (playbook)");
    - `token_caps: [200, 250, 300, 350, 400]` (GC-CONCERT-03);
    - `cadence`: {1: [1,2,3,4,4,2,3], 2: [2,2,2,4,5,2,2], 3: [2,2,2,4,5,2,2], 4: [2,2,2,4,5,2,2], 5: [2,2,2,4,3,2,2]}
      (C-03 default);
    - `fan_milestones`: 51 → 60000/40000, 55 → 70000/60000, 71 → 120000/80000 (GC-RACE-03, C-05 Early Dec).

- [ ] **Step 1: Failing tests**

```python
def test_committed_facts_load() -> None:
    f = load_facts()
    assert f.concert_turns() == (24, 36, 48, 60, 72) and f.lessons_from() == 5
    assert f.finale_race_turns() == (74, 76, 78) and [t.turn for t in f.turns if t.camp] == [37, 38, 39, 40, 61, 62, 63, 64]
    assert f.next_concert(25) == 36 and f.next_concert(73) is None

def test_song_costs_sum_to_the_published_totals() -> None:
    totals = Counter[str]()
    for s in load_facts().songs:
        totals.update(s.cost)
    assert dict(totals) == {"da": 252, "pa": 201, "vo": 150, "vi": 275, "co": 196}

def test_global_names_win() -> None:  # findings §2.4
    names = {s.name for s in load_facts().songs}
    assert {"Grow Up and Shine!", "Sky-Blue Spring", "Fanfare for the Future!"} <= names

def test_bad_concert_turn_is_a_facts_error(tmp_path: Path) -> None:
    with pytest.raises(FactsError, match="concert"):
        load_facts(copy_with(tmp_path, "concerts.json", turn_24_to=25))
```
  Also: `test_export_maps_token_ids_and_kinds` (a tiny sqlite DB built in the test with the seven tables the queries
  touch: perf_type 4 → `vi`, square_type 3 → `energy`, colour tags stripped); `test_export_never_opens_rw` (a path
  argument is opened with `mode=ro`, and a write raises `sqlite3.OperationalError`);
  `test_energy_techniques_are_20_30_40`; `test_period_missing_is_a_facts_error`.
- [ ] **Step 2: Run** `.venv/Scripts/python -B -m pytest tests/scenarios tests/tools/test_export_grand_concert.py -q`.
  Expected: FAIL (`ModuleNotFoundError: umabot.policy.scenarios.grand_concert.facts`).
- [ ] **Step 3: Implement**, then run `.venv/Scripts/python tools/export_grand_concert.py` once (it copies master.mdb
  first) and commit its JSON. Write `r-m4-conflicts.md`, one row per observable conflict (design §7.4), with columns
  status, evidence, the fixture still needed, and the sub-milestone:
  - settled by data: C-07 (lessons from 5), C-22 (30 % SSR);
  - partly settled: C-13 (album target 20), C-01 (caps only);
  - still need a fixture: C-01 halving (M4.3), C-03 cadence (M4.2), C-05 Early/Late Dec (M4.4), C-10 song hold
    (M4.4), C-12 token count (M4.3), C-13 album read (M4.2), C-17 LH event titles (M4.3).
- [ ] **Step 4: Check → 0.**
- [ ] **Step 5: Commit** `feat(m4.0): Grand Concert facts from master.mdb`.

### Task 2: Rating model and trainee plans

**Files:**
- Create: `umabot/policy/value/rating.py`, `umabot/policy/trainees/plan.py`
- Test: `tests/policy/__init__.py`, `tests/policy/test_rating.py`, `tests/policy/test_trainee_plan.py`

**Interfaces:**
- Produces:
  - `rating.py`: `GK_DATA = ROOT / "docs" / "reference" / "game-knowledge" / "data"`.
    `RatingTables` (frozen dataclass) with:
    - `load(data_dir: Path = GK_DATA) -> RatingTables` (`stat_score_table.csv`, `rank_thresholds.csv`);
    - `sst(stat: int) -> int` (`ValueError` outside 0..2500);
    - `stat_score(stats: Mapping[str, int]) -> int` (the five `STATS`);
    - `rank(rating: int) -> str` (the highest threshold ≤ rating).
  - `plan.py`: `PLANS_JSON = ROOT / "data" / "trainee_plans.json"`; `Aptitude = Literal["S", "A", "B", "C", "D", "E",
    "F", "G"]`; `PlannedRace(when: str, race: str, why: str)`; `class TraineeError(ValueError)`.
    `TraineePlan` (frozen) has:
    - `card`, `character`, `stars`, `use`, `style`, `distance`, `surface`;
    - `targets: dict[str, int]`, `priority: tuple[str, ...]`;
    - `skills_buy`, `skills_skip: tuple[str, ...]`, `extra_races: tuple[PlannedRace, ...]`;
    - `aptitudes: dict[str, Aptitude]` (from `game.aptitudes`), `career_goals: tuple[str, ...]` (from
      `game.career_goals`);
    - `aptitude(key: str) -> Aptitude` (keys `Turf Dirt Sprint Mile Medium Long Front Pace Late End`).

    `load_plans(path: Path = PLANS_JSON) -> tuple[TraineePlan, ...]`. `find_plan(plans, card: str) -> TraineePlan`
    tries an exact card first, then a unique case-insensitive substring. Otherwise it raises `TraineeError`: 0 matches,
    2+ matches (listing them), or `use` false.

- [ ] **Step 1: Failing tests**

```python
def test_stat_score_matches_the_playbook_example() -> None:  # playbook §3.2: 1200/400/900/400/900 = 9,413
    t = RatingTables.load()
    assert t.stat_score({"speed": 1200, "stamina": 400, "power": 900, "guts": 400, "wit": 900}) == 9413
    assert (t.sst(1200), t.sst(1600)) == (3841, 8013)

def test_rank_edges() -> None:
    t = RatingTables.load()
    assert (t.rank(14499), t.rank(14500), t.rank(15899), t.rank(15900)) == ("A+", "S", "S", "S+")

def test_ambiguous_card_lists_both() -> None:
    with pytest.raises(TraineeError, match=r"Gilded Shrine to Glory.*Crane's Ambition|Crane's Ambition.*Gilded"):
        find_plan(load_plans(), "Kitasan Black")

def test_full_card_name() -> None:
    p = find_plan(load_plans(), "[Gilded Shrine to Glory] Kitasan Black")
    assert (p.style, p.distance, p.aptitude("Long"), p.priority[0]) == ("Front", "Long", "A", "speed")
```
  Also: `test_unique_substring_matches`; `test_unknown_card_is_an_error`; `test_unused_trainee_is_an_error`
  (tmp JSON with `use: false`); `test_sst_out_of_range_raises`.
- [ ] **Step 2: Run** `.venv/Scripts/python -B -m pytest tests/policy -q`. Expected: FAIL (`ModuleNotFoundError`).
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Check → 0.**
- [ ] **Step 5: Commit** `feat(m4.0): rating tables and trainee plans`.

### Task 3: Career memory and the decisions table

**Files:**
- Create: `umabot/policy/memory.py`
- Modify: `umabot/telemetry/rundb.py`
- Test: `tests/telemetry/test_rundb.py`, `tests/policy/test_memory.py`

**Interfaces:**
- Consumes: `RunDb`, `TurnRecord` (M3).
- Produces:
  - `rundb.py`:
    - `Layer = Literal["gate", "planner", "value", "override", "default"]`.
    - `DecisionRow` (frozen) fields: `career_id`, `turn: int | None`, `seq: int`, `screen: str`, `layer: Layer`,
      `inputs: dict[str, object]`, `candidates: list[dict[str, object]]`, `rules: list[str]`, `chosen: str`,
      `config_hash: str`, `playbook_commit: str`, `shadow: bool`, `t: float`.
    - New tables `decisions` (those columns, the dicts and lists as JSON) and `memory(career_id, turn, data_json, t)`.
    - View `outcomes`: every decision row plus `next_state_json`, the first `seen` row of `turn + 1` with a state.
    - `RunDb.decision(career_id, turn, screen, layer, inputs, candidates, rules, chosen, *, config_hash,
      playbook_commit, shadow) -> DecisionRow`: `seq` = 1 + the highest seq for (career, turn), else 1.
    - `RunDb.decisions(career_id) -> list[DecisionRow]`.
    - `RunDb.save_memory(career_id, turn: int | None, data_json: str) -> None`.
    - `RunDb.load_memory(career_id) -> str | None` (the latest).
  - `memory.py`:
    - `CareerMemory` (frozen, `extra="forbid"`): `version: Literal[1] = 1`, `career_id`, `trainee`, `scenario`,
      `turn: int | None = None`, `trainings = 0`, `rests_used = 0`, `recreations_used = 0`, `infirmary_used = 0`,
      `races_run = 0`, `event_defaults = 0`, `finished = False`. Later tasks add fields, always with defaults; the
      version is bumped only when a field's meaning changes.
    - `class MemoryMismatch(ValueError)`.
    - `MemoryStore(db: RunDb, career_id: str)`:
      - `open(trainee: str, scenario: str) -> CareerMemory` loads the latest or creates and saves one. A stored trainee
        or scenario that differs raises `MemoryMismatch`.
      - `memory` (property).
      - `update(**changes) -> CareerMemory` validates, saves and returns.
      - `bump(counter: str, by: int = 1) -> CareerMemory`.

- [ ] **Step 1: Failing tests**

```python
def test_decision_seq_counts_per_turn(tmp_path: Path) -> None:
    db = RunDb(tmp_path / "r.sqlite"); c = db.open_career()
    a = db.decision(c, 9, "career_turn", "gate", {}, [], ["GC-TRAIN-10"], "rest", config_hash="h", playbook_commit="p", shadow=False)
    b = db.decision(c, 9, "training_preview", "value", {}, [], [], "train:speed", config_hash="h", playbook_commit="p", shadow=False)
    assert (a.seq, b.seq) == (1, 2) and db.decisions(c)[1].rules == []

def test_outcome_joins_next_turn_state(tmp_path: Path) -> None:
    db.seen(c, 10, STATE_10, "career_turn")
    assert db._db.execute("SELECT next_state_json FROM outcomes").fetchone()[0] == STATE_10.model_dump_json()

def test_memory_round_trips_and_refuses_another_trainee(tmp_path: Path) -> None:
    s = MemoryStore(db, c); s.open("[Gilded Shrine to Glory] Kitasan Black", "grand_concert"); s.bump("rests_used")
    assert MemoryStore(db, c).open("[Gilded Shrine to Glory] Kitasan Black", "grand_concert").rests_used == 1
    with pytest.raises(MemoryMismatch):
        MemoryStore(db, c).open("[Crane's Ambition] Kitasan Black", "grand_concert")
```
  Also: `test_old_db_file_gains_the_new_tables` (a DB made by M3's schema opens, and `decisions` works);
  `test_memory_unknown_field_rejected`; `test_decisions_survive_reopen`.
- [ ] **Step 2: Run** `.venv/Scripts/python -B -m pytest tests/telemetry/test_rundb.py tests/policy/test_memory.py -q`.
  Expected: FAIL (`AttributeError: 'RunDb' object has no attribute 'decision'`).
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Check → 0.**
- [ ] **Step 5: Commit** `feat(m4.0): career memory and decisions table`.

### Task 4: Scenario protocol and the Grand Concert plugin skeleton

**Files:**
- Create: `umabot/policy/types.py`, `umabot/policy/scenarios/base.py`,
  `umabot/policy/scenarios/grand_concert/{state,config}.py`, `umabot/policy/scenarios/grand_concert/config.yaml`
- Modify: `umabot/policy/scenarios/__init__.py`, `umabot/policy/scenarios/grand_concert/__init__.py`
- Test: `tests/scenarios/grand_concert/test_plugin.py`

**Interfaces:**
- Consumes: `GCFacts`, `load_facts` (Task 1); `CareerMemory`, `Layer` (Task 3); `TurnState`, `FacilityRead`, `Mood`,
  `Unsure`.
- Produces:
  - `types.py`:
    - `Facility = Literal["speed", "stamina", "power", "guts", "wit"]`.
    - `ActionKind = Literal["train", "rest", "recreation", "rest_recreation", "infirmary", "race", "fan_check"]`.
    - `Candidate` (frozen): `kind`, `facility: Facility | None = None`, `value: float = 0.0`,
      `terms: dict[str, float] = {}`, `rules: tuple[str, ...] = ()`; property `key` (`train:<facility>` or the kind).
    - `Removed` (frozen): `key`, `rule`, `why`.
    - `TurnDecision` (frozen): `chosen: Candidate`, `layer: Layer`, `candidates: tuple[Candidate, ...] = ()`,
      `removed: tuple[Removed, ...] = ()`, `rules: tuple[str, ...] = ()`.
  - `base.py`:
    - `ScenarioState` (frozen): `turn`, `phase: str`, `camp: bool`, `concert_turn: bool`, `finale: bool`,
      `lessons_open: bool`.
    - `class ScenarioPolicy(Protocol)` with:
      - `name: str`;
      - `phase(turn: int) -> str`;
      - `concert_turns() -> tuple[int, ...]`;
      - `scenario_state(state: TurnState) -> ScenarioState`, which raises `Unsure`;
      - `gates(state, st, memory) -> TurnDecision | None`;
      - `train_filter(c: Candidate, read: FacilityRead, st) -> Removed | None`;
      - `recovery(state, st, reads: Mapping[str, FacilityRead]) -> TurnDecision`;
      - `weak_turn(st) -> float`.

      M4.2 adds `pre_turn`; M4.3 `value_terms`; M4.4 `checkpoints`, `restart_signals`; Task 10 adds
      `event_overrides`.
  - `scenarios/__init__.py`: `load_scenario(name: str) -> ScenarioPolicy` (`KeyError` names the known scenarios).
  - `grand_concert/__init__.py`: `GrandConcert(facts: GCFacts | None = None, cfg: GCConfig | None = None)`, `name =
    "grand_concert"`.
    - Phases: `pre_debut` (before `lessons_from`), `junior`, `classic_1`, `classic_2`, `senior_1`, `senior_2` (one per
      concert period), `finale` (after the last concert).
    - `scenario_state` checks GC-CONCERT-01. From `lessons_from` to the last concert turn, `concert_in` must equal
      `next_concert(turn) − turn` (0 on a concert turn). Before, it must be None; in the finale it must be None (FINISHED).
      `performance` must be present exactly when lessons are open. Anything else raises `Unsure("concert_in", ...)` or
      `Unsure("performance", ...)`.
    - `gates`, in order:
      1. `infirmary_active` → infirmary (rule `M4-INFIRMARY`);
      2. mood ≤ `recreation_mood_max` → `rest_recreation` in camp (GC-ENERGY-04), else `recreation` (GC-ENERGY-06).
    - `train_filter`: failure ≥ `failure_max`, or the sum of stat gains < `failure_ratio` × failure → GC-TRAIN-10. Power
      with fewer than 2 `performance_gain` keys (not a rainbow) → GC-TRAIN-09.
    - `recovery` (GC-ENERGY-01 subset) takes the first available:
      1. Wit, if it passes `train_filter` and has ≥ 1 card (`len(bonds) ≥ 1`);
      2. `rest_recreation` in camp (GC-ENERGY-04);
      3. `rest`.

      Light Hello outings come in Task 14, energy techniques in M4.2.
    - `weak_turn(st)` = `cfg.scorer.weak_turn[st.phase]`.
  - `state.py`: `GCState(ScenarioState)` adds `concert_in: int | None` and `performance: dict[str, int] | None`.
  - `config.py`: `GCConfig.load(path: Path = CONFIG_YAML) -> GCConfig` (frozen, `extra="forbid"`).
  - `config.yaml` (units in comments):
    - `scorer`:
      - `sp_rating: 2.0` (rating per SP, GK03 §3);
      - `fail_cost: 10.0` (rating per failure %);
      - `halve_above: 1200` (stat; C-01 default);
      - `tie_margin: 1.0` (rating);
      - `weak_turn: {pre_debut: 0, junior: 30, classic_1: 60, classic_2: 80, senior_1: 100, senior_2: 120,
        finale: 0}` (rating; M4.3's tier suite resets these).
    - `gates`:
      - `failure_max: 40` (%);
      - `failure_ratio: 2.0`;
      - `camp_prep_turns: [35, 59]` (GC-ENERGY-03);
      - `camp_energy_min: 80` (%);
      - `recreation_mood_max: BAD`.

- [ ] **Step 1: Failing tests**

```python
def test_phases() -> None:
    gc = GrandConcert()
    assert [gc.phase(t) for t in (4, 5, 24, 25, 37, 49, 61, 72, 73)] == [
        "pre_debut", "junior", "junior", "classic_1", "classic_2", "senior_1", "senior_2", "senior_2", "finale"]

def test_concert_in_mismatch_is_unsure() -> None:  # Review Focus 5 sibling: turn 30 must show 6
    with pytest.raises(Unsure, match="concert_in"):
        GrandConcert().scenario_state(turn_state(turn=30, concert_in=5))

def test_failure_gate() -> None:
    gc, st = GrandConcert(), gstate(turn=30)
    assert gc.train_filter(cand("wit"), read("wit", gains_sum=10, failure=6), st).rule == "GC-TRAIN-10"
    assert gc.train_filter(cand("speed"), read("speed", gains_sum=30, failure=40), st).rule == "GC-TRAIN-10"
    assert gc.train_filter(cand("speed"), read("speed", gains_sum=30, failure=14), st) is None

def test_power_needs_a_rainbow() -> None:
    assert GrandConcert().train_filter(cand("power"), read("power", perf={"vo": 12}), gstate(30)).rule == "GC-TRAIN-09"
```
  Also: `test_camp_flags_from_facts`; `test_infirmary_gate_first`; `test_bad_mood_in_camp_is_rest_recreation`;
  `test_recovery_prefers_wit_with_cards_then_rest`; `test_performance_missing_after_turn_5_is_unsure`;
  `test_finale_concert_in_must_be_none`; `test_load_scenario_unknown_name`; `test_config_rejects_unknown_key`.
- [ ] **Step 2: Run** `.venv/Scripts/python -B -m pytest tests/scenarios -q`. Expected: FAIL (`ImportError: GrandConcert`).
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Check → 0.**
- [ ] **Step 5: Commit** `feat(m4.0): scenario protocol and Grand Concert plugin skeleton`.

### Task 5: Career policy, flows and the decision log

**Files:**
- Create: `umabot/policy/career.py`, `umabot/policy/readers.py`, `umabot/policy/decisions.py`,
  `umabot/policy/flows/{__init__,base,nav,turn}.py`
- Modify: `umabot/supervisor/bot.py` (`BotContext`, `_record`, `_recover`), `umabot/navigation/navigator.py`
  (`Perception.turn_state`), `umabot/supervisor/wiring.py`, `umabot/core/config.py` (`CareerConfig`),
  `config/umabot.yaml`, `umabot/cli/main.py` (`run --trainee`)
- Test: `tests/policy/test_career.py`, `tests/policy/test_decisions.py`, `tests/supervisor/test_bot.py`,
  `tests/cli/test_main.py`

**Interfaces:**
- Consumes: Tasks 2–4; `Policy`, `Step` types, `BotContext`, `Bot`, `Observation`, `Perception`, `PauseRequested`,
  `save_anomaly`, `ScreenGraph`, `read_turn`, `read_facility`, `TemplateLibrary`, `Ocr`.
- Produces:
  - `bot.py`:
    - `BotContext` gains `state: TurnState | None = None` (the `TurnState` read on this observation's frame) and
      `recovered: str | None = None` (`"<NavError kind>:<edge id or step>"` when the previous step ended in recovery).
    - `_record` uses `perception.turn_state` when set: it takes `.turn` from it and writes `db.seen(..., state, ...)`.
    - `HoldPolicy`, `GoPolicy` and `TourPolicy` are unchanged.
  - `navigator.py`: `Perception` gains `turn_state: Callable[[Frame], TurnState] | None = None`.
  - `wiring.py`:
    - `real_perception` sets `turn_state` (the `read_turn` call it already makes; `turn` delegates to it).
    - `build_bot(..., policy_for: Callable[[RunDb], Policy] | None = None)`: when given, the policy is built after the
      run DB and the positional `policy` may be `None`.
    - `career_policy(cfg, db: RunDb, run: RunContext, trainee: TraineePlan, lib, ocr, *, shadow: bool, log) ->
      CareerPolicy`.
  - `config.py`: `CareerConfig(_Section)` with `scenario: Literal["grand_concert"] = "grand_concert"`,
    `confirm_commits: bool = False` (on = pause before every commit, the decision in the reason) and
    `use_alarm_clocks: bool = True`. `UmabotConfig.career`, and the `career:` block in `umabot.yaml`.
  - `readers.py`:
    - `CareerReaders` (frozen dataclass): `turn_state: Callable[[Frame], TurnState]`,
      `facility: Callable[[Frame, str | None], FacilityRead]`, `has: Callable[[Frame, str], bool]`. Later tasks add
      fields whose default is `not_built(name)`.
    - `not_built(name: str) -> Callable[..., NoReturn]` raises `Unsure(name, "reader not built yet")`.
    - `real_readers(lib: TemplateLibrary, ocr: Ocr) -> CareerReaders`.
  - `decisions.py`:
    - `DecisionLog(db: RunDb, career_id: str, config_hash: str, playbook_commit: str, shadow: bool)`.
    - `write(turn: int | None, screen: str, decision: TurnDecision | None = None, *, layer: Layer | None = None,
      inputs: Mapping[str, object] = {}, chosen: str | None = None, rules: Sequence[str] = ()) -> DecisionRow`. A
      `TurnDecision` fills layer, candidates (key, value, terms, rules), removed (as candidates with `removed: rule`),
      rules and chosen.
    - `config_hash(paths: Sequence[Path]) -> str` (sha1 of the bytes, 12 hex).
    - `playbook_commit(root: Path = ROOT) -> str`
      (`git log -1 --format=%h -- docs/reference/grand-concert-playbook.md`, `"unknown"` on failure).
  - `flows/base.py`:
    - `TurnScratch` (dataclass): `turn: int`, `state: TurnState | None = None`, `scans: dict[str, FacilityRead]`,
      `decision: TurnDecision | None = None`, `failures: Counter[str]`, `race_entered: bool = False`,
      `fan_checked: bool = False`, `no_recreation: bool = False`.
    - `FlowContext` (dataclass) holds: `ctx: BotContext`, `store: MemoryStore`, `scratch: TurnScratch`,
      `readers: CareerReaders`, `decisions: DecisionLog`, `plan: TraineePlan`, `scenario: ScenarioPolicy`,
      `cfg: CareerConfig`, `graph: ScreenGraph`, `run_dir: Path`, `log`.
    - `class Flow(Protocol): def step(self, obs: Observation, fx: FlowContext) -> Step`.
    - `pause(fx, obs, reason: str) -> NoReturn`: saves the frame (`save_anomaly(run_dir, frame, "policy")`) and
      raises `PauseRequested(reason, path)`.
    - `first_present(fx, obs, edge_ids: Sequence[str]) -> str`: the first edge whose `Tap.template` is on the frame;
      none → `pause`.
  - `flows/nav.py`: `NavFlow` sends `title`, `home` and `continue_career` to `Go(Screen.CAREER_TURN)`, and `loading` to
    `Hold(1.0)`.
  - `flows/turn.py` `TurnFlow`, M4.0 form, on `career_turn`:
    - `ctx.state` None → pause "no turn state";
    - `scenario_state` Unsure → pause, frame saved;
    - a gate → log it (layer `gate`) and `Do` its edge (`rest`, `recreation`, `rest_recreation`, `infirmary`);
    - otherwise log `chosen="scan"`, layer `gate`, and `Do("open_training")`.

    Task 9 completes it.
  - `career.py`: `CareerPolicy(scenario, plan, readers, db, cfg: CareerConfig, graph, run_dir, *, shadow: bool = False,
    flows: Mapping[Screen, Flow] | None = None, dialog_flows: Mapping[str, Flow] | None = None, log=print)`.
    `next(obs, ctx)`:
    1. On the first call, `MemoryStore.open(plan.card, scenario.name)`; a `MemoryMismatch` pauses.
    2. A new `TurnScratch` whenever `ctx.turn` differs from the scratch's turn.
    3. `ctx.recovered` is counted in `scratch.failures` by edge; the same edge recovered twice in one turn pauses.
    4. A dialog → `dialog_flows[obs.dialog.id]`; none → pause "no flow for dialog <id>".
    5. A screen → `flows[obs.screen]`; none → pause "no flow for <screen>".
    6. With `confirm_commits`, a `Confirm` or a `Do` of a commit edge pauses with the last decision in the reason.

- [ ] **Step 1: Failing tests**

```python
def test_resume_with_another_trainee_pauses(tmp_path: Path) -> None:  # Review Focus 5
    MemoryStore(db, career).open("[Crane's Ambition] Kitasan Black", "grand_concert")
    with pytest.raises(PauseRequested, match="trainee"):
        policy(db, plan=GILDED).next(turn_obs(), ctx(career, turn=8, state=STATE_8))
    assert db.decisions(career) == []

def test_turn_screen_logs_a_scan_decision(tmp_path: Path) -> None:
    step = policy(db).next(turn_obs(), ctx(career, turn=8, state=STATE_8))
    assert step == Do("open_training") and [r.chosen for r in db.decisions(career)] == ["scan"]

def test_infirmary_gate_logged_and_taken(tmp_path: Path) -> None:
    step = policy(db).next(turn_obs(), ctx(career, turn=8, state=STATE_8.model_copy(update={"infirmary_active": True})))
    assert step == Do("infirmary") and db.decisions(career)[0].rules == ["M4-INFIRMARY"]

def test_same_edge_recovered_twice_in_a_turn_pauses(tmp_path: Path) -> None:
    p = policy(db); p.next(turn_obs(), ctx(career, 8, STATE_8, recovered="unregistered_dialog:recreation"))
    with pytest.raises(PauseRequested):
        p.next(turn_obs(), ctx(career, 8, STATE_8, recovered="unregistered_dialog:recreation"))

def test_bot_hands_the_state_and_writes_it(tmp_path: Path) -> None:  # tests/supervisor/test_bot.py rig
    r = rig(tmp_path, policy=Recording(), turn_state=lambda f: STATE_8)
    r.bot.run(resume=False)
    assert r.policy.contexts[0].state == STATE_8 and r.db.last(r.career).state_json == STATE_8.model_dump_json()
```
  Also: `test_no_flow_for_screen_pauses_with_frame`; `test_confirm_commits_pauses_before_a_confirm` (a test flow
  returns `Confirm()` on an opened `rest_confirm`);
  `test_unknown_dialog_without_flow_pauses`; `test_decision_log_flattens_removed_candidates`;
  `test_config_hash_changes_with_the_file`; `test_playbook_commit_unknown_without_git`; `test_bot_recovered_names_edge`;
  CLI `test_run_trainee_refuses_ambiguous_card` (exit 1, nothing opened); `test_run_without_trainee_keeps_hold_policy`.
- [ ] **Step 2: Run** `.venv/Scripts/python -B -m pytest tests/policy tests/supervisor/test_bot.py tests/cli -q`.
  Expected: FAIL (`ModuleNotFoundError: umabot.policy.career`).
- [ ] **Step 3: Implement.** The CLI `run` gains `--trainee CARD`. `find_plan` errors refuse with exit 1 before
  `_bot_command`. With `--live` the CLI calls `_bot_command` with `policy_for=lambda db: wiring.career_policy(...)`;
  without `--live`, see Task 6.
- [ ] **Step 4: Check → 0.**
- [ ] **Step 5: Commit** `feat(m4.0): career policy dispatch and decision log`.

### Task 6: Shadow mode

**Files:**
- Create: `umabot/policy/shadow.py`
- Modify: `umabot/cli/main.py` (`shadow` command; `run --trainee` without `--live`)
- Test: `tests/policy/test_shadow.py`, `tests/cli/test_main.py`

**Interfaces:**
- Consumes: Task 5; `beats_from_session`, `Beat`, `Records` (M3); `Stillness`, `thumb`, `diff` (`watch.py`);
  `Dataset`, `Perception`, `ScreenGuess`, `DialogRegistry`.
- Produces:
  - `ShadowStep` (frozen): `frame: str`, `screen: str`, `dialog: str | None`, `turn: int | None`, `step: str` (as
    `bot._describe`), `decision_seq: int | None`, `refused: str | None`.
  - `shadow_session(ds: Records, session: str, image: Callable[[str], np.ndarray], policy: CareerPolicy, readers:
    CareerReaders, registry: DialogRegistry, career_id: str) -> list[ShadowStep]`:
    - one observation per beat, from the beat's last frame;
    - the screen and dialog come from the verified labels (`ScreenGuess(beat.screen, 1.0)`, `registry.get`);
    - the state comes from the real `readers.turn_state` on `career_turn`;
    - `transition` and `unknown` beats are skipped;
    - a `PauseRequested` or `Unsure` becomes `refused` and the run goes on: shadow never stops.
  - `ShadowLoop(device: Device, perception: Perception, policy: CareerPolicy, career_id: str, cfg: NavConfig, clock,
    sleep, stopped: Callable[[], bool], log)`:
    - `run(max_s: float | None = None) -> int` returns the number of decisions logged;
    - it waits for a still (`Stillness`), confident (≥ `min_confidence`) known screen, identifies its dialog and reads
      the state on `career_turn`;
    - it calls `policy.next`, logs `shadow: <step> on <screen>`, then waits until the thumbnail moves more than
      `still_diff` before looking again;
    - it never calls `click` or `key`.
  - CLI:
    - `umabot shadow SESSION --trainee CARD` writes to `<run>/shadow.sqlite` (never the main run DB) and prints one line
      per step plus `turn beats N, decided N, refused N`. It exits 0 only when every `career_turn` beat has a decision
      row.
    - `umabot run --trainee CARD` without `--live` runs `ShadowLoop` on the live window. Its decisions go to the main
      run DB with `shadow = 1`, on a career row noted `shadow`.

- [ ] **Step 1: Failing tests**

```python
def test_shadow_loop_never_sends_input() -> None:  # FakeDevice over turn -> training -> turn frames
    ShadowLoop(dev, perception, policy, career, NavConfig(), clock.now, clock.sleep, lambda: False, log).run(max_s=20)
    assert dev.clicks == [] and dev.keys == []

def test_shadow_session_decides_on_every_turn_beat(tmp_path: Path) -> None:  # tmp dataset from fixture frames
    steps = shadow_session(ds, "s", ds.image, policy, readers, REG, career)
    turn_steps = [s for s in steps if s.screen == "career_turn"]
    assert turn_steps and all(s.decision_seq is not None for s in turn_steps)

def test_refusal_does_not_stop_the_session(tmp_path: Path) -> None:
    assert [s.refused is not None for s in shadow_session(ds_with_unreadable_turn, ...)] == [True, False]
```
  Also: `test_shadow_waits_for_a_change_before_deciding_again`; `test_shadow_cli_writes_its_own_db`;
  `test_run_trainee_without_live_is_shadow` (fake session: `ShadowLoop` used, `Bot` not built).
- [ ] **Step 2: Run** `.venv/Scripts/python -B -m pytest tests/policy/test_shadow.py tests/cli -q`. Expected: FAIL
  (`ModuleNotFoundError: umabot.policy.shadow`).
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Check → 0.**
- [ ] **Step 5: M4.0 done check:**
  - `.venv/Scripts/umabot shadow golden-c --trainee "[Hot☆Summer Night] Maruzensky"`;
  - `.venv/Scripts/umabot shadow golden-e --trainee "[Gilded Shrine to Glory] Kitasan Black"`, using the card
    golden-e shows on its Career Profile.

  Expected: both exit 0 with `refused 0` (the turn reader read every golden-c turn frame, r-m2-golden round 2). Paste
  both summary lines into the commit message.
- [ ] **Step 6: Commit** `feat(m4.0): shadow mode` and tick M4.0 in `docs/PROGRESS.md` (a sub-list under M4).

### Task 7: Navigation extensions (indexed taps, no Escape after a race, Connecting)

**Files:**
- Modify: `umabot/navigation/graph.py`, `umabot/navigation/navigator.py`, `umabot/supervisor/wiring.py`,
  `config/graph.yaml`, `assets/templates/` + `templates.toml` (`connecting`)
- Test: `tests/navigation/test_graph.py`, `tests/navigation/test_navigator.py`,
  `tests/navigation/test_graph_catalogue.py`

**Interfaces:**
- Consumes: M3 `Tap`, `Edge`, `Navigator`, `Perception`, `ScriptDevice`.
- Produces:
  - `Tap.index: int | None = None`: 1..5, only with a `template`. It means the n-th match of `lib.find_all` from the
    top; fewer matches give `NavError("no_target")`. The model rejects `index` together with `pick="top"`.
  - `Edge.on_unknown: Literal["recover", "pause"] = "recover"`. With `pause`, a wait for this edge that ends on an
    unknown or unidentified still screen (or times out on one) raises `PauseRequested(f"{edge.id}: uncatalogued screen
    (never Escape here)", frame)` with the frame saved. No Escape and no tap are sent.
  - `Perception.busy: Callable[[Frame], bool] = lambda f: False`. A busy frame is never acted on, isn't still, and
    doesn't count toward `unknown_still_s`; the edge's own timeout still applies. `real_perception` sets it to "the
    `connecting` template is on the frame" (R17). The template is cut from the dev frame showing the "Connecting" badge;
    the M3 title-band notes name one in the dialogs data.
  - `graph.yaml`:
    - `choose_2`..`choose_5` (`event_choice`, `tap: {template: choice_row, index: n}`, commit, confirm, `to` as
      `choose_top`);
    - `show_effects` (`event_choice`, `tap: {template: effects_button}`, `to: [event_choice]`, `change: true`);
    - `on_unknown: pause` on `view_results` and `tap_placing` (ruling 3).

- [ ] **Step 1: Failing tests**

```python
def test_unknown_after_race_pauses_without_escape(tmp_path: Path) -> None:  # Review Focus 4
    dev = ScriptDevice({"paddock": PADDOCK, "x": NOISE}, "paddock", {("paddock", "view_results"): "x"}, clock=clock)
    with pytest.raises(PauseRequested, match="view_results"):
        nav(dev).run("view_results")
    assert dev.keys == [] and dev.labels == ["view_results"] and anomalies(tmp_path, "pause")

def test_index_taps_the_nth_row_from_the_top() -> None:  # event_choice fixture with 2 rows
    nav(dev).run("choose_2")
    assert dev.clicks[0][0].y > row_y(1)

def test_busy_frame_is_not_acted_on() -> None:  # a still turn screen with the Connecting badge, then without
    nav(dev).run("open_training")
    assert dev.input_times["open_training"] >= BADGE_GONE_T
```
  Also: `test_index_needs_template`; `test_index_and_top_rejected`; `test_index_beyond_matches_is_no_target`;
  `test_on_unknown_recover_is_default`; `test_connecting_template_on_its_frame_only` (≥ threshold on its fixture,
  ≤ 0.78 on every other `tests/fixtures/screens` frame); `test_real_graph_loads` (still green with the new edges).
- [ ] **Step 2: Run** `.venv/Scripts/python -B -m pytest tests/navigation -q`. Expected: FAIL
  (`ValidationError: index`).
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Check → 0;** `.venv/Scripts/python -B -m pytest -m replay tests/navigation -q` → PASS (no new gaps).
- [ ] **Step 5: Commit** `feat(m4.1): indexed taps, pause after a race, Connecting wait`.

### Task 8: Turn-screen reads: goal (R19), active Infirmary, the concert screen (R10a)

**Files:**
- Create: `umabot/perception/readers/goal.py`
- Modify: `umabot/core/state.py` (`Goal`), `umabot/perception/readers/turn.py`, `umabot/perception/bench.py`,
  `tests/fixtures/readers/turn/` (frames: active Infirmary, a concert turn, one per goal kind)
- Test: `tests/perception/test_goal.py`, `tests/perception/test_turn_reader.py`, `tests/perception/test_bench.py`

**Interfaces:**
- Consumes: `read_turn`, `TURN_FIELDS`, `turn_fields`, `Targets`, `real_setup`.
- Produces:
  - `Goal` (frozen) in `state.py`: `kind: Literal["race", "fans"]`, `race: str | None`, `place: int | None`
    (None = run only), `fans: int | None`. A validator requires `race` for `race` and `fans` for `fans`.
  - `goal.py`: `parse_goal(text: str) -> Goal`. It reads `Run in <race>`, `Place 1st in <race>`,
    `Place top N in <race>`, and the fan-goal wording as it appears on the dev turn frames (golden-d/e/f, Kitasan's
    "5,000 fans" goal). The builder lists the distinct goal lines with `read_turn(...).goal_text` before writing the
    patterns, and each pattern gets a test with its frame id. Matching is case-insensitive, with digits and commas.
    Anything else raises `Unsure("goal", text)`.
  - `read_turn(frame, ocr, lib, concert_turns=..., fonts=None, screen: Literal["career_turn", "concert"] =
    "career_turn")`:
    - **Active Infirmary:** `infirmary_button` found and neither greyed template → `infirmary_active=True`. Greyed →
      False. Neither, or both → `Unsure("infirmary")`.
    - **`screen="concert"`:** the concert turn's layout. There is no Infirmary button (`infirmary_active=False`), and
      "after this turn" reads `concert_in=0`. The turn must be in `concert_turns`, else `Unsure("turn")`.
  - `bench.py`:
    - `TURN_FIELDS` += `"infirmary"` (0/1) and `"goal"` (`"race:<race>:<place|run>"` or `"fans:<n>"`);
    - `Targets.fields_if_labelled["turn"]` += both;
    - a new `BenchReader("concert_turn", "concert", TURN_FIELDS, ...)` with `latency_p95_ms["concert_turn"] = 300.0`.

- [ ] **Step 1: Label.** On the dev sessions:
  - `umabot label sheet <session> --screen career_turn`, then set `infirmary` and `goal` on every labelled turn frame;
  - set the turn fields on the `concert` frames.

  Labels by eye before any bench, r-m2-golden convention. Copy one frame per new case into
  `tests/fixtures/readers/turn/`.
- [ ] **Step 2: Failing tests**

```python
@pytest.mark.parametrize(("text", "goal"), [
    ("Run in Junior Make Debut", Goal(kind="race", race="Junior Make Debut", place=None, fans=None)),
    ("Place top 5 in Japanese Derby", Goal(kind="race", race="Japanese Derby", place=5, fans=None)),
    ("Place 1st in Arima Kinen", Goal(kind="race", race="Arima Kinen", place=1, fans=None)),
])
def test_parse_goal(text: str, goal: Goal) -> None:
    assert parse_goal(text) == goal

def test_unknown_goal_is_unsure() -> None:
    with pytest.raises(Unsure, match="goal"):
        parse_goal("Collect 3 shiny horseshoes")

@pytest.mark.slow
def test_active_infirmary_read() -> None:  # golden-b f1769bdd4566
    assert read_turn(fx("readers/turn/golden-b-f1769bdd4566.png"), Ocr(), LIB).infirmary_active is True

@pytest.mark.slow
def test_concert_turn_reads_zero() -> None:
    s = read_turn(fx("readers/turn/<concert frame>.png"), Ocr(), LIB, screen="concert")
    assert s.concert_in == 0 and s.turn in (24, 36, 48, 60, 72)
```
  Also: the fan-goal pattern test (its frame's OCR text); `test_concert_turn_not_in_map_is_unsure`;
  `test_bench_scores_goal_and_infirmary_when_labelled`.
- [ ] **Step 3: Run** `.venv/Scripts/python -B -m pytest tests/perception -q -m "slow or not slow"`. Expected: FAIL.
- [ ] **Step 4: Implement.**
- [ ] **Step 5: Check → 0.** Then `umabot bench-perception --split dev`: `turn` and `concert_turn` show 0 wrong, and
  the new fields are ≥ 99 % exact on dev.
- [ ] **Step 6: Commit** `feat(m4.1): goal parse, active Infirmary, concert-turn read`. Paste the dev table into the
  commit message.

### Task 9: Turn decider, training scan and the full turn flow

**Files:**
- Create: `umabot/policy/planner/turn.py`, `umabot/policy/flows/train_scan.py`
- Modify: `umabot/policy/flows/turn.py`, `umabot/policy/career.py` (default flows), `umabot/policy/memory.py`
  (`last_state: TurnState | None = None`), `umabot/policy/scenarios/grand_concert/config.yaml` (nothing new unless a
  test needs it)
- Test: `tests/policy/test_turn_decider.py`, `tests/policy/test_turn_flow.py`

**Interfaces:**
- Consumes: Tasks 2, 4, 5, 8 (`Goal`); `FACILITY_CX`; the `select_*`, `train`, `back_training`, `rest`,
  `rest_recreation`, `recreation` and `infirmary` edges and their confirm dialogs.
- Produces:
  - `TurnDecider(scenario: ScenarioPolicy, rating: RatingTables, plan: TraineePlan, weights: ScorerWeights)`, where
    `ScorerWeights` is `GCConfig.scorer`:
    - `before_scan(state, st, memory) -> TurnDecision | None`: `scenario.gates`.
    - `train_terms(state, read) -> dict[str, float]`:
      - `stat:<s>` = `SST(min(p + g', cap)) − SST(p)`, where `p` is the current stat and `g'` = g up to
        `halve_above`, half of the part above it;
      - `sp` = `sp_rating × gains["sp"]`;
      - `fail` = `−fail_cost × failure`.
    - `decide(state, st, memory, reads: Mapping[str, FacilityRead]) -> TurnDecision`:
      1. candidates `train:<f>` for each read;
      2. `scenario.train_filter` removals;
      3. value = Σ terms;
      4. ties within `tie_margin` → higher `level`, then `plan.priority` order;
      5. no candidate left, best < `scenario.weak_turn(st)`, or (turn in `camp_prep_turns` and energy <
         `camp_energy_min`, GC-ENERGY-03) → `scenario.recovery(...)` (layer `gate`, the triggering rule first).

      Otherwise layer `value`.
  - `TrainScanFlow` on `training_preview`:
    1. Read the selected facility with `readers.facility(frame, scratch.expect)`. `Unsure` → `Hold(0.5)`, and the
       third refusal in a row pauses.
    2. Store the read in `scratch.scans`.
    3. While a facility is unscanned (order speed → wit) → `Do("select_<f>")`.
    4. With all five → `decide` and write the decision.
    5. Chosen `train:f` → `Do("train")` when f is selected, else `Do("select_<f>")`.
    6. Anything else → `Do("back_training")`.
  - `TurnFlow`, completed:
    - on `career_turn`, write `memory.last_state`;
    - with no `scratch.decision`, gate or scan as in Task 5;
    - with a decision made in an earlier visit: a `train` → `Do("open_training")`; `rest` → `Do("rest")` (camp
      `rest_recreation`); `recreation` → `Do("recreation")`, but `scratch.no_recreation` → re-decide as `rest` with rule
      `M4-NO-RECREATION`; `infirmary` → `Do("infirmary")`;
    - the dialog flows for `rest_confirm`, `recreation_confirm`, `rest_recreation_confirm` and `infirmary_confirm`
      return `Confirm()` when the dialog matches `scratch.decision`, else `Cancel()`, and bump the matching memory
      counter on `Confirm`;
    - a `ctx.recovered` of `unregistered_dialog:recreation` sets `scratch.no_recreation` (ruling 6).
  - `CareerPolicy`'s default flows map `career_turn → TurnFlow`, `training_preview → TrainScanFlow`, and `title`,
    `home`, `continue_career`, `loading` → `NavFlow`.

- [ ] **Step 1: Failing tests**

```python
def test_higher_sst_gain_wins() -> None:  # Speed 600 +12 beats Wit 600 +10 at equal failure
    d = decider().decide(STATE, st(30), MEM, {"speed": read("speed", speed=12), "wit": read("wit", wit=10)})
    assert d.chosen.key == "train:speed" and d.layer == "value"

def test_gain_above_1200_counts_half() -> None:
    terms = decider().train_terms(state(speed=1190), read("speed", speed=20))
    assert terms["stat:speed"] == SST(1205) - SST(1190)  # 10 in full, 10 halved

def test_everything_filtered_takes_recovery() -> None:
    d = decider().decide(STATE, st(30), MEM, {f: read(f, failure=45) for f in FACILITIES})
    assert d.chosen.kind == "rest" and d.rules[0] == "GC-TRAIN-10"

def test_resumed_turn_rescans_before_training(tmp_path: Path) -> None:  # Review Focus 1: Bot rig, fresh policy
    r = rig(tmp_path, start="training_preview", resume=True, intended=(8, "train"))
    r.bot.run(resume=True)
    assert r.dev.labels[:5] == ["select_stamina", "select_power", "select_guts", "select_wit", "select_speed"] \
        and r.dev.labels.count("train") == 1

def test_full_turn_through_the_bot(tmp_path: Path) -> None:  # speed selected on arrival; speed wins; turn 9 follows
    assert r.dev.labels == ["open_training", "select_stamina", "select_power", "select_guts", "select_wit",
                            "select_speed", "train"]
    assert [d.chosen for d in r.db.decisions(r.career)] == ["scan", "train:speed"]
```
  Also: `test_tie_goes_to_level_then_priority`; `test_camp_prep_low_energy_takes_wit`;
  `test_rest_in_camp_uses_rest_recreation`; `test_confirm_only_the_decided_dialog` (a `rest_confirm` while the
  decision is recreation → `Cancel`); `test_recreation_unregistered_falls_back_to_rest`;
  `test_unreadable_facility_three_times_pauses`; `test_decide_under_1_5_s` (five real dev reads, `time.perf_counter`).
- [ ] **Step 2: Run** `.venv/Scripts/python -B -m pytest tests/policy -q`. Expected: FAIL (`ModuleNotFoundError:
  umabot.policy.planner.turn`).
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Check → 0.** Re-run Task 6 step 5. Expected: still `refused 0`, and the training beats now carry
  `train:<f>` decisions.
- [ ] **Step 5: Commit** `feat(m4.1): turn decider, training scan and turn flow`.

### Task 10: Events (E1, E5) and the event chooser

**Files:**
- Create: `umabot/perception/readers/event.py`, `umabot/policy/events/chooser.py`, `umabot/policy/flows/event.py`,
  `umabot/policy/scenarios/grand_concert/events.yaml`, `tests/fixtures/readers/event/`
- Modify: `umabot/core/state.py`, `umabot/policy/readers.py` (`event`, `skip_quick`),
  `umabot/policy/scenarios/base.py` and `grand_concert/__init__.py` (`event_overrides`),
  `grand_concert/config.yaml` (`events:`), `config/graph.yaml` (`event_skip_on`, `event_quick_on`),
  `assets/templates/` + `templates.toml`, `umabot/perception/bench.py`, `umabot/policy/memory.py`
- Test: `tests/perception/test_event_reader.py`, `tests/policy/test_event_chooser.py`, `tests/policy/test_event_flow.py`

**Interfaces:**
- Consumes: Tasks 5, 7 (`choose_2..5`, `show_effects`), 9 (`memory.last_state`); the `choice_row` and
  `effects_button` templates; `RatingTables`.
- Produces:
  - `state.py`:
    - `Effect` (frozen): `kind: Literal["stat", "energy", "sp", "mood", "perf", "hint", "bond", "other"]`, `key: str`,
      `amount: int`.
    - `EventChoice` (frozen): `index: int` (1..5), `label: str`, `effects: tuple[Effect, ...]`, `parsed: bool`.
    - `EventRead` (frozen): `title: str`, `choices: tuple[EventChoice, ...]`.
    - `SkipQuick` (frozen): `skip: bool`, `quick: bool`.
  - `event.py`:
    - `parse_effect(line: str) -> Effect | None`. Examples: `Speed +20`, `Energy +10`, `Skill Pts +15` /
      `Skill points +15`, `Mood +1`, `Dance +20` (PERF), `<skill> hint +1`, `<name> bond +5`. A line starting
      "Randomly" or containing " or " makes the choice unparsed. None means not an effect line.
    - `read_event(frame, ocr, lib) -> EventRead`: the title is single-line OCR of the event banner. The game-view rows
      come from `choice_row` `find_all`. The side-panel Choices view (anchored on its "Choices" header template) gives
      the green label bars and the white effect boxes, each line read by single-line OCR after an ink-row scan
      (ruling 14). Validators: panel not shown → `Unsure("panel")`; the panel's bar count ≠ the row count →
      `Unsure("choices")`; bar n's label not matching row n's text (rapidfuzz ratio ≥ 80) → `Unsure("choices")`.
    - `read_skip_quick(frame, lib) -> SkipQuick`: templates for the on and off states of both toggles, cut from dev
      frames. No match → `Unsure("skip_quick")`.
  - `chooser.py`:
    - `EventPick` (frozen): `index: int`, `layer: Layer`, `rules: tuple[str, ...]`, `values: tuple[float, ...]`.
    - `EventChooser(rating: RatingTables, weights: EventWeights, overrides: Sequence[EventOverride])`.
    - `choose(ev: EventRead | None, state: TurnState | None) -> EventPick`, in order:
      1. **Override:** an override whose `title` matches (ratio ≥ 90), or whose `label` matches a choice (ratio ≥ 90)
         → that choice, layer `override`, its rule.
      2. **Effect score:** with every choice parsed and a state, value =
         - Σ SST deltas (current stats, `halve_above`);
         - `energy_value` × min(energy, 100 − state.energy);
         - `sp_rating` × SP, `mood_value` × mood steps, `token_value` × tokens, `hint_value` × hint levels.

         The max wins (lowest index on ties), layer `value`.
      3. **Default:** otherwise index 1, layer `default`, rule `EVENT-DEFAULT` (design call 1).
  - `EventOverride` (frozen): `title: str | None`, `label: str | None`, `choice: int`, `rule: str`. `events.yaml` holds
    GC-EVENT-07 (label "No, I think I'm okay." → its index). M4.3 adds the rest.
  - `config.yaml` `events:`: `energy_value: 4.0` (rating per energy, GC-ENERGY-08: above the default),
    `mood_value: 40.0` (rating per mood step), `token_value: 1.0` (rating per token; M4.2 shadow prices replace it),
    `hint_value: 15.0` (rating per hint level).
  - `EventFlow`:
    - On `event_dialogue`: `skip_quick` off → `Do("event_skip_on")` / `Do("event_quick_on")`; `Unsure` →
      `Do("advance_event")`; otherwise `Do("advance_event")`.
    - On `event_choice`: `read_event`. On `Unsure("panel")` the first time this turn → `Do("show_effects")`. Then
      `choose` (on another `Unsure` the read is None) and write the decision (inputs: title, choices, effects).
      `layer == "default"` → `memory.event_defaults += 1` and the frame saved as `event_default`. Then
      `Do(CHOICE_EDGES[index - 1])` with `CHOICE_EDGES = ("choose_top", "choose_2", "choose_3", "choose_4",
      "choose_5")`.
  - `bench.py`: `BenchReader("event", "event_choice", ("title", "effects"), ...)`. `effects` is labelled
    `"1:speed+20|2:energy+10,guts+10"`. Title scoring is fuzzy ≥ 98; `latency_p95_ms["event"] = 1500.0`.

- [ ] **Step 1: Label.** Set `title`, `effects` and `settled` on every `event_choice` frame in the dev sessions (≈ 51),
  and the toggle state on the `event_dialogue` frames that show Skip/Quick. Copy fixtures (both panel states, a 3-choice
  event, one with the panel missing) into `tests/fixtures/readers/event/`.
- [ ] **Step 2: Failing tests**

```python
@pytest.mark.slow
def test_reads_the_cook_event() -> None:  # dev-a-13e50cbd826e
    ev = read_event(fx("screens/event_choice/dev-a-13e50cbd826e.png"), Ocr(), LIB)
    assert ev.title == "Let's Cook!" and [c.effects for c in ev.choices] == [
        (Effect(kind="stat", key="speed", amount=20),),
        (Effect(kind="energy", key="energy", amount=10), Effect(kind="stat", key="guts", amount=10))]

def test_panel_rows_mismatch_takes_top_default(tmp_path: Path) -> None:  # Review Focus 2
    step = flow_on(event_obs(), readers(event=raises(Unsure("choices"))))
    assert step == Do("choose_top") and db.decisions(c)[-1].layer == "default" and anomalies(tmp_path, "event_default")

def test_energy_beats_a_small_stat_when_energy_is_low() -> None:
    pick = chooser().choose(ev(("speed", 10), ("energy", 15)), state(energy=40))
    assert pick.index == 2 and pick.layer == "value"

def test_override_by_label() -> None:
    assert chooser().choose(ev_labels("Yes!", "No, I think I'm okay."), STATE).rules == ("GC-EVENT-07",)
```
  Also: `test_parse_effect_table` (parametrised, with "Randomly" → unparsed); `test_unparsed_choice_takes_default`;
  `test_energy_counts_only_up_to_100`; `test_skip_off_turns_it_on` (flow); `test_show_effects_only_once_per_turn`;
  `test_choice_edges_cover_five`.
- [ ] **Step 3: Run** `.venv/Scripts/python -B -m pytest tests/perception/test_event_reader.py tests/policy -q -m "slow
  or not slow"`. Expected: FAIL.
- [ ] **Step 4: Implement.**
- [ ] **Step 5: Check → 0.** Then `umabot bench-perception --split dev`: `event` shows 0 wrong.
- [ ] **Step 6: Commit** `feat(m4.1): event reader and chooser`, with the dev table.

### Task 11: Races and goals (E2 with fans, goal races, fan goals)

**Files:**
- Create: `umabot/perception/readers/race_list.py`, `umabot/policy/planner/races.py`, `umabot/policy/flows/race.py`,
  `tests/fixtures/readers/race_list/`
- Modify: `umabot/core/state.py`, `umabot/policy/readers.py` (`race_list`, `goal`), `umabot/policy/memory.py`
  (`goal: Goal | None = None`, `fans: int | None = None`, `goal_met: str | None = None`),
  `umabot/policy/flows/turn.py` (goal kept, fan check), `umabot/policy/career.py`,
  `grand_concert/config.yaml` (`races:`), `config/graph.yaml` (`race_row_1`, `race_row_2`), `config/dialogs.yaml`
  (`goal_failed`, unverified, pause), `assets/templates/` + `templates.toml`, `umabot/perception/bench.py`
- Test: `tests/perception/test_race_list_reader.py`, `tests/policy/test_goal_planner.py`, `tests/policy/test_race_flow.py`

**Interfaces:**
- Consumes: Tasks 2 (aptitudes), 5, 7 (`on_unknown`), 8 (`parse_goal`, `Goal`), 9; the `race_day`, `enter_race`,
  `race_start_wait`, `back_races`, `open_races`, `view_results`, `tap_placing`, `result_next` and `result_next_chibi`
  edges; the `race_entry` dialog.
- Produces:
  - `state.py`:
    - `Grade = Literal["G1", "G2", "G3", "OP", "Pre-OP", "Debut", "Maiden"]`.
    - `RaceRow` (frozen): `grade: Grade`, `surface: Literal["turf", "dirt"]`, `distance_m: int`,
      `distance: Literal["sprint", "mile", "medium", "long"]`, `fans_reward: int`, `selected: bool`, `y: int`.
    - `RaceListRead` (frozen): `fans: int`, `selected_name: str`, `rows: tuple[RaceRow, ...]`, with exactly one row
      selected.
  - `race_list.py`: `read_race_list(frame, ocr, lib) -> RaceListRead`:
    - the trainee's "N Fans" (left panel);
    - the selected race's name, from the banner title by single-line OCR;
    - the visible rows: grade badge, course line (`<track> <Turf|Dirt> <m>m (<Sprint|Mile|Med|Long>)`) and "+N fans".

    Validators: fans 0..2,000,000; distance 1000..3600; course class consistent with the metres; exactly one selected
    row → otherwise `Unsure`.
  - `races.py` `GoalPlanner(plan: TraineePlan, weights: RaceWeights)`:
    - `name_matches(goal: Goal, read: RaceListRead) -> bool`: lower-case rapidfuzz ratio ≥ 80 between `goal.race` and
      `selected_name`.
    - `needs_fan_check(goal: Goal | None, state: TurnState, memory) -> bool`: a fan goal not yet met, with
      `goal_turns_left ≤ fan_check_turns`.
    - `fan_race(goal: Goal, read: RaceListRead) -> RaceRow | None`: `read.fans ≥ goal.fans` → None. Otherwise:
      1. rows whose surface and distance aptitude are ≥ B;
      2. the highest grade, then the highest `fans_reward`;
      3. none qualifies → the highest `fans_reward`, with rule `GC-RACE-02-fallback`.
  - `config.yaml` `races: fan_check_turns: 6` (turns before a fan goal's deadline when the race list is checked).
  - `graph.yaml`: `race_row_1`, `race_row_2` (`race_list`, tap the row template with `index: n`,
    `to: [race_list]`, `change: true`).
  - `RaceFlow`:
    - `race_day` → `Do("race_day")`.
    - `race_list`:
      - `scratch.race_entered` → `Do("race_start_wait")`;
      - read the list (`Unsure` → pause);
      - on a goal race (`state` from `race_day` or the goal turn), the selected race must match `memory.goal`.
        Match → `Do("enter_race")`; mismatch → pause "race <name> is not the goal <race>".
      - on a fan check: write `memory.fans`; with no race needed, `memory.goal_met` is set and `Do("back_races")`.
        With a race, `Do("race_row_<n>")` until it is the selected row, then `Do("enter_race")`. The decision row has
        layer `gate`, rule `GC-RACE-02`.
    - `race_entry` (opened) → `Confirm()`, then `scratch.race_entered = True` and `races_run += 1`.
    - `paddock` → `Do("view_results")`; `race_placing` → `Do("tap_placing")`; `result` →
      `Do(first_present(["result_next", "result_next_chibi"]))`.
  - `TurnFlow` on `career_turn`:
    - parses `state.goal_text` with `readers.goal` into `memory.goal` (`Unsure` → pause);
    - when `needs_fan_check` holds and `scratch.fan_checked` is false, sets `fan_checked` and returns
      `Go(Screen.RACE_LIST)`; the fan check is logged before the scan.
  - `dialogs.yaml`: `goal_failed` (stop, unverified, pause). Its title is filled when a real frame exists (ruling 4).
    Until then a lost goal pauses through ruling 3.
  - `bench.py`: `BenchReader("race_list", "race_list", ("fans", "race", "grade", "rows"), ...)`,
    `latency_p95_ms["race_list"] = 600.0`.

- [ ] **Step 1: Label** the `race_list` frames (≈ 50; `fans`, `race`, `grade`, and `rows` as
  `"G2:turf:2200:5400*|G1:turf:1600:10500"` with `*` on the selected row). Copy fixtures, including golden-b
  `51f5615aca40`.
- [ ] **Step 2: Failing tests**

```python
@pytest.mark.slow
def test_reads_the_kyoto_list() -> None:  # golden-b 51f5615aca40
    r = read_race_list(fx("screens/race_list/golden-b-51f5615aca40.png"), Ocr(), LIB)
    assert r.fans == 33639 and r.selected_name == "Kyoto Shimbun Hai"
    assert [(x.grade, x.distance_m, x.fans_reward, x.selected) for x in r.rows] == [
        ("G2", 2200, 5400, True), ("G1", 1600, 10500, False)]

def test_goal_race_mismatch_pauses_without_entering(tmp_path: Path) -> None:  # Review Focus 3
    with pytest.raises(PauseRequested, match="not the goal"):
        flow_on(race_list_obs(), memory(goal=Goal(kind="race", race="Japanese Derby", place=5, fans=None)),
                readers(race_list=lambda f: KYOTO))

def test_race_list_after_confirmed_entry_waits_not_reenters() -> None:  # Review Focus 1
    assert flow_on(race_list_obs(), scratch(race_entered=True)) == Do("race_start_wait")

def test_fan_race_respects_aptitude() -> None:  # Kitasan: Mile C, Medium A
    assert planner(KITASAN).fan_race(fans_goal(5000), read(fans=1200, rows=[g1_mile, g3_medium])) == g3_medium
```
  Also: `test_fans_met_needs_no_race`; `test_fan_check_once_per_turn`; `test_fallback_rule_logged`;
  `test_goal_parsed_into_memory`; `test_result_next_picks_the_present_button`; `test_race_list_validators`
  (two selected rows → `Unsure`).
- [ ] **Step 3: Run** `.venv/Scripts/python -B -m pytest tests/perception/test_race_list_reader.py tests/policy -q -m
  "slow or not slow"`. Expected: FAIL.
- [ ] **Step 4: Implement.**
- [ ] **Step 5: Check → 0.** Then `umabot bench-perception --split dev`: `race_list` shows 0 wrong.
- [ ] **Step 6: Commit** `feat(m4.1): race list reader, goal and fan races`, with the dev table.

### Task 12: Concerts and the end of the career (R10b, E3, E4)

**Files:**
- Create: `umabot/perception/readers/concert.py`, `umabot/perception/readers/career_rank.py`,
  `umabot/policy/flows/concert.py`, `umabot/policy/flows/end.py`, `tests/fixtures/readers/career_rank/`
- Modify:
  - perception: `umabot/perception/classify/screens.py` (`Screen.CAREER_COMPLETE = "career_complete"`),
    `config/screens.yaml`, `umabot/perception/bench.py`;
  - navigation config: `config/graph.yaml`, `config/dialogs.yaml` (`complete_career_confirm`),
    `assets/templates/` + `templates.toml`;
  - domain and policy: `umabot/core/state.py` (`CareerRank`, `FinalResult`), `umabot/policy/readers.py`
    (`concert_result`, `career_rank`), `umabot/policy/memory.py` (`final: FinalResult | None = None`,
    `great_successes: int = 0`), `umabot/policy/career.py`;
  - data and docs: dataset labels (dev-d end frames), `tests/fixtures/README.md`
- Test: `tests/perception/test_career_rank.py`, `tests/perception/test_screens.py`,
  `tests/navigation/test_dialogs.py`, `tests/policy/test_end_flow.py`, `tests/navigation/test_graph_catalogue.py`

**Interfaces:**
- Consumes: Tasks 5, 8 (`read_turn(screen="concert")`), 11 (`result` handling); `RatingTables.rank`, `stat_score`;
  the `concert_start`, `grand_concert_start` and `concert_ff` edges; the `concert_start` dialog; `carat_visible`.
- Produces:
  - Classifier rule `career_complete` (anchor: the "Complete Career" button, cut from dev-d `a46490c89878`), placed
    before `popup`/`dialog` with `overlaps: [popup, dialog]`. Relabel dev-d `a46490c89878` and `eddeaf7e0af5` as
    `career_complete`, `ccb81a3eb878` as `dialog` with `dialog=complete_career_confirm`, and set `rating=11416`,
    `rank=A` on `494168f9d1fc`.
  - `graph.yaml`:
    - `needs_policy` += `career_complete`;
    - `complete_career` (tap the button → `[dialog]`, `opens: complete_career_confirm`);
    - `career_complete_skills` (tap `skills_button` → `[skill_list]`) and `career_complete_lessons` (→ `[lessons]`),
      used by M4.2–4.3 and by the dev-d recording;
    - `back_skills.to` and `back_lessons.to` += `career_complete`.
  - `dialogs.yaml` `complete_career_confirm`: kind `commit`, screens `[dialog]`, text `["Finish this Career
    playthrough?"]`, action `back`, button `finish_button`, `then: [loading, result]`, verified, fixture
    `dialogs/complete_career_confirm/dev-d-ccb81a3eb878.png`.
  - `CareerRank` (frozen): `rank: str`, `rating: int` (0..100000). `FinalResult` (frozen): `rank`, `rating`,
    `stats: dict[str, int]` (the last turn's), `stat_score: int`, `residual: int`.
  - `career_rank.py`: `read_career_rank(frame, ocr, lib) -> CareerRank` (anchor: the "CAREER RANK" header template;
    rating by glyphs or OCR right of "Rating"). The rank badge must equal `RatingTables.rank(rating)`, else
    `Unsure("rank")`.
  - `concert.py`: `read_concert_result(frame, lib) -> Literal["great_success", "success"]` (the banner templates; `Unsure`
    otherwise). It is a measurement only: `Unsure` is logged and never pauses.
  - `ConcertFlow`:
    - on `concert`: `readers.turn_state(frame)` with `screen="concert"` must give a concert turn, else pause.
      `Do(first_present(["grand_concert_start", "concert_start"]))`. Lessons come in M4.2.
    - `concert_start` (opened) → `Confirm()`; the finale's cutscene box is left as is.
    - `concert_live` → `Do("concert_ff")`.
    - a `result` that reads as a concert result → `great_successes += 1` on `great_success`, then Next.
  - `EndFlow`:
    - `career_complete` → write a decision (layer `gate`, rule `GC-END-03`; skills and lessons skipped in M4.1) and
      `Do("complete_career")`.
    - `complete_career_confirm` → `Confirm()` and `memory.finished = True`.
    - `result` with `memory.finished`: read the rank. Up to 3 `Unsure` → `Hold(1.0)`, then pause. Write
      `memory.final` (stats from `last_state`, residual = rating − stat score, logged), `db.end_career`, the decision row
      `chosen="done"`, then `Done()`.

- [ ] **Step 1: Label and cut** (frames above; concert results in golden-c/d). Add fixtures.
- [ ] **Step 2: Failing tests**

```python
@pytest.mark.slow
def test_reads_the_maruzensky_rank() -> None:  # dev-d 494168f9d1fc: A, 11,416
    assert read_career_rank(fx("readers/career_rank/dev-d-494168f9d1fc.png"), Ocr(), LIB) == CareerRank(rank="A", rating=11416)

@pytest.mark.slow
def test_complete_career_confirm_is_not_a_carat() -> None:  # Global Constraints: carat false positive
    f = fx("dialogs/complete_career_confirm/dev-d-ccb81a3eb878.png")
    assert not carat_visible(f, LIB) and REG.identify(f, classify(f, LIB, RULES), Ocr(), LIB).id == "complete_career_confirm"

def test_end_flow_reads_rank_ends_career_and_is_done(tmp_path: Path) -> None:
    steps = drive(["career_complete", "complete_career_confirm", "result"], finished_after=1)
    assert steps == [Do("complete_career"), Confirm(), Done()] and db_career_ended(c)

def test_concert_screen_off_the_turn_map_pauses() -> None:
    with pytest.raises(PauseRequested):
        flow_on(concert_obs(), readers(turn_state=lambda f: state(turn=30, concert_in=0)))
```
  Also: `test_career_complete_classified` (both dev-d frames; the old `unknown` fixtures still unknown);
  `test_finale_uses_grand_concert_start`; `test_rank_badge_disagrees_is_unsure`; `test_concert_result_unsure_only_logs`;
  `test_residual_logged`; replay `test_recorded_sessions_have_no_graph_gaps` (dev-d) still PASS.
- [ ] **Step 3: Run** `.venv/Scripts/python -B -m pytest tests/perception tests/navigation tests/policy -q -m "slow or
  not slow"`. Expected: FAIL.
- [ ] **Step 4: Implement.**
- [ ] **Step 5: Check → 0**; `pytest -m replay tests/navigation -q` → PASS.
- [ ] **Step 6: Commit** `feat(m4.1): concerts, career complete and the final rank`.

### Task 13 [LIVE]: Shakedown career (Kitasan Black)

**Files:**
- Modify: whatever the pauses show (fixtures, templates, `screens.yaml`, `dialogs.yaml`, `graph.yaml`, readers), each
  with its test as in Tasks 7–12; `docs/incidents.md`
- Create: `docs/milestones/r-m4.1-live.md` (started here)

Setup **[LIVE]**:
- the owner's fresh Kitasan Black Grand Concert career, at its opening story, full-screen 1920×1080;
- computer use granted `umamusumeprettyderby.exe`;
- `safety.dry_run: false` for this session only;
- the card read off the Career Profile by Claude and used exactly as `--trainee`.

Pauses are allowed here (ruling 7): this career is dev data.

- [ ] **Step 1 [LIVE]:** `umabot record dev-m4a --split dev --minutes 600` in the background for the whole career
  (restart it if it ends).
- [ ] **Step 2 [LIVE]:** `umabot run --trainee "<card>"` (shadow) for 3 turns while Claude plays them by hand. Expected:
  a decision row per turn, no input in the log, and decisions that read sensibly.
- [ ] **Step 3 [LIVE]:** `umabot run --live --trainee "<card>"`, with `career.confirm_commits: true` for the first 3
  turns (every commit pauses with its decision; Claude checks it, then `--resume`), then `false`.
- [ ] **Step 4: Fix loop.** On each pause:
  1. read the reason and the saved frame;
  2. copy the frame into fixtures;
  3. fix it in the owning module with a regression test (`debug-stuck-run` skill §3–4);
  4. check → 0, commit `fix(m4.1): …`;
  5. `umabot run --live --resume --trainee "<card>"`.

  Never resume past an unexplained pause. A carat pause means stop the session and write the incident.
- [ ] **Step 5 [LIVE]: Captures for missing screens**, by hand, only while the bot is stopped:
  - When Light Hello's outings unlock (Recreation opens a chooser; ruling 6), capture it with
    `umabot capture recreation_chooser --count 3`, then Cancel.
  - If a goal race is lost, capture the Try Again screen and its alarm-clock dialog. Claude retries by hand only if
    the dialog shows no carat cost.
- [ ] **Step 6 [LIVE]:** end at the Career Rank screen (ruling 5). Leave Sparks and Epithet to Claude by hand: Confirm
  the sparks (never Reroll), and leave "Do not show again" as it is.
- [ ] **Step 7:** set `safety.dry_run: true` again (`git diff config/umabot.yaml` clean). In `r-m4.1-live.md` record:
  - each pause: turn, reason, frame, fix commit;
  - minutes per turn and the total;
  - the rating and rank;
  - decision counts by layer;
  - `event_defaults`.
- [ ] **Step 8: Commit** `docs(m4.1): shakedown career log`.

### Task 14: Recreation chooser (R12) and the dev-m4a data

**Files:**
- Create: `umabot/perception/readers/recreation.py`, `umabot/policy/flows/recreation.py`,
  `tests/fixtures/readers/recreation/`
- Modify:
  - perception: `umabot/core/state.py` (`RecreationRead`), `umabot/perception/classify/screens.py`
    (`Screen.RECREATION_SELECT = "recreation_select"`), `config/screens.yaml`, `umabot/perception/bench.py`;
  - navigation config: `config/graph.yaml`, `config/dialogs.yaml` (alarm and goal-failed entries verified if Task 13
    met them), `assets/templates/` + `templates.toml`;
  - policy: `umabot/policy/readers.py`, `umabot/policy/memory.py` (`outings_used: int = 0`,
    `lh_unlocked: bool = False`), `umabot/policy/scenarios/grand_concert/__init__.py` (`recovery` adds the outing),
    `umabot/policy/flows/turn.py`;
  - data: dataset labels (dev-m4a)
- Test: `tests/perception/test_recreation_reader.py`, `tests/policy/test_recreation_flow.py`,
  `tests/navigation/test_graph_catalogue.py`

**Interfaces:**
- Consumes: Task 13's frames and recording; Tasks 4, 9.
- Produces:
  - Classifier rule `recreation_select`, placed before `popup`/`dialog` with `overlaps: [popup, dialog]`.
  - `graph.yaml`:
    - `recreation.to` += `recreation_select`;
    - `recreation_lh` (tap the Light Hello row) and `recreation_plain` (tap the plain row). Their `to` and `opens` are
      as the frames show; each is a commit with `confirm: true` if it spends the turn without a confirm dialog;
    - `back_recreation_select` (Escape → `career_turn`).
  - `RecreationRead` (frozen): `lh_available: bool`, `lh_progress: int` (0..5).
    `read_recreation(frame, lib) -> RecreationRead`.
  - `GrandConcert.recovery` order becomes Wit → Light Hello outing (`memory.lh_unlocked` and `outings_used < 5`,
    GC-ENERGY-01/02) → camp `rest_recreation` → rest. In the turn flow a recovery `recreation` with `lh_available`
    takes `recreation_lh`, otherwise `recreation_plain`.
  - `RecreationFlow` on `recreation_select`, and a dialog flow for whatever confirm follows. It bumps `outings_used`
    and sets `lh_unlocked` the first time the row shows.
  - If Task 13 met them: the alarm-retry / Try Again screen (`alarm_retry` edge, carat-guarded `confirm: true`; used
    only when `career.use_alarm_clocks` and the dialog shows no carat) and `goal_failed` (verified, pause), each with a
    fixture and a carat false-positive test.
- [ ] **Step 1: Label dev-m4a** in full (screens, dialogs, and the turn, training, event, race-list and rank fields),
  r-m2-golden convention. Then add `dev-m4a` to the graph-catalogue sessions.
- [ ] **Step 2: Failing tests:** `test_reads_lh_row_and_progress` (the captured frames);
  `test_recreation_select_classified`; `test_recovery_prefers_lh_outing_over_rest`; `test_plain_row_when_no_lh`;
  `test_outings_capped_at_5`; replay `test_recorded_sessions_have_no_graph_gaps` with dev-m4a.
- [ ] **Step 3: Run** `.venv/Scripts/python -B -m pytest tests/perception tests/policy tests/navigation -q -m "slow or
  not slow or replay"`. Expected: FAIL.
- [ ] **Step 4: Implement.**
- [ ] **Step 5: Check → 0.** Then `umabot bench-perception --split dev`: every M4.1 reader (`turn`, `concert_turn`,
  `event`, `race_list`, `career_rank`, `recreation`) shows 0 wrong and ≥ 99 % exact on dev. Run
  `umabot shadow dev-m4a --trainee "<card>"` → exit 0.
- [ ] **Step 6: Commit** `feat(m4.1): recreation chooser and Light Hello outings`, with the dev table.

### Task 15 [LIVE]: Qualifying career, golden check and the M4.1 report

**Files:**
- Create: `docs/milestones/r-m4.1-report.md`
- Modify: `docs/milestones/r-m4.1-live.md`, `docs/PROGRESS.md`, `.claude/skills/umabot-dev/SKILL.md` (the M4 commands
  `run --trainee`, `shadow`, and the career policy layout), `docs/incidents.md`

Setup as Task 13. Claude starts a new career with the same Kitasan Black setup (design Q3a; never Reroll Sparks or
other TP beyond the career's own; the borrowed card as close to deck 3 as offered, recorded).

- [ ] **Step 1 [LIVE]:** `umabot record golden-m4a --split golden --minutes 600` in the background. Never open this
  session for fixes.
- [ ] **Step 2 [LIVE]:** run `umabot watch -- run --live --trainee "<card>"` with `confirm_commits: false`. Claude only
  watches (screenshots). Pass:
  - the career runs from turn 1 to the Career Rank screen with **no input**;
  - exit 0;
  - `memory.final` holds the rating and rank;
  - no pause and no carat event.

  A pause fails the run: fix on dev data (never on golden-m4a), retire golden-m4a to dev, and repeat with a new
  career and golden session.
- [ ] **Step 3:** label golden-m4a by eye (before any bench), then
  `umabot bench-perception --split golden --session golden-m4a`. Pass for every M4.1 reader:
  - 0 wrong values;
  - ≥ 99 % exact per field (≥ 98 % for event titles);
  - refusals only;
  - p95 within its `latency_p95_ms`.

  A wrong value voids the career (ruling 7). Then golden-m4a retires to dev.
- [ ] **Step 4:** set `safety.dry_run: true` again. Gate (`milestone-gate` skill, M4.1 rows):
  - check → 0;
  - `pytest -m replay -q` PASS;
  - `pytest -m golden -q` PASS;
  - `/code-review` on the M4 diff and `/security-review` on the click and commit paths (new edges, `on_unknown`,
    `alarm_retry`, `complete_career`).

  Findings are fixed or deferred in the report.
- [ ] **Step 5: Write** `r-m4.1-report.md`:
  - what shipped;
  - the career: rating, rank, residual, minutes, decisions by layer, `event_defaults`, rests and failures taken;
  - the golden table;
  - the rulings of this plan (each: kept or changed);
  - gaps (alarm retry if never met, fault gate in M4.4–4.5);
  - the next step, M4.2.

  Tick M4.1 in `PROGRESS.md` and update the skill.
- [ ] **Step 6: Commit** `docs(m4.1): first full career and report`.

## After M4.1

What each later sub-milestone takes from this plan:

| Sub-milestone | Depends on |
|---|---|
| **M4.2** Lessons and songs | `GCFacts.songs`, `lessons`, `cadence`, `token_caps` (1); `CareerMemory` new fields + `MemoryStore` (3); `ScenarioPolicy` gains `pre_turn` (4); `CareerPolicy` dialog flows + `DecisionLog` (5); shadow for checking purchases offline (6); `Tap.index` for `pick_lesson_1..3` (7); `TurnFlow`'s pre-scan hook (9); `ConcertFlow`'s lesson step before `concert_start` and `career_complete_lessons` for GC-END-03 (12); conflict rows C-03, C-13 in `r-m4-conflicts.md` (1) |
| **M4.3** Training core and skills | `TurnDecider.train_terms` + `GCConfig.scorer` to extend with projection, bond, Light Hello and shadow prices (9); `EventChooser` + `events.yaml` overrides (10); `career_complete_skills` and `skill_confirm` (12); `RatingTables`, `TraineePlan.skills_buy/skip`, `aptitudes` (2); Light Hello row and `lh_unlocked` (14); C-01, C-12, C-17 rows |
| **M4.4** Races, restart, tier 2 | `GoalPlanner` and `RaceListRead.rows`/`fans` (11) for GC-RACE-02/03 in full and `extra_races` (2); `alarm_retry` (14, if met); `RunDb` events and `decisions` for the restart count and signals (3); `Edge` gains `restricted` and `Bot._do` its `RestartToken` check (new); the M3 fault gate over the new flows (7, 9–12, M3 Task 11) |
| **M4.5** Benchmark | the `decisions` table and `outcomes` view (3); `FinalResult`, `great_successes` and memory counters (12, 9); `shadow`/`redecide` on logged inputs (6); `r-m4.1-live.md` minutes per career (13) |

## Self-review

Spec coverage (design §9 rows M4.0 and M4.1, §4–§6):

| Requirement | Task |
|---|---|
| master.mdb tables → `data/` (songs, costs, caps, finale turns, fan milestones; cadence where present) | 1 |
| The list of fixture checks for §7.4 | 1 (`r-m4-conflicts.md`) |
| `ScenarioPolicy` protocol and plugin skeleton (layout of §4.2, config with units) | 4 |
| `CareerMemory`, `decisions` table, `outcomes` view | 3 |
| `CareerPolicy` dispatch, shadow mode; "a decision on every turn screen of a recorded session" | 5, 6 (step 5) |
| Flows Turn, TrainScan | 9 |
| Event (effects or top default), E1, E5 | 10 |
| Recreation (plain and Light Hello row), R12, summer merged button | 9 (plain, merged), 14 (chooser, LH) |
| Race (goal races, alarm clock), E2, R19 | 8, 11, 13–14 (alarm when met; ruling 4) |
| Concert (no lessons), R10 | 8 (R10a), 12 (R10b) |
| End (no skill buy), E3, E4 | 12 |
| R17 Connecting | 7 |
| Minimal scorer (gates + SST + failure gate) | 4, 9 |
| One live career turn 1 → Career complete with no input, rating read | 15 |
| Readers: dev data, labels, golden | 8, 10–12, 14 (dev); 15 (golden) |
| Carat guard on every new confirm | 7, 12, 14 (tests); Global Constraints |
| Unsure stops of §6.3 that apply to M4.1 (turn map, race name, unknown trainee, memory reconcile) | 4, 11, 5 |

Checked:
- Every name in a Consumes block is produced earlier. `Goal` comes from 8 and is used in 11; `TurnDecision` and
  `Layer` from 4/3 are used in 5, 9 and 10; `CareerReaders` fields are added in 10–12 and 14 with `not_built`
  defaults; `memory.last_state` from 9 is used in 10 and 12; `first_present` from 5 is used in 11 and 12;
  `CHOICE_EDGES` uses 7's ids.
- The `Policy` interface is unchanged. Pauses from the policy are `PauseRequested`, which the Bot already handles.
- `BotContext` only gains defaulted fields, so `HoldPolicy`, `GoPolicy`, `TourPolicy` and M3's tests stand.

Fixed during review:
- Fan goals and the active Infirmary were missing from M4.1 (rulings 1–2).
- Recovery's Escape on a lost-race screen (ruling 3).
- A Recreation chooser loop before R12 exists (ruling 6).
- The End flow stopping before the Sparks/Epithet screens (ruling 5).
- The scorer's `p_s` projection deferred to M4.3 (ruling 15).

The five Review Focus lines each have a test in their owning task. Proportion: the plan fixes names, files, values and
tests. Reader internals (regions, fonts, templates) are left to the builder per design §12.
