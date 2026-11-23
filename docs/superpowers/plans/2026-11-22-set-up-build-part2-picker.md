# Set up build, part 2: the app page and the career-start picker. Implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

Back to [Home](../../../Home.md). Part 1: [the simulator](2026-11-22-set-up-build-part1-sim.md),
[builds A/B](../../notes/sim-2026-11-22-builds.md).

**Goal:** The owner sets a build per trainee in the app (up to three pink sparks); at that trainee's next career start
the bot puts the best-ranked own veteran and guest legacy in the two Legacy Select slots, checks each on screen, and
falls back to Auto-Select with a notification when it can't.

**Architecture:** Packets choose, the screen confirms (design, approach 1). The legacy store (part 1) gains each
legacy's acquire time and blue spark; a pure function turns a build plus the store into two targets with their exact
cell in the game's list (the list sorted by Date Acquired, ascending). A small picker state machine inside
`StartPolicy._legacy` walks Reset, Change, tab, sort, drags and the cell, reads the cell's spark labels before Confirm,
and hands over to Auto-Select on any mismatch.

**Tech Stack:** Python 3.12, OpenCV, RapidOCR (existing readers), pywebview app (`umabot/app`), pytest.

**Spec:** [docs/superpowers/specs/2026-11-22-set-up-build-design.md](../specs/2026-11-22-set-up-build-design.md)
(approved 2026-11-22). Owner rulings: fallback = Auto-Select + notify; simulate first (done, part 1); builds pass on
no harm to rating plus the aptitude gain (2026-11-22).

## What the frames showed (laptop, 2026-11-22, `scratchpad/legacy_frames`, to become fixtures in Task 4)

- **Legacy Select** (`legacy_select_filled`): two slot cards (Legacy 1, Legacy 2) each with a **Change** button, then
  **Reset** and **Auto-Select** under them, Back / Next at the bottom. The PC side panel's Sparks tab lists the 1st
  legacy's sparks with stars (pink row "Turf ★★" etc.).
- **The list** (`legacy_list_veteran`, `legacy_list_guests`), opened by Change: tabs **Veteran Umamusume | Guests**,
  a 5-column grid whose first cell is **Remove**, two rows shown, then a bar: **View Sparks: On**, **Filters: OFF**, the
  sort button (**Date Acquired**), the order button (**Asc**), then Back / **Confirm**. With View Sparks on, each cell
  shows its own blue and pink spark as short labels with 1-3 stars ("STA LONG", "PWR MILE", "WIT PACE", "SPD SPRT";
  guests add "UNIQ"). A veteran of the trainee's own character carries a red **Trainee** badge (not selectable).
- **Order, checked against the packets:** veterans run by `(create_time, card_id)` ascending: ids 2, 4, 1, 3 (all
  created 03:01:20, cards 100701, 100801, 100901, 104101) fill row 1, then id 5 (Haru Urara, badged Trainee), id 6
  ("SPD MED"). Guests run by `create_time` ascending (PWR LATE 2025-10-11, STA LATE 2026-03-20, WIT END 2026-05-22,
  PWR FRNT 2026-06-16). So a legacy's cell = 1 + its index in that order (cell 0 is Remove).
- **Display Settings** (`legacy_display_sort`, `legacy_display_filter`): opened by the sort button; tabs Sort | Filter;
  Sort radios (Rating, Sparks, Track, Distance, Style, Name, Memo, Favorites Icons, Affinity Bonus, Skills,
  **Date Acquired**); Filter has aptitude-spark boxes and **Reset Filters**; Cancel / OK.
- **A guest preview** (`legacy_guest_preview`): tapping a guest cell shows "Monies Required", the lending trainer's
  name and "Daily Borrows 0/5" over the portrait. That name is another player's: fixtures black it out (Task 4).
- Tapping the bar's **Filters** label hit the grid cell behind it twice (the sort button worked): the bot never taps
  Filters; a list showing "Filters: ON" is reset through Display Settings' Filter tab.

