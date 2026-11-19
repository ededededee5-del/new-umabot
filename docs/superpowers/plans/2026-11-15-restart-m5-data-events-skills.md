# M5: Event Resolver, Sim-Valued Skills, Catalog Versioning Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Meet the M5 exit criteria: unknown-event rate < 2 % and skill buys valued by the race simulator, plus versioned master.mdb catalogs that report what a game update changed.

**Architecture:** The event panel reader learns "Branch N" groups (each branch's effects weighted by its chance) and stops failing a choice on a line that every choice shares. A report command measures the unknown-event rate from the run DB. uma-skill-tools runs as a separate Node process (ADR 0009) behind a Python wrapper with a SQLite cache; the skill shop adds a simulated length gain to each skill's rating value, falling back to rating only when the simulator can't answer. A catalog exporter writes dated JSON snapshots of master.mdb and diffs them.

**Tech Stack:** Python 3.12, pydantic, rapidfuzz, sqlite3, Node 26 + ts-node (uma-skill-tools, GPL-3.0), pytest.

**Spec:** [`docs/superpowers/specs/2026-11-12-restart-design.md`](../specs/2026-11-12-restart-design.md) (M5 row), `docs/adr/0009-race-simulator.md`, `docs/adr/0010-game-data.md`, `docs/MASTER_PROMPT.md` (M5 row).

## Global Constraints

- Never spend carats; nothing in this plan taps the game (no new input paths).
- master.mdb is opened read-only, from a copy.
- When the bot is unsure it stops and saves the frame; it never guesses. A skill VALUE the simulator can't give is not a perception doubt: it falls back to the rating value and logs why.
- uma-skill-tools runs only after its harm review is recorded with `python -I .claude/hooks/guard_uma_ref.py --record D/alpha123__uma-skill-tools --note "..."`; its npm dependencies install in its own folder, never the project `.venv`; `npm install --ignore-scripts`; the Google Sheets dependencies (`google-auth-library`, `google-spreadsheet`, used only by `tools/basinnhyou.ts`) are not installed and that file is not copied.
- Copied code carries a comment naming the source repo and file (CLAUDE.md).
- Run Python with `.venv/Scripts/python`; tests with `.venv/Scripts/python -m pytest`.
- Commits pass the pre-commit hooks (ruff, ruff format, mypy). Don't commit while a live run is going (the run script edits `config/umabot.yaml`).

## Review Focus

1. OCR reads "Branch 1" as "Branch l" / "Branch I" / "Branch1": still a branch header (test in Task 1).
2. A branch block cut off by the panel's bottom (only Branch 1 visible): the choice stays unparsed (test in Task 1).
3. Node missing, uma-skill-tools crashing or timing out, or printing no `mean:` line: `gain()` returns None, the shop values the skill by rating alone and logs it, no pause (test in Task 5).
4. A skill the simulator's `skill_data.json` doesn't know (Global-only id): None, not an exception (test in Task 5).
5. A shared line that differs by one OCR character between choices ("Stat gains based on race grade" vs "Stat gains based on race qrade") still counts as shared (rapidfuzz ratio >= 90) (test in Task 2).

---

### Task 1: "Branch N" groups in the event panel

**Files:**
- Modify: `umabot/core/state.py:165-170` (Effect)
- Modify: `umabot/perception/readers/event.py:84-108` (parse_effect), `:302-314` (_choice)
- Modify: `umabot/policy/events/chooser.py:155-156` (_value)
- Test: `tests/perception/test_event_reader.py`, `tests/policy/test_event_chooser.py`

**Interfaces:**
- Produces: `Effect.chance: float = 1.0` (0 < chance <= 1); `BRANCH_HEADER: re.Pattern` in `event.py` matching `^branch\s*[1-9lI|]$` (case-insensitive); `_choice` gives every effect after a branch header `chance = 1 / number of branch headers in that choice`.
- Chooser: `_value` = `sum(e.chance * self._effect(e, state) for e in effects)`.

- [ ] **Step 1: Write the failing tests**

```python
# tests/perception/test_event_reader.py
def test_branch_groups_share_their_chance() -> None:
    lines = [("Branch 1", 0.99), ("Energy -5", 0.99), ("Branch 2", 0.99), ("Energy -20", 0.99)]
    c = _choice(2, "Let's take this energy", lines, last_y=800)
    assert c.parsed
    assert [(e.key, e.amount, e.chance) for e in c.effects] == [("energy", -5, 0.5), ("energy", -20, 0.5)]

@pytest.mark.parametrize("header", ["Branch l", "Branch I", "Branch1"])
def test_branch_header_ocr_variants(header: str) -> None:
    c = _choice(1, "x", [(header, 0.99), ("Energy -5", 0.99)], last_y=800)
    assert c.parsed and c.effects[0].chance == 1.0  # a lone branch is certain

def test_a_branch_cut_by_the_panel_bottom_is_unparsed() -> None:
    c = _choice(2, "x", [("Branch 1", 0.99), ("Energy -5", 0.99)], last_y=930)  # TRUNCATED_BELOW is 922
    assert not c.parsed

# tests/policy/test_event_chooser.py
def test_branch_effects_count_by_their_chance() -> None:
    half = lambda n: Effect(kind="energy", key="energy", amount=n, chance=0.5)
    e = ev(choice(1, energy(-15)), choice(2, half(-5), half(-20)))
    assert chooser().choose(e, STATE).index == 2  # -12.5 beats -15
```

- [ ] **Step 2: Run them, expect FAIL** — `.venv/Scripts/python -m pytest tests/perception/test_event_reader.py tests/policy/test_event_chooser.py -k "branch" -q` → fails (`chance` unknown field / unparsed).
- [ ] **Step 3: Implement** the `chance` field, `BRANCH_HEADER`, the grouping in `_choice` (count the headers first, then assign), and the weighted `_value`. `effects_label` adds `@0.5` after an amount whose chance isn't 1.
- [ ] **Step 4: Run the event reader, chooser and replay tests, expect PASS** — `.venv/Scripts/python -m pytest tests/perception/test_event_reader.py tests/policy -q`.
- [ ] **Step 5: Commit** — `feat(events): Branch N groups weigh their effects by chance`.

### Task 2: Lines every choice shares don't block a choice

**Files:**
- Modify: `umabot/perception/readers/event.py` (`read_event` after the choices are built)
- Test: `tests/perception/test_event_reader.py`

**Interfaces:**
- Produces: `_unknown_lines(lines: list[tuple[str, float]]) -> tuple[str, ...]` (the cleaned texts `_choice` would not understand, noise and branch headers left out; `_choice` keeps returning `EventChoice`); `shared_unknown(unknown: Sequence[Sequence[str]]) -> set[int]` returns the indexes of the choices whose every unknown line has a match (rapidfuzz ratio >= `SHARED_MATCH = 90`) in every other choice; those choices become `parsed=True` if they have at least one effect. A "Randomly ..." / "... or ..." line is never shared-neutral (it stays unparsed).
- The fixture `tests/fixtures/readers/event/live-20261115-014749-victory.png` (copy of `runs/20261115-013307-8abfb63e/anomalies/014749-412-event_default.png`) reads as two parsed choices: 1 = energy -15; 2 = energy -5 @0.5, energy -20 @0.5.

- [ ] **Step 1: Write the failing tests** — `test_lines_every_choice_shares_are_neutral` (unknown `[["Stat gains based on race grade", "Chance to gain a random skill"], ["Stat gains based on race grade", "Chance to gain a random skill"]]` → `{0, 1}`), `test_an_ocr_slip_in_a_shared_line_still_matches` ("grade" vs "qrade" → both), `test_a_line_only_one_choice_has_stays_unknown` (→ `set()`), `test_victory_panel_reads_both_choices` (the fixture, real OCR, marked like the other live-fixture reader tests).
- [ ] **Step 2: Run, expect FAIL.**
- [ ] **Step 3: Implement `shared_unknown` and the second pass in `read_event`.**
- [ ] **Step 4: Run `tests/perception/test_event_reader.py` and `tests/policy`, expect PASS.** Remove the `M5-EVENT-VICTORY` override from `umabot/policy/scenarios/grand_concert/events.yaml` and its test only if `test_victory_panel_reads_both_choices` passes and picks choice 2 through the value layer.
- [ ] **Step 5: Commit** — `feat(events): lines every choice shares don't make a choice unreadable`.

### Task 3: Unknown-event rate report

**Files:**
- Create: `umabot/telemetry/event_report.py`
- Modify: `umabot/cli/main.py` (new command `event-report`)
- Test: `tests/telemetry/test_event_report.py`

**Interfaces:**
- Produces: `@dataclass(frozen=True) class EventStats: career_id: str; total: int; default: int; by_layer: dict[str, int]; defaults: tuple[str, ...]` (the `why` of each default decision, from `inputs_json`) and `property rate -> float` (`default / total`, 0.0 when total is 0); `event_stats(db: Path, career_id: str | None = None) -> list[EventStats]` reading `decisions` rows with `screen = 'event_choice'` (read-only URI `file:...?mode=ro`), one per career, newest first.
- CLI: `umabot event-report [--career ID]` prints `career  total  default  rate  (target < 2 %)` and the default reasons.

- [ ] **Step 1: Failing test** — build a temp DB with the `RunDb` schema, write 49 `value` + 1 `default` decisions for career `c1`; assert `rate == 0.02`, `by_layer == {"value": 49, "default": 1}`, and that `event_stats` on an empty DB returns `[]`.
- [ ] **Step 2: Run, expect FAIL.** **Step 3: Implement.** **Step 4: Run, expect PASS; run `umabot event-report` on `runs/umabot.sqlite` and paste the line for career 78ff236629ca into `docs/milestones/r-m5-report.md`.**
- [ ] **Step 5: Commit** — `feat(telemetry): event-report gives each career's unknown-event rate`.

### Task 4: uma-skill-tools: review, own copy, install

**Files:**
- Create: `tools/sim/uma-skill-tools/` (copy of `C:/Users/edede/uma_ref/D/alpha123__uma-skill-tools` without `.git`, `node_modules`, `tools/basinnhyou.ts`), `tools/sim/uma-skill-tools/UMABOT.md` (source repo and commit, what was left out and why, licence GPL-3.0-or-later)
- Modify: `.gitignore` (`tools/sim/uma-skill-tools/node_modules/`), `docs/adr/0009-race-simulator.md` (copy from uma_ref per the owner's 2026-11-14 decision, not a fresh fetch)

- [ ] **Step 1: Review** every `.ts` file and `package.json` / `package-lock.json` for network calls, file writes outside its folder, child processes, `eval`/`Function`, downloaded code, install scripts. Record: `python -I .claude/hooks/guard_uma_ref.py --record D/alpha123__uma-skill-tools --note "<commit>: TS race solver + CLI; network only in tools/basinnhyou.ts (Google Sheets), not copied; no install scripts"` (adjust the note to what was found; stop and report if anything else is harmful).
- [ ] **Step 2: Copy** and remove `google-auth-library`, `google-spreadsheet` from the copy's `package.json` dependencies.
- [ ] **Step 3: Install** — `cd tools/sim/uma-skill-tools && npm install --ignore-scripts` (Expected: no Google packages in `node_modules`).
- [ ] **Step 4: Smoke run** — `npx ts-node tools/gain.ts -c 10606 -s 200012 --nsamples 50 tools/senkou.json` (course and skill ids from `data/course_data.json` / `skill_data.json`; pick any valid pair) prints `mean:` with a number.
- [ ] **Step 5: Commit** — `chore(sim): own copy of uma-skill-tools (GPL-3.0) for skill valuation`.

### Task 5: Python wrapper with a SQLite cache

**Files:**
- Create: `umabot/sim/skill_gain.py`
- Test: `tests/sim/test_skill_gain.py`

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) class SimUma: speed: int; stamina: int; power: int; guts: int; wit: int; style: str; distance_apt: str; surface_apt: str; style_apt: str` with `def to_json() -> dict` in the uma-skill-tools format (`strategy` from `STRATEGY = {"Front": "Nige", "Pace": "Senkou", "Late": "Sasi", "End": "Oikomi"}`, `wisdom` = wit).
  - `def bucket(uma: SimUma, step: int = 100) -> SimUma` (stats rounded down to `step`: the cache key).
  - `class SkillGainSim(root: Path = ROOT/"tools/sim/uma-skill-tools", cache: Path = ROOT/"runs/skill_gain.sqlite", nsamples: int = 200, timeout_s: float = 20.0, runner: Callable[[list[str]], str] | None = None)`; `gain(course_id: int, uma: SimUma, skill_id: int) -> float | None` (mean バ身 gain; None on any failure, with the reason in `self.last_error`); `known(skill_id: int) -> bool` (id in the copy's `data/skill_data.json`).
  - Cache table `gains(course_id, uma_key TEXT, skill_id, nsamples, mean REAL, PRIMARY KEY(course_id, uma_key, skill_id, nsamples))`; failures are not cached.
- The runner gets the argv (`node`, the ts-node bin, `tools/gain.ts`, `-c`, course, `-s`, skill, `--nsamples`, n, `--seed`, `1`, the temp uma file) and returns stdout; the default runs `subprocess.run(..., timeout=timeout_s, cwd=root)`.

- [ ] **Step 1: Failing tests** with a fake runner: `mean:\t0.84` → 0.84 and a second call doesn't run it again (cache); runner raising `TimeoutExpired` → None and `last_error` says timeout; output without `mean:` → None; unknown skill id → None without running; `bucket` rounds 1234 → 1200. One test marked `sim` (skipped unless `tools/sim/uma-skill-tools/node_modules` exists) runs the real tool and asserts a float.
- [ ] **Step 2: Run, expect FAIL.** **Step 3: Implement.** **Step 4: Run, expect PASS.**
- [ ] **Step 5: Commit** — `feat(sim): SkillGainSim runs uma-skill-tools gain.ts with a SQLite cache`.

### Task 6: The skill shop adds the simulated gain

**Files:**
- Create: `config/sim_courses.yaml` (`(surface, distance) -> course_id`: one representative Global course each for Turf/Dirt × Sprint/Mile/Medium/Long, ids from the copy's `course_data.json`; comment naming each track)
- Modify: `umabot/policy/skills/pick.py` (`skill_value`, `plan_skills`), `umabot/policy/flows/skills.py:122-135` (`_plan`)
- Test: `tests/policy/test_skill_pick.py`, `tests/policy/test_skills_flow.py`

**Interfaces:**
- Consumes: `SkillGainSim.gain`, `SimUma`, `bucket` (Task 5); `TraineePlan.style/distance/surface/aptitudes`; `fx.store.memory.last_state` (stats).
- Produces: `GAIN_RATING = 60.0` (rating points per 1 バ身 mean gain; a starting weight, tuned in M6) in `pick.py`; `skill_value(..., gain: float | None = None)` adds `GAIN_RATING * max(gain, 0.0)` when not None; `plan_skills(..., gains: Mapping[str, float] | None = None)`; `skill_gains(offers: Sequence[Offer], plan: TraineePlan, state: TurnState | None, cat: Catalogue, sim: SkillGainSim, budget_s: float = 90.0) -> dict[str, float]` in `pick.py` (stops asking the simulator once `budget_s` is spent; skips negatives and skills not `known`). `SkillVisit` stores the gains; the planner decision's `inputs` gains `"gains"` and `"sim_errors"`.
- `CareerConfig.sim_skills: bool = True` (false = rating only).

- [ ] **Step 1: Failing tests** — `test_a_simulated_gain_adds_to_the_rating_value` (gain 1.0 → +60), `test_a_negative_gain_adds_nothing`, `test_no_gain_is_the_rating_value` (None → old value), `test_the_gain_can_change_the_pick` (two offers, equal rating and cost, gains 0.2 / 1.1 → the second), `test_skill_gains_stops_at_its_time_budget` (fake sim with a fake clock), flow test: the planner decision's inputs carry `gains`.
- [ ] **Step 2: Run, expect FAIL.** **Step 3: Implement.** **Step 4: Run `tests/policy -q`, expect PASS.**
- [ ] **Step 5: Commit** — `feat(skills): skill buys add the simulated length gain (GAIN_RATING 60 per バ身)`.

### Task 7: Versioned master.mdb catalogs and a diff

**Files:**
- Create: `tools/export_catalog.py`, `umabot/data/catalog.py`
- Test: `tests/data/test_catalog.py` (new folder: add `tests/data/__init__.py`)

**Interfaces:**
- Produces: `snapshot(mdb_copy: Path) -> dict[str, dict[str, str]]` (tables `skills`, `cards`, `trainees`, `races`, `events`: id → name, from the same queries `tools/export_roster.py` / `export_races.py` use plus `text_data` category for event titles); `diff(old, new) -> dict[str, dict[str, list[str]]]` (`added`, `removed`, `renamed` per table, each line `"<id> <name>"`); `tools/export_catalog.py` copies master.mdb to a temp file, opens it read-only, writes `data/catalog/<YYYY-MM-DD>-<sha256[:8]>/catalog.json` and, when an older snapshot exists, `diff.md` next to it, then prints the counts.

- [ ] **Step 1: Failing tests** on two small dicts: added / removed / renamed come out per table; an unchanged table is absent from the diff; `snapshot` on a tiny SQLite built in the test returns the expected ids.
- [ ] **Step 2: Run, expect FAIL.** **Step 3: Implement.** **Step 4: Run, expect PASS; run the tool once on the real game data.**
- [ ] **Step 5: Commit** — `feat(data): dated master.mdb catalogs with a diff on game updates`.

### Task 8: M5 gate

- [ ] Full suite (`.venv/Scripts/python -m pytest -q`) and `/milestone-gate` checks pass.
- [ ] A live Grand Concert career on the plugin with `sim_skills: true`; `umabot event-report` shows its unknown-event rate (target < 2 %); the skill shop's decisions show `gains`.
- [ ] Write `docs/milestones/r-m5-report.md` (rate, gains seen, timings, open gaps) and update `docs/PROGRESS.md`.
