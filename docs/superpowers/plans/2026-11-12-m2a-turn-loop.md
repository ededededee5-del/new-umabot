# Milestone 2a: turn loop — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The bot plays Grand Concert Career turns on its own: reads the turn and training screens, scores every action
in one currency, picks event choices from the Choices panel, and acts — live goal: Maruzensky's Junior year up to the
Make Debut race day, where it stops.

**Architecture:** Pure readers (`umabot/readers/`) turn a 1920×1080 reference frame into dataclasses or raise `Unsure`.
A pure brain (`umabot/brain/`) scores actions from those dataclasses with weights from `config/brain.toml`. A player
(`umabot/play/`) dispatches on the detected screen, waits for stable frames, and acts only through `Actor.tap` /
`Actor.confirm`. The existing `Runner` keeps its stop conditions and calls the player each step.

**Tech Stack:** Python 3.12, OpenCV, RapidOCR (existing `Ocr`), numpy, sqlite3, tomllib, difflib, pytest. No new
dependencies.

**Spec:** [`docs/superpowers/specs/2026-11-12-m2-design.md`](../specs/2026-11-12-m2-design.md) (M2a row of §7), parent `2026-11-12-umabot-design.md`
§5.4–5.6, §5.11. Sources: `docs/research/logic-survey/01-training.md` (§E1 AkiraVD, §E9 BlazeUma, §4 C1–C7, §5),
`03-grand-concert-ura.md` (§1.2, §4.3), `02-events-races-skills.md` (§1.1, §1.3).

## Global Constraints

- Never spend carats. Every commit click (train, rest, recreation, infirmary, event option, any OK/Confirm) goes through
  `Actor.confirm(frame, pt, label)`; navigation taps through `Actor.tap(pt, label)`. No other click path.
- Screen capture and OS input only. Never import, run or install anything from `C:\Users\edede\uma_ref`.
- Unsure → stop and save the frame. A number outside its range, an unread label or an unexpected screen raises
  `Unsure`; the runner logs it, saves the frame as `unsure`, and returns `"unsure"`. Never guess.
- Act only after the same screen on 2 consecutive frames (M2 design §6).
- `master.mdb` is opened read-only (`file:<copy>?mode=ro`), from a copy.
- Copied code carries `# Adapted from <owner/repo> <path> (<licence>)`. AkiraVD = MIT (copy allowed). BlazeUma = no
  licence (formulas and constants only, no code text). lhceist41 = GPL-3.0 (allowed, M2 design §2).
- Coordinates are in the 1920×1080 reference frame; the owner's full-screen `fs-*` fixtures are the truth. Every new
  template or box gets a row in `.claude/skills/umabot-dev/references/screen-map.md`.
- Dry run by default. Real clicks only with `run --live` and `dry_run = false`.
- Printed stat gains are valued as printed (fact C1 unsettled; no extra halving above 1200).
- Test command: `.venv/Scripts/python -B -m pytest -q -p no:cacheprovider` (Git Bash, repo root).

## Review Focus

1. **An OCR misread that passes the range check** (failure "0%" read as "6%", "+10" read as "+1", a blank gain box vs an
   unreadable one) — expected: a box with gain-coloured pixels that doesn't parse raises `Unsure`; only a box with no
   gain-coloured pixels reads 0. Tests in Task 4.
2. **Tapping the facility that is already selected trains it** — expected: the flow never taps the selected facility
   except for the one commit click, and verifies the banner after every select tap. Tests in Task 8.
3. **The screen changes between reading and clicking** (an event pops up after Back, an animation) — expected: the flow
   re-stabilises and checks the expected screen before every commit; a different screen raises `Unsure` with no
   commit. Tests in Task 8.
4. **The owner switches to dry run mid-turn in the app** — expected: the very next click is a dry click; nothing caches
   the live mouse. Test in Task 8.
5. **A dialog the bot didn't expect after a commit** (a Rest confirm, a Recreation partner list, any popup other than the
   in-Career Menu) — expected: stop and save the frame, never auto-close it. Test in Task 9.

---

### Task 1: Full-screen fixtures for the turn loop

**Files:**
- Create: `tests/fixtures/screens/training_preview/fs-train-<facility>-*.png` (one per facility, 5+ frames),
  `tests/fixtures/screens/career_turn/fs-*.png` (any new turn), `tests/fixtures/screens/event_choice/fs-*.png`,
  `tests/fixtures/screens/event_dialogue/fs-*.png` (whatever events come up)
- Modify: `tests/fixtures/README.md`, `.claude/skills/umabot-dev/references/screen-map.md`
- Test: `tests/screens/test_detect.py` (parametrised over the folders already; new frames are picked up)

