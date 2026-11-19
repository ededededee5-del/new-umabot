# Restart M2: perception v1 — implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The bot identifies every screen of a Grand Concert career and reads the turn and training screens, meeting
the prompt's accuracy targets on a held-out golden set of real frames, with a data pipeline that keeps growing that set.

**Architecture:** A frame dataset (lossless WebP + JSON-lines labels, outside git) fed by a recorder that saves frames
whenever the screen changes, pre-labelled by the current perception. Screens are identified by ordered anchor rules
with a confidence (ADR 0006). Readers return typed values with confidence or raise `Unsure`; numbers come from a
digit-glyph matcher cut from our own frames, with RapidOCR as cross-check (ADR 0007). Labels are verified by eye on
contact/crop sheets. A bench command measures accuracy and latency per split; a `golden` test gates the targets.
Claude collects the data by playing the owner's career through computer use (owner's answer, 2026-11-12).

**Tech Stack:** Python 3.12, OpenCV, numpy, RapidOCR, pydantic v2, typer, pytest; computer use for data sessions.

**Spec:** [`docs/superpowers/specs/2026-11-12-restart-design.md`](../specs/2026-11-12-restart-design.md) (§2 perception targets and latency, §5 row M2),
`docs/adr/0006-perception.md`, `0007-ocr-and-runtime.md`, `0002-never-spend-carats.md`; master prompt §6, §14. Reader
details carry over from the first build's `docs/superpowers/plans/2026-11-12-m2a-turn-loop.md` Tasks 3–4 (on `master`).
M1 code on `restart`: `umabot/device`, `perception/match`, `perception/ocr`, `navigation`.

## Global Constraints

- All M1 constraints hold (Steam only, never spend carats, one click path, no code from `uma_ref`, normalised coords,
  pydantic frozen types, YAML config with units, `tools/check.py` green after every task).
- Targets (design §2), measured on the golden split only: screen identification ≥ 99.5 %; exact match ≥ 99 % on each
  of stats, caps, skill points, failure %, turn; training-screen reader (gains, failure, bonds) ≥ 99 % per field.
- Latency (design §2: ≤ 1.5 s per turn decision excluding animations): `classify` p95 ≤ 50 ms; turn-screen read p95
  ≤ 300 ms; one training-facility read p95 ≤ 200 ms, on the target laptop.
- Unsure, never guess: a reader returns a value with `confidence` ≥ its field threshold, or raises `Unsure` naming the
  field. A wrong number is worse than no number.
- Golden frames never feed development: sessions are tagged `dev` or `golden` when recorded; templates, glyphs and
  thresholds are built from `dev` sessions only.
- Datasets live in `datasets/` (git-ignored); only small fixtures go in `tests/fixtures/`.
- Data sessions (Claude drives via computer use): the same carat rule as the bot. Never tap anything on a screen that
  shows a carat cost; cancel it. Spending TP, alarm clocks and items is allowed. Taps go through the game in front,
  1920×1080 full-screen.

## Review Focus