## Global Constraints

- CLAUDE.md hard rules: never spend carats (any carat price: Cancel and pause, the Actor's carat guard); stop when
  unsure, save the frame, never guess; master.mdb read-only from a copy; input only through the Actor.
- "If the bot can't confirm the slot holds the chosen legacy, it does not press Next on that pick." (spec, anti-goals)
- "No build set means exactly today's behaviour." Existing start-policy tests stay unchanged.
- Fallback (owner): Auto-Select as today (`career.guest_legacy` decides "Include guests"), log why, notify the owner. A
  half success also falls back.
- A build ranks guests whatever `career.guest_legacy` says (spec, Claude's call).
- Every new tap is a graph edge with a template or a verified point; new dialogs start `verified: false` until a real
  frame is a fixture.
- Packets and the store never leave the PC; other players' names never go in git (fixtures redacted, the store holds
  none).
- Never edit, skip or loosen a test or an expected decision to make a change pass.
- Commits: `--no-verify` (owner-approved, the hooks call the main PC's venv), the repo's last author identity, scripts
  run with `PYTHONPATH` = the worktree.

## Review Focus

1. **A stale store** (a veteran made or a guest's legacy changed since the last login packet): positions shift; the cell
   label read must catch it and fall back, never confirm the wrong legacy.
2. **A guest no longer lent** (unfollowed, daily borrows used up): not in the list or greyed; fallback, not a pause loop.
3. **The game's list left filtered or sorted otherwise by the owner** ("Filters: ON", "Name", "Desc"): the picker must
   restore Date Acquired / Asc / no filter before counting cells.
4. **The pick is the trainee's own character, or already sits in the other slot:** excluded from ranking / cleared by
   Reset first.
5. **A borrow confirm with a price:** monies pass, any carat icon cancels and pauses (registry + carat guard).

---

### Task 1: The store keeps acquire time, character and blue spark; list positions

**Files:**
- Modify: `umabot/legacy/factors.py`, `umabot/legacy/store.py`
- Create: `umabot/legacy/order.py`
- Test: `tests/legacy/test_factors.py`, `tests/legacy/test_store.py`, `tests/legacy/test_order.py`

**Interfaces:**
- Consumes: `Legacy`, `legacies_from_record`, `LegacyStore` (part 1).
- Produces:
  - `factors.blue_of(factor_id: int) -> tuple[str, int] | None`: groups 1-5 = speed, stamina, power, guts, wit;
    stars 1-3 (id = group*100 + stars, e.g. 203 = stamina 3).
  - `Legacy.created: str = ""` (the packet's `create_time`, "YYYY-MM-DD HH:MM:SS"), `Legacy.blue: tuple[str, int] |
    None = None`; `Legacy.chara_id` property = `card_id // 100`. Old store files without the fields load (defaults).
  - `order.list_position(legs: Sequence[Legacy], key: str) -> int`: the 1-based cell of `key` in its side's list
    (own or guest), sorted by `(created, card_id)`; cell 0 is Remove. `KeyError` if absent; `ValueError` if any legacy
    of that side has `created == ""` (an old snapshot can't be ordered).
  - `order.cell_rc(position: int) -> tuple[int, int]` = `divmod(position, 5)` (row, column).

- [ ] **Step 1: Failing tests**
  - `test_blue_of`: `blue_of(203) == ("stamina", 3)`, `blue_of(501) == ("wit", 1)`, `blue_of(1203) is None`,
    `blue_of(604) is None`.
  - `test_record_keeps_created_and_blue`: from the part-1 packet fixture, own id 2 has `created == "2026-03-13
    03:01:20"`, `blue == ("stamina", 1)`, `chara_id == 1007`.
  - `test_old_store_file_loads`: a store JSON without `created`/`blue` loads with the defaults.
  - `test_list_position_ties_by_card`: five own legacies created at the same second with cards 100901 (id 1), 100701
    (id 2), 104101 (id 3), 100801 (id 4), 105201 (id 5), then id 6 a minute later: positions id2=1, id4=2, id1=3,
    id3=4, id5=5, id6=6 (the frame's order).
  - `test_list_position_guests_apart`: guests are counted only among guests, by `created`.
  - `test_list_position_missing_created_raises`, `test_list_position_absent_raises`.
  - `test_cell_rc`: `cell_rc(1) == (0, 1)`, `cell_rc(5) == (1, 0)`, `cell_rc(12) == (2, 2)`.
- [ ] **Step 2: Run, expect FAIL** (`pytest tests/legacy -q`: missing names).
- [ ] **Step 3: Implement.** `blue_of` beside `pink_of`; `_legacy` reads `create_time` and the first blue factor;
  `_load` tolerates missing keys.
- [ ] **Step 4: Run, expect PASS**; then `pytest tests/legacy tests/sim tests/tools -q` (part 1 still green).
- [ ] **Step 5: Commit** `feat(legacy): acquire time, blue spark and list positions`.

### Task 2: Builds file and the build's choice

**Files:**
- Create: `umabot/legacy/builds.py`
- Modify: `.gitignore` (`config/builds.json`)
- Test: `tests/legacy/test_builds.py`

**Interfaces:**
- Consumes: `rank`, `pick_pair`, `stars_for` (part 1), `list_position` (Task 1).
- Produces:
  - `Build(sparks: tuple[str, ...], pin_own: str | None = None, pin_guest: str | None = None, updated: str = "")`,
    frozen; sparks are 1-3 of `PINK_GROUPS` values, no repeats (`ValueError` otherwise).
  - `BuildFile(path: Path)`: `get(card) -> Build | None`, `put(card, build)`, `clear(card)`, `all() -> dict[str,
    Build]`. A missing or broken file is empty; writes go to `.tmp` then `os.replace` (part 1's store rule).
    `DEFAULT_BUILDS = ROOT / "config" / "builds.json"`.
  - `Choice(first: Legacy, second: Legacy, ranked: list[Legacy])`: `first` is always own (slot 1); `second` is the
    guest, or the second own when no guest scores above zero.
  - `choose(legs: Sequence[Legacy], build: Build, trainee_chara: int) -> Choice`: drops legacies with `chara_id ==
    trainee_chara` (the game badges them Trainee and won't take them), then pins (a pin whose key is gone or excluded
    falls back to the ranking for that slot), then `pick_pair`. `ValueError` when too few remain.
  - `Target(slot: int, legacy: Legacy, tab: Literal["veteran", "guests"], position: int)` and
    `targets(choice: Choice, legs: Sequence[Legacy]) -> tuple[Target, Target]` (positions from `list_position` over
    the full store, excluded legacies included: they still take a cell).

- [ ] **Step 1: Failing tests**
  - `test_build_validates_sparks`: `Build(("dirt", "dirt"))` and `Build(("dirt", "x"))` and four sparks raise.
  - `test_build_file_round_trip`, `test_build_file_broken_is_empty`, `test_build_file_clear`.
  - `test_choose_skips_trainee_chara`: the best Dirt legacy is Haru Urara (chara 1052); trainee chara 1052 → the next.
  - `test_choose_pins`: a pinned guest is used though another ranks higher; a pin to a gone key falls back.
  - `test_choose_no_guest_with_stars_takes_second_own`.
  - `test_targets_positions_count_excluded`: positions equal `list_position` over all legacies of that side.
- [ ] **Step 2: Run, expect FAIL.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run, expect PASS** (`pytest tests/legacy -q`).
- [ ] **Step 5: Commit** `feat(legacy): builds file and the build's choice of legacies`.

### Task 3: App: the Set up build page

**Files:**
- Create: `umabot/app/builds.py`
- Modify: `umabot/app/api.py`, `umabot/app/web/index.html`, `umabot/app/web/app.js`, `umabot/app/web/app.css`
- Test: `tests/app/test_builds.py`, `tests/app/test_api.py` (new cases only)

**Interfaces:**
- Consumes: `BuildFile`, `choose`, `Build` (Task 2); `LegacyStore` (`data/legacies.local.json`); `data/roster.json`
  (card_id → name; unknown cards show "card <id>").
- Produces (API, all return plain dicts for the page):
  - `Api.build_page(card: str) -> dict`: `{"card", "build": {...} | None, "sparks": [all ten], "store_age_h": float |
    None, "rows": [...]}` (rows as `build_candidates` for the saved build, empty without one).
  - `Api.build_candidates(card: str, sparks: list[str]) -> dict`: `{"rows": [{"key", "name", "own": bool, "stars":
    {spark: "3+3+3"}, "rank_score", "chosen": bool}], "error": str | None}`, top 20 by the ranking, chosen pair
    flagged; `error` when the store is empty or too few legacies.
  - `Api.save_build(card: str, sparks: list[str], pin_own: str | None, pin_guest: str | None) -> dict` and
    `Api.clear_build(card: str) -> dict` (`{"ok": bool, "error"?: str}`).
  - `hide_names` (existing setting) replaces names with "Legacy hidden".
- Page: a **Builds** entry in the side nav; trainee picker (owned roster), spark chips (pick up to three, order =
  click order, a chip's ✕ removes it), the candidates table (name, Own/Guest, stars per spark, rank score; the chosen
  pair highlighted; clicking a row pins it to its slot, clicking again unpins), Save / Clear, and a note when the
  store is older than 24 h ("open the game's Home to refresh"). The Roster card of a trainee with a build shows its
  sparks.

- [ ] **Step 1: Failing tests** (`tests/app/test_builds.py`, a temp store and builds file):
  `test_candidates_rows_and_chosen`, `test_candidates_star_strings` ("3+3+0" order: legacy, parent 1, parent 2),
  `test_save_and_clear_build`, `test_save_rejects_bad_sparks`, `test_empty_store_error`,
  `test_hide_names`, `test_store_age_hours`.
- [ ] **Step 2: Run, expect FAIL.**
- [ ] **Step 3: Implement** the helper and API methods, then the page in the app's existing style (cards, chips like
  the Settings toggles).
- [ ] **Step 4: Run, expect PASS** (`pytest tests/app -q`), then open the app (`python -m umabot app`) and check the
  page renders, saves and clears (screenshot for the report).
- [ ] **Step 5: Commit** `feat(app): Set up build page`.

### Task 4: Screens, graph edges and readers for the legacy list

**Files:**
- Create: `umabot/perception/readers/legacy_list.py`; fixtures `tests/fixtures/screens/legacy_list/laptop-*.png`,
  `tests/fixtures/dialogs/legacy_display_settings/laptop-*.png`, `tests/fixtures/screens/legacy_select/laptop-*.png`
- Modify: `config/screens.yaml`, `config/graph.yaml`, `config/dialogs.yaml`, `assets/templates/` (+ `templates.toml`)
- Test: `tests/perception/test_legacy_list.py`, the classifier's and registry's fixture tests (they pick up new
  fixtures)

**Interfaces:**
- Produces:
  - Screen `legacy_list` (Change's list; needs the Veteran/Guests tab template and the list's Confirm), kept apart
    from `legacy_select` on the five captured frames and every existing fixture.
  - Dialog `legacy_display_settings` (kind settings, buttons Cancel / OK), `verified: true` once its fixture passes.
  - Edges (points measured on the 1920x1080 frames): `legacy_reset`, `legacy_change_1`, `legacy_change_2`,
    `legacy_tab_veteran`, `legacy_tab_guests`, `legacy_list_cell_1` .. `legacy_list_cell_9` (rows 0-1, cell 0 is
    Remove and is never an edge), `legacy_list_down` / `legacy_list_up` (one row, like `trainee_grid_down`),
    `legacy_list_sort` (opens the dialog), `legacy_sort_date`, `legacy_sort_ok`, `legacy_filter_tab`,
    `legacy_filter_reset`, `legacy_list_order` (Asc/Desc toggle), `legacy_list_confirm`, `legacy_list_back`. Cell
    taps carry a `change_region` on the preview portrait.
  - Readers (each raises `Unsure`, never guesses):
    - `list_tab(frame) -> Literal["veteran", "guests"]` (the green tab);
    - `bar(frame, ocr) -> ListBar(filters_on: bool, sort: str, ascending: bool)`;
    - `cell_label(frame, cell: int, ocr) -> CellLabel(blue: tuple[str, int] | None, pink: tuple[str, int] | None,
      trainee_badge: bool)` (labels SPD/STA/PWR/GUTS/WIT and TURF/DIRT/SPRT/MILE/MED/LONG/FRNT|FRONT/PACE/LATE/END,
      stars counted from the star glyphs);
    - `selected_cell(frame) -> int | None` (the green selection frame, like Trainee Select's);
    - `slot_filled(frame, slot: int) -> bool` (reuse `cs.legacy_empty`'s method per slot).
- Fixture rule: guest frames get the preview's trainer-name box filled black before saving (a helper in the test
  utilities, `redact(frame, box)`); no other player's name goes in git.

- [ ] **Step 1: Capture.** Move the five scratchpad frames into fixtures (guest ones redacted); capture the missing
  ones live with the game at Legacy Select (bot stopped): a list scrolled one row, "Desc", a selected cell, the Reset
  confirm if one appears, the slot after Confirm (both slots), the side panel with the 2nd legacy. Never press Next or
  Start Career while capturing.
- [ ] **Step 2: Failing tests** on the fixtures: `test_classifies_legacy_list`, `test_bar_reads_off_date_asc`,
  `test_cell_labels_row_one` (veteran frame: cell 1 = stamina 1 / long 1, cell 2 = power 1 / mile 1, cell 3 = wit 1 /
  pace 1, cell 4 = speed 1 / sprint 1; cell 5 has the Trainee badge), `test_guest_cell_labels`,
  `test_selected_cell`, `test_display_settings_dialog`, `test_unreadable_cell_is_unsure` (a blank crop).
- [ ] **Step 3: Run, expect FAIL.**
- [ ] **Step 4: Implement** templates, screen rule, dialog entry, edges, readers.
- [ ] **Step 5: Run, expect PASS**, plus `pytest tests/screens tests/vision tests/navigation tests/perception -q`
  (no existing fixture changes its screen).
- [ ] **Step 6: Commit** `feat(start): see the legacy list (screens, edges, readers)`.

### Task 5: The picker in the career starter

**Files:**
- Create: `umabot/policy/legacy_build.py`
- Modify: `umabot/policy/start.py` (`StartReaders` gains the Task 4 readers with harmless defaults; `StartPolicy` gains
  `build_targets` and `notify`; `_legacy` branches)
- Test: `tests/policy/test_legacy_build.py`, `tests/policy/test_start_policy.py` (new cases only)

**Interfaces:**
- Consumes: `Target` (Task 2), Task 4 readers and edges.
- Produces:
  - `StartPolicy(..., build_targets: Callable[[], tuple[Target, Target] | None] | None = None, notify:
    Callable[[str], None] = lambda s: None)`. `build_targets` is called once, at the first Legacy Select (the store may
    have been refreshed by this run's packets); `None` or an exception (logged) means no build: today's path.
  - `BuildPicker(targets, readers, log)` with `next(obs) -> Step | Failed`, where `Failed(reason: str)` hands back to
    `StartPolicy`, which then logs `start: build not applied: <reason>`, calls `notify`, and takes today's Auto-Select
    path (`Confirm(tick=self.guest_legacy)`).
- The walk (each step checked on a still screen; budgets as module constants):
  1. Legacy Select with any slot filled: `legacy_reset` (its confirm via the registry if one exists).
  2. For slot 1 then slot 2: `legacy_change_<slot>` → `legacy_list`; the target's tab; once per start, the bar must
     read Filters OFF / Date Acquired / Asc, else Display Settings (`legacy_filter_tab` → `legacy_filter_reset`,
     Sort tab → `legacy_sort_date`, `legacy_sort_ok`) and `legacy_list_order` until Asc; `legacy_list_up` until the
     list is at its top (`MAX_ROWS_UP`), then `legacy_list_down` × `max(0, row - 1)`; tap the cell (row 0 or 1 of the
     view).
  3. **Confirm the pick before Confirm:** `selected_cell` is that cell and `cell_label` matches the target's own blue
     and pink (spark and stars). A mismatch: Back, reopen, one more try (`MAX_TRIES = 2`); then `Failed`.
  4. `legacy_list_confirm`; back on Legacy Select, `slot_filled(slot)`.
  5. Both slots done: Next as today (`legacy_next`).
  - Any `Unsure` from these readers inside the picker is a `Failed` (the fallback is safe; the career still runs), not
    a pause; a carat price anywhere stays the carat guard's pause.
- No build: `StartPolicy` behaves exactly as today (existing tests unchanged).

- [ ] **Step 1: Failing tests** (fake readers and observations, as `tests/policy/test_start_policy.py` builds them):
  `test_no_build_is_todays_auto_select`, `test_build_resets_then_fills_both_slots` (the exact edge sequence for a
  target at position 7 = row 1: no drag; one at 12 = row 2: one drag), `test_list_restored_to_date_asc`,
  `test_cell_mismatch_retries_once_then_falls_back` (Auto-Select taken, `notify` called with the reason, log line),
  `test_half_success_falls_back`, `test_unsure_in_picker_falls_back_not_pause`,
  `test_targets_error_is_no_build`, `test_guest_tab_for_guest_target`.
- [ ] **Step 2: Run, expect FAIL.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run, expect PASS**, then `pytest tests/policy -q`.
- [ ] **Step 5: Commit** `feat(start): put a build's legacies in the slots, Auto-Select when it can't`.

### Task 6: Wiring, then the first live build

**Files:**
- Modify: `umabot/cli/main.py` (the start policy factory), `docs/notes/` (a run note from `docs/templates/`),
  `docs/notes/decisions.md` only for new owner rulings
- Test: `tests/cli/test_main.py` (new case)

**Interfaces:**
- Consumes: `BuildFile.get`, `LegacyStore.all`, `choose`, `targets`, `StartPolicy(build_targets=..., notify=...)`,
  `build_notifiers(cfg.notify, run.dir)`.
- `build_targets` = a closure: the trainee's build or `None`; the store's legacies; `targets(choose(legs, build,
  trainee_chara), legs)`; it logs the chosen pair (keys, character names, stars per build spark).

- [ ] **Step 1: Failing test** `test_start_policy_gets_build_targets`: a temp builds file with a Dirt build for the
  trainee and a temp store → the factory's policy returns two targets; no build → `None`.
- [ ] **Step 2: Run, expect FAIL.** **Step 3: Implement.** **Step 4: Run, expect PASS**; the full suite
  (`pytest -q`) green.
- [ ] **Step 5: Commit** `feat(cli): careers use the trainee's build`.
- [ ] **Step 6: Live (owner watching the first one):** set a Dirt build on El Condor Pasa in the app, start one
  career with the loop; check the log's chosen pair, the slots on screen, and that a mismatch would have fallen back.
  Write the run note (minutes per career, the picker's seconds, rating, the aptitudes at the end against the plan's).
  The owner confirms live before builds are used unattended.

## Left to the executor

- Exact points, templates and crops from the frames (Task 4).
- Whether Reset asks for confirmation, and how the side panel shows the 2nd legacy (capture; the cell-label check is
  the required one, the side panel an extra check only if it is cheap).
- Whether the guest list ever greys a guest whose daily borrows are used (treat greyed as absent: fallback).