**Interfaces:** Produces the frames and the eye-read values every reader test in Tasks 3, 4 and 7 asserts.

- [ ] **Step 1: Capture.** Game in 1920×1080 full-screen on the owner's Career (Junior Pre-Debut). With computer use
  (grant `umamusumeprettyderby.exe`), open Training, then click each **non-selected** facility once and run
  `python -m umabot capture train-<facility>` after each. Never click the facility that is already selected: that
  click trains (AkiraVD `core/execute.py:347` `select_training`). Then click Back. Capture both Skip states and both
  Quick states on the turn screen by tapping Skip/Quick (taps, no turn spent), and restore the owner's setting after.
- [ ] **Step 2: Record eye-read values.** For each new frame add a row to `tests/fixtures/README.md`: selected facility
  and level (banner, e.g. "Speed Lvl 1"), printed gains per stat and Skill Pts, failure %, performance gain (e.g.
  Da +11), number of support cards and each bond bar colour (blue / green / orange / max), any hint marker. Settle fact
  C3 here: write down the colour order seen. Note what Skip and Quick look like in each state.
- [ ] **Step 3: Run the detection tests.**
  Run: `.venv/Scripts/python -B -m pytest -q -p no:cacheprovider tests/screens`
  Expected: PASS (every `fs-train-*` frame detects as `TRAINING_PREVIEW`). A failure means a template needs a wider
  search box; fix it in `assets/templates/templates.toml` and re-run `scripts/check_margins.py` from the umabot-dev skill.
- [ ] **Step 4: Commit** `test: full-screen training and event fixtures for M2a`.

### Task 2: Game data from master.mdb

**Files:**
- Create: `umabot/gamedata.py`, `tools/export_game_data.py`, `data/game_data.json`
- Test: `tests/test_gamedata.py`

**Interfaces:**
- Produces: `copy_master(src: Path, cache_dir: Path) -> Path` (copies when size or mtime differ, returns the copy);
  `@dataclass(frozen=True) GameData(energy_costs: dict[str, dict[int, int]], concert_turns: tuple[int, ...],
  last_turn: int, base_caps: dict[str, int])` with `energy_cost(facility: str, level: int) -> int` (negative = energy
  spent, Wit positive); `load_game_data(path: Path = ROOT/"data"/"game_data.json") -> GameData`.
  Facility keys everywhere: `"speed", "stamina", "power", "guts", "wit"`.

- [ ] **Step 1: Find the tables.** Open a copy read-only and read the schemas of `single_mode_training_effect`
  (energy change is target_type 10, per AkiraVD `core/training_cost.py:55`), `single_mode_live_live_data` (concert
  turns), and the turn table that gives the Grand Concert's last turn. Find the Grand Concert scenario id. Write the
  queries in `tools/export_game_data.py` as `export(mdb: Path, out: Path) -> None`.
- [ ] **Step 2: Write the failing tests.**

```python
def test_exporter_reads_a_minimal_mdb(tmp_path):  # build a tiny sqlite with the real column names, 1 row per fact
    ...; export(db, out); data = json.loads(out.read_text())
    assert data["concert_turns"] == [24, 36, 48, 60, 72]

def test_committed_game_data():
    g = load_game_data()
    assert g.concert_turns == (24, 36, 48, 60, 72)
    assert g.energy_cost("wit", 1) == 5          # M2 design §4 fact 3
    assert g.energy_cost("speed", 1) == -19       # survey 01 §E1 Grand Concert row
    assert g.base_caps == {"speed": 1600, "stamina": 1300, "power": 1300, "guts": 1500, "wit": 1300}
    assert g.last_turn in (72, 78)

def test_copy_master_is_skipped_when_unchanged(tmp_path): ...  # second call doesn't rewrite (mtime of copy unchanged)
```

- [ ] **Step 3: Run, see them fail. Implement. Run `python tools/export_game_data.py` to write `data/game_data.json`.**
  If master.mdb disagrees with a survey value, master.mdb wins: change the test to the mdb value and record the ruling
  in the ledger. Record `last_turn` (fact C4) in `docs/research/2026-11-12-research.md`.
- [ ] **Step 4: Run the tests, expect PASS. Commit** `feat: game data export from master.mdb`.

### Task 3: Turn screen reader

**Files:**
- Create: `umabot/readers/__init__.py`, `umabot/readers/common.py`, `umabot/readers/turn.py`, `umabot/brain/__init__.py`,
  `umabot/brain/state.py`
- Test: `tests/readers/test_common.py`, `tests/readers/test_turn.py`