1. **Two screens that share anchors** (an event's dialogue vs its choices; the turn screen dimmed under a popup) —
   expected: the more specific screen wins, and an overlay frame never classifies as the screen behind it. Test in Task 2.
2. **Transition frames** (fades, half-drawn animations, "Now Loading") — expected: `UNKNOWN`/`LOADING` or low
   confidence, never a confident wrong screen. The golden set includes them, labelled `transition`. Tests in Tasks 2 and 9.
3. **A plausible but wrong digit** (233 read as 238, 1,300 read as 1,800) — expected: the glyph matcher's margin or the
   OCR cross-check disagrees and the field is `Unsure`. Test in Task 6.
4. **Four-digit stats, two-digit gains, 0 % and 99 % failure, empty gain columns** — expected: each read exactly; an
   empty column reads 0, a garbled one is `Unsure`. Tests in Tasks 7 and 8.
5. **Golden frames leaking into development** — expected: `Dataset.frames(split="dev")` never returns a golden frame,
   and building glyphs or templates from a golden frame raises. Test in Task 1.

---

### Task 1: Frame dataset

**Files:**
- Create: `umabot/perception/dataset.py`
- Modify: `.gitignore` (`datasets/`)
- Test: `tests/perception/test_dataset.py`

**Interfaces:**
- Produces: `FrameRecord` (frozen pydantic): `id: str` (sha1-12 of the pixels), `session: str`, `split: Literal["dev",
  "golden"]`, `t: float`, `screen: str | None` (label), `screen_pred: str | None`, `confidence: float | None`,
  `fields: dict[str, int | str | None]` (labels), `pred: dict[str, int | str | None]`, `verified: bool`,
  `queue: bool` (needs a look); `Dataset(root: Path)` with `add(img: np.ndarray, session: str, split: str, t: float,
  screen_pred: str | None = None, confidence: float | None = None, pred: dict | None = None) -> FrameRecord | None`
  (None when the same pixels are already stored), `image(id: str) -> np.ndarray`, `frames(split: str | None = None,
  screen: str | None = None, session: str | None = None) -> list[FrameRecord]`, `label(id: str, screen: str | None =
  None, fields: dict | None = None, verified: bool = True) -> FrameRecord`, `sessions() -> dict[str, str]`
  (name → split). Storage: `<root>/<session>/<id>.webp` (lossless) + `<root>/<session>/labels.jsonl` (last line per
  id wins) + `<root>/sessions.json` (split per session, fixed at creation).

- [ ] **Step 1: Failing tests:** `test_round_trip_is_lossless`; `test_same_pixels_stored_once`;
  `test_label_overrides_prediction`; `test_frames_filter_by_split_screen_session`;
  `test_session_split_is_fixed` (adding to an existing `dev` session with `split="golden"` raises `ValueError`);
  `test_dev_never_returns_golden` (Review Focus 5).
- [ ] **Step 2: Run, see them fail. Step 3: Implement** (`cv2.imwrite(..., [cv2.IMWRITE_WEBP_QUALITY, 101])` is
  lossless; checked 2026-11-12). **Step 4: check → 0. Commit** `feat(m2): frame dataset`.

### Task 2: Screen classifier v1

**Files:**
- Create: `umabot/perception/classify/screens.py`, `config/screens.yaml`
- Test: `tests/perception/test_screens.py`

**Interfaces:**
- Consumes: `TemplateLibrary` (M1), `Frame`.
- Produces: `class Screen(StrEnum)` with the first build's 11 screens (`home, career_turn, training_preview,
  event_dialogue, event_choice, skill_list, lessons, race_list, popup, carat_dialog, continue_career`) plus `title,
  loading, transition, unknown` (more are added in Task 5); `ScreenRule(screen, need: tuple[str, ...], forbid:
  tuple[str, ...])` loaded from `config/screens.yaml` in priority order (`carat_dialog` first, always);
  `ScreenGuess(screen: Screen, confidence: float, scores: dict[str, float])`; `classify(frame: Frame, lib,
  rules) -> ScreenGuess`. Confidence = the lowest needed anchor's `(score − threshold) / (1 − threshold)`; when a
  later rule whose anchors are all present is not excluded by `forbid`, confidence is halved and `scores` records it.

- [ ] **Step 1: Failing tests:** every first-build fixture folder classifies as its folder name (ported from
  `tests/screens/test_detect.py`); `test_painted_anchor_is_unknown`; `test_popup_over_turn_is_popup` (Review Focus 1:
  paste `close_button` region onto a turn frame darkened by 40 % → `popup`); `test_black_frame_is_unknown`;
  `test_carat_rule_is_first` (loading `screens.yaml` with carat not first raises).
- [ ] **Step 2–4: Implement, check → 0, commit** `feat(m2): screen classifier with confidence`.

### Task 3: Recorder

**Files:**
- Create: `umabot/perception/recorder.py`; Modify: `umabot/cli/main.py` (`record` command)
- Test: `tests/perception/test_recorder.py`, `tests/cli/test_main.py`

**Interfaces:**
- Consumes: `Device`, `classify`, `Dataset`.
- Produces: `Recorder(device: Device, dataset: Dataset, session: str, split: str, classify_fn, clock, sleep,
  min_change: float = 2.0, min_interval_s: float = 0.4)` with `step() -> FrameRecord | None` and
  `run(minutes: float, stop: Callable[[], bool]) -> int` (frames saved). Saves a frame when its 64×36 grey thumbnail
  differs from the last saved one by more than `min_change` (mean abs, 0..255) and at least `min_interval_s` has
  passed; `queue=True` when the guess is `unknown`/`transition` or confidence < 0.3. CLI: `umabot record SESSION
  --split dev|golden --minutes N` (dry, never clicks; F9 stops).

- [ ] **Step 1: Failing tests** with `FakeDevice`: identical frames saved once; a changed frame saved; a change
  within `min_interval_s` waits; the prediction and confidence are stored; low confidence sets `queue`.
- [ ] **Step 2–4: Implement, check → 0, commit** `feat(m2): recorder`.

### Task 4: Labelling tools

**Files:**
- Create: `umabot/perception/labelling.py`; Modify: `umabot/cli/main.py` (`label` sub-app)
- Test: `tests/perception/test_labelling.py`

**Interfaces:**
- Consumes: `Dataset`, `FrameRecord`.
- Produces: `contact_sheet(ds, records, cols=6, thumb_w=320) -> np.ndarray` (thumbnails with id and predicted screen
  printed under each); `crop_sheet(ds, records, field: str, box: tuple[int, int, int, int], cols=10) -> np.ndarray`
  (the field's crop per frame with its predicted value printed under it); `export_label_studio(ds, records, out:
  Path) -> int` (Label Studio JSON tasks with image paths and the screen choice pre-filled). CLI: `umabot label sheet
  SESSION [--screen S] [--field F]` (writes PNGs to the run folder, 60 thumbnails or 100 crops per sheet),
  `umabot label set ID [--screen S] [FIELD=VALUE ...]`, `umabot label accept SESSION --screen S [--except ID ...]`
  (marks predictions as verified labels), `umabot label export-ls SESSION OUT`.

- [ ] **Step 1: Failing tests:** sheet sizes and that each tile carries its id; `label set` updates one record;
  `label accept` verifies all but the excepted ids; the Label Studio export validates against its documented task
  shape (`data.image`, `predictions[0].result[0].value.choices`).
- [ ] **Step 2–4: Implement, check → 0, commit** `feat(m2): labelling sheets and Label Studio export`.

### Task 5: Data session A (dev) and the screen catalogue

**Files:**
- Modify: `config/screens.yaml`, `assets/templates/` (new templates), `umabot/perception/classify/screens.py` (new
  `Screen` members), `tests/fixtures/screens/<screen>/` (2 frames per new screen), `tests/perception/test_screens.py`
- Create: `docs/milestones/r-m2-data.md`

- [ ] **Step 1: Record while playing.** Game full-screen, owner's Grand Concert career. Start
  `umabot record dev-a --split dev --minutes 240` in the background; play by hand through computer use (grant
  `umamusumeprettyderby.exe`). On every turn: open Training and select each facility once (never tap the selected one
  except to train), then act (train/rest/recreation/lessons/race as a sensible player would); play every event,
  race, concert, skill purchase and the career end. Carat rule from Global Constraints. Target ≥ 300 saved frames
  covering every screen the career shows. Stop with F9.
- [ ] **Step 2: Catalogue.** `umabot label sheet dev-a` per predicted screen; correct labels with `label set`. Every
  screen seen ≥ 3 times gets a `Screen` member, an anchor template cut from a dev frame (`cut-template` style, search
  box + threshold per the umabot-dev skill's margin check), a rule in `screens.yaml`, and 2 fixtures with a test;
  rarer screens stay `unknown` and are listed in `r-m2-data.md`. Mid-animation frames are labelled `transition`.
- [ ] **Step 3:** All of dev-a's frames verified (`label accept` per screen after checking the sheet). Check → 0.
  Commit `feat(m2): screen catalogue from data session A` (fixtures, templates, rules, the data note; not the dataset).

### Task 6: Typed state, validators and the digit reader

**Files:**
- Create: `umabot/core/state.py`, `umabot/perception/readers/base.py`, `umabot/perception/ocr/digits.py`,
  `assets/glyphs/` (glyph PNGs + `glyphs.yaml`), `tools/build_glyphs.py`
- Test: `tests/core/test_state.py`, `tests/perception/test_digits.py`, `tests/perception/test_readers_base.py`

**Interfaces:**
- Produces (`core/state.py`, pydantic frozen): `STATS = ("speed", "stamina", "power", "guts", "wit")`,
  `PERF = ("da", "pa", "vo", "vi", "co")`, `Mood(IntEnum) AWFUL=1 … GREAT=5`, `TurnState` (fields as the first
  build's M2a plan Task 3: `year, turn, date_text, goal_text, goal_turns_left, energy, mood, stats, caps, skill_pts,
  infirmary_active, concert_in, performance`), `FacilityRead` (Task 4 there: `facility, level, gains, failure, bonds,
  hints, performance_gain`).
  `readers/base.py`: `class Unsure(Exception)` (`.field`), `Read[T]` (`value: T, confidence: float`),
  `require_range(value, lo, hi, field) -> int`.
  `ocr/digits.py`: `DigitReader(glyph_dir: Path)` with `read(img, box, lo, hi, field) -> Read[int]` — binarise, split
  into glyph columns, match each against the glyph set (TM_CCOEFF_NORMED), confidence = the lowest glyph's margin over
  the runner-up; raises `Unsure(field)` when a glyph is unmatched, the margin is below `glyph_margin` (config), or the
  number is out of range. `cross_check(read, ocr_text) -> Read[int]` lowers confidence to 0 when RapidOCR disagrees.
  `tools/build_glyphs.py SESSION` cuts glyphs (0–9, "+", "/", "%", ",") from verified dev frames only; refuses golden
  sessions (Review Focus 5).

- [ ] **Step 1: Failing tests:** digits on the first build's fs fixtures (`speed 233`, `cap 1624`, `SP 191`);
  `test_wrong_digit_is_unsure` (Review Focus 3: overwrite the last glyph of "233" with an "8" glyph at 50 % blend →
  `Unsure`); `test_four_digit_and_comma` ("1,485" → 1485); `test_out_of_range_is_unsure`;
  `test_build_glyphs_refuses_golden`.
- [ ] **Step 2: Run, see them fail. Step 3: Build glyphs from dev-a, implement.** **Step 4: check → 0. Commit**
  `feat(m2): typed state, validators and digit reader`.

### Task 7: Turn-screen reader

**Files:**
- Create: `umabot/perception/readers/turn.py`; Test: `tests/perception/test_turn_reader.py`

**Interfaces:**
- Consumes: `DigitReader`, `Ocr`, `Unsure`, `TurnState`; concert turns from a new `GameConfig.concert_turns:
  tuple[int, ...] = (24, 36, 48, 60, 72)` (until the M4 data layer reads them from master.mdb).
- Produces: `read_turn(frame: Frame, digits: DigitReader, ocr: Ocr) -> TurnState` (raises `Unsure`), and
  `TURN_BOXES: dict[str, tuple[int, int, int, int]]` (reference pixels; also written into the umabot-dev skill's
  screen map).

- [ ] **Step 1: Failing tests:** the first build's M2a plan Task 3 tests, unchanged in their values (fs turn frame:
  junior, turn 8, goal "Run in Junior Make Debut" with 4 turns left, stats/caps exactly as listed there, SP 191,
  mood GOOD, energy ≥ 95, concert in 16, performance da 10 pa 19 vo 23 vi 10 co 19, infirmary off); plus every
  verified dev-a turn frame parametrised; `test_painted_stat_is_unsure`; `test_stat_above_cap_is_unsure`.
- [ ] **Step 2–4: Implement, check → 0, commit** `feat(m2): turn-screen reader`. Numbers via `DigitReader`
  cross-checked by OCR; text (date, goal, mood) by RapidOCR recognition-only with fuzzy matching.

### Task 8: Training-screen reader

**Files:**
- Create: `umabot/perception/readers/training.py`; Test: `tests/perception/test_training_reader.py`

**Interfaces:**
- Produces: `FACILITY_PTS: dict[str, NormPoint]`, `read_selected(frame, ocr) -> tuple[str, int]`,
  `read_facility(frame, digits, ocr, selected: str) -> FacilityRead` (first build's M2a plan Task 4 behaviour: empty
  gain column → 0, garbled → `Unsure`; failure 0–99; bond colours blue/green/orange/max; hints; Grand Concert
  performance gain).

- [ ] **Step 1: Failing tests:** the M2a Task 4 values on `training_preview/fs-20261112-195143-760.png` (speed Lv1,
  gains speed 10 power 4 sp 5, failure 0, da +11, 1 bond); every verified dev-a facility frame parametrised;
  `test_empty_column_is_zero`; `test_garbled_gain_is_unsure` (Review Focus 4); `test_failure_99_reads`;
  `test_two_digit_gain_reads`. Settle fact C3 (bond colour order) from dev-a and note it in `r-m2-data.md`.
- [ ] **Step 2–4: Implement, check → 0, commit** `feat(m2): training-screen reader`.

### Task 9: Data session B (golden), bench and the accuracy gate

**Files:**
- Create: `umabot/perception/bench.py`, `tests/perception/test_golden.py`; Modify: `umabot/cli/main.py`
  (`bench-perception`)
- Test: `tests/perception/test_bench.py`

**Interfaces:**
- Produces: `bench(ds, split: str, readers) -> BenchReport` (screen accuracy, confusion pairs, per-field exact-match
  rates, counts, latency p50/p95 per reader, list of misses with ids); `umabot bench-perception --split golden`
  prints it and writes `bench.json` to the run folder; `tests/perception/test_golden.py` (marker `golden`, skipped when
  `datasets/` has no golden session) asserts every Global Constraints target.

- [ ] **Step 1: Failing tests** for `bench` on a tiny synthetic dataset (accuracy maths, confusion, latency fields).
- [ ] **Step 2–3: Implement**, check → 0, commit `feat(m2): perception bench`.
- [ ] **Step 4: Record golden-b** the same way as Task 5 on a later part of the career (≥ 500 frames, including
  transitions), labelled and verified with the sheets, **without changing any template, glyph or threshold while
  labelling**.
- [ ] **Step 5: Run** `.venv/Scripts/python -B -m pytest -m golden -q` and `umabot bench-perception --split golden`.
  Expected: every target met. A miss is fixed on dev data only (add frames to a new dev session if needed), then a
  **new** golden session is recorded to re-measure; the old golden session becomes dev. Record each round in the
  M2 report.

### Task 10: OCR speed and the OpenVINO measurement

**Files:**
- Modify: `umabot/perception/ocr/rapid.py` (batch recognition), `docs/adr/0007-ocr-and-runtime.md`
- Create: `tools/bench_ocr.py`; Test: `tests/perception/test_ocr.py`

- [ ] **Step 1: Failing test** `test_batch_matches_single` (slow): `Ocr.read_texts(img, boxes) -> list[str]` gives the
  same strings as one `read_text` per box.
- [ ] **Step 2: Implement** batch recognition (one RapidOCR recognition call over all crops). **Step 3:** `tools/
  bench_ocr.py` times single vs batch on dev frames; in a separate throwaway venv (`%TEMP%`, not the project venv)
  time `onnxruntime-openvino` with the same models. Record numbers in ADR 0007; switch only if faster on this laptop.
- [ ] **Step 4: Check → 0; latency targets from Global Constraints met by `bench-perception`. Commit**
  `perf(m2): batched OCR; OpenVINO measured`.

### Task 11: M2 report

**Files:** Create: `docs/milestones/r-m2-report.md`; Modify: `docs/PROGRESS.md`,
`.claude/skills/umabot-dev/references/screen-map.md`

- [ ] **Step 1:** Report shipped, metrics vs targets (golden accuracy per field, latency), dataset size per split and
  screen, screens still `unknown`, facts settled (C3), known gaps (event-title accuracy ≥ 98 % is measured with the
  event resolver in M5), next step (M3 navigation). Update the screen map
  with every template and box. Tick M2 in PROGRESS. Commit `docs(m2): perception v1 report`.