**Interfaces:**
- Produces (`umabot/brain/state.py`): `STATS = ("speed", "stamina", "power", "guts", "wit")`,
  `PERF = ("da", "pa", "vo", "vi", "co")`, `class Mood(IntEnum): AWFUL=1, BAD=2, NORMAL=3, GOOD=4, GREAT=5`,
  `@dataclass(frozen=True) TurnState(year: str, turn: int, date_text: str, goal_text: str, goal_turns_left: int | None,
  energy: int, mood: Mood, stats: dict[str, int], caps: dict[str, int], skill_pts: int, infirmary_active: bool,
  concert_in: int | None, performance: dict[str, int] | None)`. `year` is `"junior" | "classic" | "senior"`.
- Produces (`umabot/readers/common.py`): `class Unsure(Exception)` (message says what was unreadable);
  `bar_fraction(frame, box) -> float` (share of the bar's columns that are coloured, saturation-based, 0..1);
  `parse_mood(text: str) -> Mood | None` (fuzzy, difflib ratio ≥ 0.7); `parse_date(text: str) -> tuple[str, int | None]`
  (year and turn; turn = year_index·24 + (month−1)·2 + (1 if "Late") + 1; "Pre-Debut" → turn None);
  `require(value, what: str)` (returns value, raises `Unsure(what)` on None).
- Produces (`umabot/readers/turn.py`): `read_turn_state(frame, ocr) -> TurnState` (raises `Unsure`).

- [ ] **Step 1: Write the failing tests.** Values are read by eye off `career_turn/fs-20261112-195119-792.png`:

```python
def test_reads_full_screen_turn(ocr):
    s = read_turn_state(load("career_turn/fs-20261112-195119-792.png"), ocr)
    assert s.year == "junior" and s.turn == 8            # Pre-Debut: turn = next concert (24) - "Concert in 16"
    assert s.goal_text == "Run in Junior Make Debut" and s.goal_turns_left == 4
    assert s.stats == {"speed": 233, "stamina": 74, "power": 126, "guts": 132, "wit": 173}
    assert s.caps == {"speed": 1624, "stamina": 1300, "power": 1304, "guts": 1504, "wit": 1309}
    assert s.skill_pts == 191 and s.mood is Mood.GOOD and s.energy >= 95
    assert s.concert_in == 16 and s.performance == {"da": 10, "pa": 19, "vo": 23, "vi": 10, "co": 19}
    assert s.infirmary_active is False

def test_parse_date():
    assert parse_date("Classic Year Late Jun") == ("classic", 36)
    assert parse_date("Junior Year Pre-Debut") == ("junior", None)

def test_painted_over_stat_raises_unsure(ocr):   # Review Focus 1
    f = load(...).copy(); f[722:746, 310:362] = 255
    with pytest.raises(Unsure): read_turn_state(f, ocr)
```

  Also: `parse_mood` on each of the five words and on "G00D"; `bar_fraction` on a synthetic half-coloured bar ≈ 0.5.
- [ ] **Step 2: Run, see them fail.**
- [ ] **Step 3: Implement.** Boxes come from the fixture (stats row per screen-map: columns ~96 px apart starting at
  Speed 310, values y 722–746, caps y 746–762; Skill Pts 762,724,66,36; date 390,37,180,18; goal 450,76,310,26;
  goal turns 278,58,40,40; concert-in 283,128,30,24; mood 700,118,100,38; energy bar inner 440,124,240,26;
  performance values x 205–250, rows 25–55 px apart from y 300; infirmary button saturation at 290,915,110,70).
  Turn: from the date when it has a month; in Pre-Debut from `concert_turns` next concert − `concert_in`; when both
  exist they must agree, else `Unsure`. Ranges: stats 1–2000 and ≤ cap, caps 1000–2500, SP 0–9999, performance
  0–400, turns-left 0–24, concert-in 0–24. Read energy only on this screen (the training screen's bar shows a cost
  preview). Add the boxes to screen-map.md.
- [ ] **Step 4: Run, expect PASS. Commit** `feat: turn screen reader`.

### Task 4: Training screen reader

**Files:**
- Create: `umabot/readers/training.py`
- Modify: `umabot/brain/state.py`, `assets/templates/templates.toml` (+ cut templates if needed)
- Test: `tests/readers/test_training.py`

**Interfaces:**
- Consumes: `Unsure`, `require` (Task 3).
- Produces: `@dataclass(frozen=True) FacilityRead(facility: str, level: int, gains: dict[str, int], failure: int,
  bonds: tuple[str, ...], hints: int, performance_gain: dict[str, int])` in `state.py` (`gains` keys = STATS + `"sp"`,
  missing stat = 0; bond colours `"blue" | "green" | "orange" | "max"`);
  `FACILITY_PTS: dict[str, tuple[int, int]]` (click points inside both the raised and the lowered button, start from
  y 900 and confirm with check_margins); `read_selected(frame, ocr) -> tuple[str, int]` (banner "Speed Lvl 1");
  `read_facility(frame, ocr, selected: str) -> FacilityRead`.

- [ ] **Step 1: Write the failing tests.**

```python
def test_speed_selected(ocr):
    f = load("training_preview/fs-20261112-195143-760.png")
    assert read_selected(f, ocr) == ("speed", 1)
    r = read_facility(f, ocr, "speed")
    assert r.gains == {"speed": 10, "stamina": 0, "power": 4, "guts": 0, "wit": 0, "sp": 5}
    assert r.failure == 0 and r.performance_gain == {"da": 11}
    assert len(r.bonds) == 1

@pytest.mark.parametrize("name,expected", FS_TRAIN_ROWS)   # the rows recorded in Task 1, one per fs-train-* frame
def test_each_facility(ocr, name, expected): ...

def test_unreadable_gain_raises_unsure(ocr):   # Review Focus 1: orange pixels present, digits destroyed
    f = load(...).copy(); f[676:700, 300:345] = f[690, 296]   # fill with the "+" glyph's orange
    with pytest.raises(Unsure): read_facility(f, ocr, "speed")

def test_blank_gain_box_is_zero(ocr): ...      # stamina column on the speed frame reads 0, not Unsure
```

- [ ] **Step 2: Run, see them fail.**
- [ ] **Step 3: Implement.** Gains: one box per stat column above the stats row (y ≈ 672–702); a box with no
  gain-orange pixels → 0; otherwise parse `\+(\d+)`, range 1–100, else `Unsure`. Failure: the "Failure N%" bubble sits
  above the selected facility (x centre from `FACILITY_PTS`, y ≈ 770–812); range 0–99. Performance gain: the "+N" next
  to the performance panel row (Grand Concert only; range 1–60). Bonds: the support-card column (x ≈ 855–930, from
  y ≈ 160 down, pitch measured on the Task 1 frames); colour = dominant hue of the bar's filled part. Hints: count a
  hint marker only if Task 1 captured one (cut `hint_marker`); otherwise `hints = 0` and a comment saying hints are
  read from milestone 2b on. Banner: OCR `Speed Lvl 1`, fuzzy facility name, level 1–5, else `Unsure`.
- [ ] **Step 4: Run, expect PASS. Commit** `feat: training screen reader`.

### Task 5: Brain config and value model

**Files:**
- Create: `config/brain.toml`, `umabot/brain/config.py`, `umabot/brain/values.py`
- Test: `tests/brain/test_values.py`, `tests/brain/test_config.py`

**Interfaces:**
- Produces: `@dataclass(frozen=True) BrainConfig` and `load_brain_config(path: Path = ROOT/"config"/"brain.toml") ->
  BrainConfig` (missing file → defaults; unknown key → `ValueError`, like `umabot/config.py`). Defaults (each line
  commented with its source in brain.toml):
  `stat_weights = {speed 1.25, stamina 1.0, power 1.0, guts 0.6, wit 0.5}` (BlazeUma), `headroom_full = 50.0`,
  `headroom_floor = 0.35` (AkiraVD), `target_met_factor = 0.15` (BlazeUma), `energy_marginal_empty = 2.0`,
  `energy_marginal_full = 0.25` (AkiraVD 0.08→0.01 ÷ 0.04 per stat point), `skill_point_value = 0.35`,
  `hint_value = 4.0` (BlazeUma), `bond_value = {blue 3.0, green 3.0, orange 1.0, max 0.0}`,
  `junior_bond_multiplier = 1.5`, `max_failure = 20`, `ev_gate_from = 10`, `ev_gate_ratio = 2.0` (steve1316),
  `never_rest_energy = 75`, `min_mood = "NORMAL"` (AkiraVD), `mood_turns_cap = 10`,
  `rest_outcomes = [[0.25, 70], [0.625, 50], [0.125, 30]]` (BlazeUma, Night Owl ignored),
  `gc_points_rate = 0.04`, `gc_ceiling = 0.6`, `gc_proximity = {4 = 1.25, 2 = 1.5}` (lhceist41 `Training.kt:1227`).
- Produces (`values.py`, pure): `headroom(room: float, cfg) -> float`;
  `stat_value(stat, current, gain, cap, target, cfg) -> float` (sum over each gained point x: 0 at or above cap, else
  `stat_weights[stat] · headroom(cap − x) · (1 if x < target else target_met_factor)`);
  `energy_value(e: float, cfg) -> float` (∫₀^min(e,100) of a marginal falling linearly from empty to full:
  `empty·e − (empty − full)·e²/200`); `mood_value(mood: Mood, turns_left: int, cfg) -> float` (each step up from level
  l is worth `min(turns_left, mood_turns_cap)`, doubled for l ≤ 2); `failure_loss(mood, turns_left, cfg) -> float`
  (`5·mean(stat_weights) + (mood_value(mood) − mood_value(mood − 1)) + 4`, BlazeUma; 0 mood term at AWFUL).

- [ ] **Step 1: Write the failing tests.**

```python
def test_stat_value_far_from_cap(): assert stat_value("speed", 100, 10, 1600, 1600, CFG) == pytest.approx(12.5)
def test_stat_value_at_cap(): assert stat_value("wit", 1300, 10, 1300, 1300, CFG) == 0
def test_stat_value_past_target(): assert stat_value("power", 900, 10, 1300, 800, CFG) == pytest.approx(1.5)
def test_headroom_near_cap(): assert headroom(25, CFG) == pytest.approx(0.675)
def test_energy_value(): assert energy_value(100, CFG) == pytest.approx(112.5) and energy_value(0, CFG) == 0
def test_energy_is_concave(): assert energy_value(30, CFG) - energy_value(10, CFG) > energy_value(90, CFG) - energy_value(70, CFG)
def test_mood_steps():
    assert mood_value(Mood.GOOD, 72, CFG) - mood_value(Mood.NORMAL, 72, CFG) == 10
    assert mood_value(Mood.NORMAL, 72, CFG) - mood_value(Mood.BAD, 72, CFG) == 20
    assert mood_value(Mood.GOOD, 3, CFG) - mood_value(Mood.NORMAL, 3, CFG) == 3
def test_unknown_key_rejected(tmp_path): ...
```

- [ ] **Step 2: Run, see them fail. Step 3: Implement. Step 4: Run, expect PASS. Commit** `feat: brain config and value model`.

### Task 6: Turn scorer

**Files:**
- Create: `umabot/brain/scorer.py`
- Test: `tests/brain/test_scorer.py`

**Interfaces:**
- Consumes: `TurnState`, `FacilityRead`, `GameData`, `BrainConfig`, `values.*`.
- Produces: `@dataclass Option(action: str, target: str | None, score: float, terms: dict[str, float], allowed: bool,
  reason: str)`; `@dataclass Decision(action: str, target: str | None, rule: str | None, options: list[Option])`;
  `score_training(state, fac, targets, game, cfg) -> Option`; `score_rest(state, game, cfg) -> Option`;
  `score_recreation(state, game, cfg) -> Option`; `decide(state, facilities: dict[str, FacilityRead],
  targets: dict[str, int], game: GameData, cfg: BrainConfig) -> Decision`. Actions: `"train" | "rest" | "recreation" |
  "infirmary"`. `targets` missing a stat → that stat's cap (Claude's call: the Maruzensky profile has no targets yet,
  so weights and caps decide until the owner fills them).

- [ ] **Step 1: Write the failing tests** (states built with a small factory; turns_left = `game.last_turn − turn`):

```python
def test_bigger_safe_gain_wins(): assert decide(state(), {"speed": fac(speed=20), "wit": fac("wit", wit=8)}, ...).target == "speed"
def test_failure_ceiling_excludes(): ...   # speed +40 at 25% failure loses to wit +8 at 0%; option.reason == "failure ceiling"
def test_ev_gate(): ...                    # 15% failure with total stat gain 20 (< 2×15) → not allowed, reason "EV gate"
def test_low_energy_rests(): ...           # energy 15, every training 18–30% failure → action "rest"
def test_infirmary_rule(): ...             # infirmary_active → action "infirmary", rule "condition"
def test_mood_floor(): ...                 # mood BAD → action "recreation", rule "mood floor"
def test_no_rest_above_75(): ...           # energy 90 → rest option allowed False
def test_gc_term_prefers_short_type():     # equal facilities; one gives da +11 with da far from the 200 cap, concert_in 2
    d = decide(...); assert d.target == "speed"
    assert next(o for o in d.options if o.target == "speed").terms["scenario"] > 0
def test_gc_term_zero_at_point_cap(): ...  # da already 200 → scenario 0
def test_terms_present(): ...              # every train option has stats, sp, bond, hint, scenario, energy, failure
```

- [ ] **Step 2: Run, see them fail.**
- [ ] **Step 3: Implement.** Training (M2 design §3 formula):
  `score = (1−p)·(stats + sp + bond + hint + scenario) − p·failure_loss + energy`, with p = failure/100;
  stats = Σ `stat_value`; sp = gains["sp"]·skill_point_value; bond = Σ bond_value[c] (×junior_bond_multiplier in
  Junior); hint = hints·hint_value; energy = `energy_value(clamp(e + cost)) − energy_value(e)` with
  cost = `game.energy_cost(fac, level)`; scenario (Grand Concert only, `state.performance` not None) =
  `stats · min(gc_ceiling, gc_points_rate · eff · proximity)`, eff = Σ min(gain_t, point_cap − current_t),
  point_cap = 200 + 50·(concerts passed), proximity from `gc_proximity` by `concert_in`. Gates: failure > max_failure;
  failure > ev_gate_from and Σ stat gains < ev_gate_ratio·failure; e + cost < 0. Rest = Σ prob·Δenergy_value,
  not allowed above never_rest_energy. Recreation = mood_value(mood+1) − mood_value(mood), not allowed at GREAT.
  Rules before the argmax: infirmary_active → infirmary; mood < min_mood → recreation. If no option is allowed → rest.
  Adapted from BlazeUma `TurnAdvisor.cs:78–82` and AkiraVD `logic.py` (formulas only for BlazeUma; source comments).
- [ ] **Step 4: Run, expect PASS. Commit** `feat: turn scorer`.

### Task 7: Event choices

**Files:**
- Create: `umabot/readers/choices.py`, `umabot/brain/events.py`, `data/events.json` (`{}`), `README.md`
- Modify: `config/brain.toml`, `umabot/brain/config.py` (event weights), `assets/templates/templates.toml`
- Test: `tests/readers/test_choices.py`, `tests/brain/test_events.py`

**Interfaces:**
- Produces: `@dataclass(frozen=True) ChoiceOption(title: str, lines: tuple[str, ...])`;
  `read_choices(frame, ocr) -> list[ChoiceOption]` (raises `Unsure` when the panel's "Choices" title isn't there or
  no option is read); `read_event_title(frame, ocr) -> str`; `locate_choice_rows(frame) -> list[tuple[int, int]]`
  (click points of the option rows in the game view, top to bottom);
  `@dataclass(frozen=True) Effect(kind: str, key: str, amount: float, branch: int | None, random: bool)`;
  `parse_effects(lines) -> tuple[list[Effect], list[str]]` (effects, unparsed lines);
  `score_option(effects, state: TurnState, targets, game, cfg) -> float`;
  `choose_event(title, options, state, targets, game, cfg, overrides: dict) -> tuple[int, list[float], str]`
  (index, scores, reason `"override" | "panel" | "first option"`).
- New BrainConfig keys: `event_bond_point = 0.6` (3 per +5), `event_conditions` = AkiraVD `GOOD_CONDITIONS` /
  `BAD_CONDITIONS` tables (`event_outcomes.py:31–39`) as written, `event_random_factor = 0.5`, `cure_value = 25.0`,
  `override_ratio = 0.8`.

- [ ] **Step 1: Write the failing tests.**

```python
def test_reads_two_options(ocr):
    f = load("event_choice/20261112-163305-696.png")
    opts = read_choices(f, ocr)
    assert [o.title for o in opts] == ["Some good quality shoes would work.", "A training guide would be good."]
    assert opts[0].lines == ("Friendship with Kitasan Black +5", "Speed +5", "Power +10")
    assert opts[1].lines == ("Friendship with Kitasan Black +5", "Become Practice Perfect")
    assert read_event_title(f, ocr) == "Ah, Home Sweet Home"

def test_rows_located(): rows = locate_choice_rows(load(...)); assert len(rows) == 2 and near(rows[0], (553, 642)) and near(rows[1], (553, 753))
def test_practice_perfect_wins(): assert choose_event(...)[0] == 1 and choose_event(...)[2] == "panel"
def test_branches_are_averaged(): ...       # "Branch 1" Speed +10 / "Branch 2" Speed -10 → 0 stat value
def test_ocr_cleanups(): ...                # "Power - 10" → -10; "Random 2 attributels) -10"; "hint Ivl +1"
def test_unparsed_line_reported(): ...      # unknown line → in the unparsed list, scores 0
def test_override_wins(): ...               # overrides {"Ah, Home Sweet Home": 1}, title "Ah Home Sweet Home" → index 0, "override"
def test_all_unparsed_takes_first(): ...
```

- [ ] **Step 2: Run, see them fail.**
- [ ] **Step 3: Implement.** Panel: options are the green title bars in 1060,290,580,640; each option's effects are
  the white box below its bar; OCR each box multiline and split into lines. Cut `choices_title` from the fixture.
  Rows: white rounded boxes in the game view (x 270–835, y 450–960), found from the brightness profile; a row count
  different from the panel's option count → `Unsure`. Parser: adapt AkiraVD `core/event_effects.py` (whole file) and
  `core/event_outcomes.py::score_outcome` (MIT; source comment), replacing its constant weights with our value model:
  stats via `stat_value`, energy and mood via value deltas, bond via `event_bond_point`, SP and hints via config,
  conditions via `event_conditions`. Overrides: difflib ratio ≥ `override_ratio` on the title. Create `README.md`
  with the project's one-paragraph description and the licence note from M2 design §2.
- [ ] **Step 4: Run, expect PASS. Commit** `feat: event choices from the Choices panel`.

### Task 8: Turn flow

**Files:**
- Create: `umabot/play/__init__.py`, `umabot/play/flow.py`, `umabot/play/runlog.py`
- Modify: `umabot/platform/input.py` (`live` property), `assets/templates/templates.toml` (`back_button` if needed)
- Test: `tests/play/test_flow.py`, `tests/play/test_runlog.py`

**Interfaces:**
- Consumes: readers (Tasks 3, 4), `decide` (Task 6), `Actor`, `GameData`, `BrainConfig`.
- Produces: `live` property on `Mouse` (True), `DryRunMouse` (False), `SwitchableMouse` (current routing);
  `RunLog(dir: Path)` with `turn(record: dict) -> None` and `event(record: dict) -> None` (one JSON line each to
  `turns.jsonl` / `events.jsonl`; enums written by name, dataclasses via `asdict`);
  `class Screens(Protocol): def stable(self, expect: ScreenId | None = None, timeout: float = 10.0) -> tuple[ScreenId,
  np.ndarray]` (raises `Unsure` on timeout or when a different stable screen appears; real one in Task 9);
  `TurnFlow(screens, actor, ocr, game, cfg, targets, runlog, log)` with `play_turn(frame) -> Decision`.
  Points: `TRAINING_BTN = (555, 840)`, `REST_BTN = (350, 840)`, `INFIRMARY_BTN = (345, 960)`,
  `RECREATION_BTN = (483, 960)`, `BACK_BTN = (222, 1038)` — confirm each on the fs fixtures with check_margins.

- [ ] **Step 1: Write the failing tests** with a scripted fake `Screens` (returns queued `(ScreenId, frame)`), a fake
  OCR-free reader layer (monkeypatched `read_turn_state` / `read_selected` / `read_facility`), and a recording mouse:

```python
def test_scans_all_five_without_tapping_the_selected_one():   # Review Focus 2
    taps = run_flow(selected="power", decision=("train", "power"))
    assert [t for t in taps if t.label.startswith("select")] == [select(f) for f in ("speed", "stamina", "guts", "wit")]
def test_training_commit_is_one_confirm_on_the_target(): ...  # last click: confirm at FACILITY_PTS["wit"], label "train wit"
def test_banner_mismatch_after_select_stops(): ...            # read_selected says "speed" after tapping "guts" → Unsure, no confirm
def test_rest_goes_back_then_confirms(): ...                  # taps BACK_BTN, waits for CAREER_TURN, confirm at REST_BTN
def test_unexpected_screen_before_commit_stops(): ...         # Review Focus 3: EVENT_CHOICE where CAREER_TURN expected → Unsure, no confirm
def test_dry_switch_mid_turn(): ...                           # Review Focus 4: SwitchableMouse.set_live(False) after the scan → commit lands on the dry mouse
def test_dry_run_reads_and_logs_only(): ...                   # actor.mouse.live False → reads turn state, logs "dry: would open Training", no wait
def test_turn_is_logged(): ...                                # runlog gets state, every option's terms, the choice
```

- [ ] **Step 2: Run, see them fail.**
- [ ] **Step 3: Implement.** `play_turn`: read turn state → (dry: log and return) → tap Training →
  `stable(TRAINING_PREVIEW)` → `read_selected` → for each facility in STATS order: if it isn't the selected one, tap it,
  `stable(TRAINING_PREVIEW)`, check `read_selected` (mismatch → `Unsure`), read it → `decide` → log → act. Train: if the
  target isn't selected, select and verify it, then `stable(TRAINING_PREVIEW)` and `actor.confirm(frame,
  FACILITY_PTS[target], f"train {target}")`. Rest / recreation / infirmary: tap Back, `stable(CAREER_TURN)`,
  `actor.confirm(frame, <button>, action)`. Always read `actor.mouse.live` at the moment it's needed.
- [ ] **Step 4: Run, expect PASS. Commit** `feat: turn flow`.

### Task 9: Player loop, events, popups, Skip/Quick, CLI and app

**Files:**
- Create: `umabot/play/player.py`
- Modify: `umabot/runner.py`, `umabot/__main__.py`, `umabot/app/window.py`, `umabot/app/web/index.html`,
  `umabot/app/web/app.js`, `assets/templates/templates.toml` (`menu_title`, `quick_on` or what Task 1 found)
- Test: `tests/play/test_player.py`, `tests/test_runner.py`, `tests/app/test_window_layout.py`

**Interfaces:**
- Consumes: `TurnFlow`, `read_choices`, `locate_choice_rows`, `choose_event`, `RunLog`, `Unsure`.
- Produces: `Player(capturer, lib, ocr, actor, game, cfg, targets, runlog, overrides, log,
  clock=time.monotonic, sleep=time.sleep)` with a `flow: TurnFlow` attribute set right after construction (the flow
  takes the player as its `Screens`), implementing `Screens.stable` (capture until the same `ScreenId` and a
  thumbnail difference ≤ 1.0 on 2 consecutive frames, 0.3 s apart) and `handle(screen: ScreenId, frame) -> str`
  (returns what it did); `Runner(..., player: Player | None = None)`; `run --play` CLI flag;
  the app's Start runs with a player (`_make_runner` builds it), button text "Start".

- [ ] **Step 1: Write the failing tests.**

```python
def test_acts_only_on_second_identical_frame(): ...        # first CAREER_TURN step → "waiting"; second → flow.play_turn called
def test_event_choice_confirms_the_chosen_row(): ...       # choose_event → 1 → actor.confirm(frame, rows[1], "event option 2")
def test_event_dialogue_taps_to_advance(): ...             # actor.tap(DIALOGUE_PT, "advance") — never confirm
def test_menu_popup_is_closed(): ...                       # POPUP with menu_title → tap close_button centre
def test_other_popup_stops(): ...                          # Review Focus 5: POPUP without menu_title → Unsure("unexpected dialog")
def test_carat_dialog_never_clicked(): ...                 # CARAT_DIALOG → Unsure, mouse has no clicks
def test_out_of_scope_screens_stop(): ...                  # HOME, SKILL_LIST, LESSONS, CONTINUE_CAREER → Unsure("not handled in M2a")
def test_skip_turned_on(): ...                             # Skip label reads "Off" → one tap on SKIP_PT, then re-read
def test_runner_stops_on_unsure(): ...                     # tests/test_runner.py: player raises Unsure → saves "unsure" frame, returns "unsure"
```

- [ ] **Step 2: Run, see them fail.**
- [ ] **Step 3: Implement.** `handle`: CAREER_TURN → Skip/Quick check (taps, using what Task 1 recorded), then
  `flow.play_turn`; TRAINING_PREVIEW outside a flow → tap Back; EVENT_CHOICE → read title, options and rows, choose,
  log to `events.jsonl`, `actor.confirm` on the row (dry: log only); EVENT_DIALOGUE → tap the dialogue box; POPUP →
  close only the in-Career Menu, else `Unsure`; CARAT_DIALOG and out-of-scope screens → `Unsure`; UNKNOWN → wait (the
  runner's `unknown_seconds` still applies). Runner: when `player` is set, call `player.handle` after each `step`;
  catch `Unsure` → log `unsure: <what>`, save the frame as `unsure`, return `"unsure"`. CLI: `run --play` builds the
  player (RunLog dir `runs/<YYYYMMDD-HHMMSS>/`, gitignored). App: `_make_runner` builds the player; the Start button
  label becomes "Start" (update the id check in `tests/app/test_web_assets.py` if it names the text).
- [ ] **Step 4: Run the full suite, expect PASS. Commit** `feat: player loop for career turns and events`.

### Task 10: Live verification

**Files:**
- Create: `docs/milestones/m2a-verification.md`
- Modify: `.claude/skills/umabot-dev/references/screen-map.md`, `CHANGELOG.md` (0.2.0), `tests/fixtures/README.md`

- [ ] **Step 1: Dry play.** `python -m umabot run --play --dry-run` on the owner's Career. With computer use, open
  Training and select facilities (never the selected one); compare every logged read with the screen by eye.
  Any misread → fix with a test (systematic-debugging), then repeat.
- [ ] **Step 2: Live play — only after the owner's go-ahead in chat.** Set `dry_run = false`,
  `python -m umabot run --play --live`, watch with F8/F9 ready. Expected: it plays each Junior turn and every event,
  and stops at the Make Debut race day (an unhandled screen) with the frame saved. Afterwards set `dry_run = true`.
  A stop anywhere else: save the frame as a fixture, add the handler or reader fix with a test, resume.
- [ ] **Step 3: Record.** `m2a-verification.md`: turns played, each decision and its top two scores (from
  `turns.jsonl`), every stop and why, facts settled (C3 colours, energy costs, Skip/Quick behaviour), what wasn't
  exercised. Changelog 0.2.0 entry. Commit `docs: M2a live verification`.
