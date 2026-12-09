"""Start a new career by itself, then hand it to the career policy (umabot run --live --trainee CARD --new-career).

Ported from the owner's old UmaBot (uma_ref/own/umabot @ 68f5fb9, the owner's own code), uma_bot/game/launch.py:
`LaunchRules.decide` (lines 561-720), `_home` (722-748) and `_final` (750-770), and `LaunchPlugin._in_career` (865-877).
The walk, every step on a still screen the classifier named:

- Home: the plain CAREER button only (career_idle; with a career in progress the same button resumes it, and a second
  career is never started). TP must cover the career (TP_COST); below it the bot opens Recover TP and drinks a
  Toughness 30 (`use_tp_items`, config career.use_tp_items, on by default; never carats), at most MAX_TP_REFILLS
  tries. The list's Carats row is a carat icon the carat guard watches: a carat anywhere else, or a list with no
  Toughness row, means Escape and a pause. The registry's recover_tp_* entries handle the confirm and result popups.
  If TP is still short after the tries, or items are off, it pauses; TP then comes back 1 per 10 min (the career
  loop waits and tries again).
- Scenario Select: the config's scenario; another page -> the carousel's right arrow, at most MAX_ARROWS pages.
- Trainee Select: the game reopens on the last trainee. Another one than the plan's card is picked from the portrait
  grid (2026-11-16): the cell the owner's roster order (data/owned_trainees.json, the same Stars/Desc sort) puts it
  in, then every shown cell, a drag of one row, and so on; each tap is checked by reading the selected name, and a
  grid with no such trainee pauses. Taps on the grid only change the selection.
- Legacy Select: both slots filled -> Next. Empty -> Auto-Select once (its confirm keeps "Include guests" unticked:
  borrowing guests costs monies), as the owner did in golden-d.
- Support Formation: the selected deck as it is (never Auto-Fill: it overwrites the saved deck). The Friends slot gets
  the plan's borrow (TraineePlan.borrow) from the Borrow Card list: the matching row the game lends (not tagged as the
  trainee's own character), highest level first, scrolling at most MAX_SCROLLS times. A plan without one keeps a
  filled slot and pauses at an empty one. Start Career! must be lit (the deck complete).
- Final Confirmation (registry career_start_confirm): Normal Career selected, the config's scenario named, TP n -> n-30
  (Event Boost off; the navigator unticks its box before the confirm), then Confirm: 30 TP are spent.
- The opening scene: its skip button, then "Would you like to skip this scene?" Skip ("Do not show again" kept
  unticked); Quick Mode Settings is the registry's (Confirm). The first in-career screen hands every later look to the
  career policy.

Not ported: the run queue and the career end (the career policy's EndFlow plays the end), the Session Error and title
walk (the registry's session_error and the graph's tap_title already do it), the outing bonus overlay (no frame).
"""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import NoReturn

import cv2

from umabot.device.port import Frame
from umabot.legacy.builds import BuildPlan
from umabot.navigation.navigator import Observation
from umabot.perception.classify.screens import Screen
from umabot.perception.match.templates import TemplateLibrary
from umabot.perception.ocr.rapid import Ocr
from umabot.perception.readers import career_start as cs
from umabot.perception.readers import legacy_list as ll
from umabot.perception.readers.base import Unsure
from umabot.policy.flows.base import pause_at
from umabot.policy.legacy_build import BuildPicker, Failed, on_screen
from umabot.policy.trainees.plan import TraineePlan
from umabot.supervisor.bot import BotContext, Confirm, Do, Hold, Policy, Step

MAX_ARROWS = 6  # Scenario Select pages tried (old UmaBot MAX_ARROWS)
MAX_TP_REFILLS = 2  # Toughness 30 tries before a TP-short Home pauses
MAX_BORROW_OPENS = 2  # Borrow Card lists opened (old MAX_BORROWS)
MAX_SCROLLS = 4  # drags down the Borrow Card list (old MAX_BORROW_SCROLLS)
MAX_UNLIT = 3  # looks at a greyed Start Career! with the Friends slot filled
MAX_UNSURE = 3  # reads refused in a row (held) before a pause
UNSURE_WAIT_S = 1.0
MAX_SKIPS = 3  # opening scenes skipped
GRID_COLS = 5  # Trainee Select's portrait grid (golden-d 2ca73a7ec2bd): five columns, two rows shown
GRID_CELLS = 10  # trainee_cell_1..10: the two shown rows (config/graph.yaml)
MAX_GRID_DRAGS = 8  # one-row drags down the grid before a trainee not found pauses (29 owned = 6 rows)
OWNED_JSON = Path(__file__).resolve().parents[2] / "data" / "owned_trainees.json"
MAX_RECOVERIES = 1  # steps that ended in recovery before the career starts: one more pauses
CAREER_IDLE = "career_idle"

IN_CAREER = frozenset(
    {
        Screen.CAREER_TURN,
        Screen.TRAINING_PREVIEW,
        Screen.EVENT_DIALOGUE,
        Screen.EVENT_CHOICE,
        Screen.SKILL_LIST,
        Screen.LESSONS,
        Screen.RACE_DAY,
        Screen.RACE_LIST,
        Screen.PADDOCK,
        Screen.RACE_LINEUP,
        Screen.RACE_VIEW,
        Screen.RACE_PLACING,
        Screen.RESULT,
        Screen.CONCERT,
        Screen.CONCERT_LIVE,
        Screen.CAREER_COMPLETE,
        Screen.CONTINUE_CAREER,
        # the career's own end and picker screens: a restart's resume can look at one first (audit 2026-11-18)
        Screen.ON_STAGE,
        Screen.GRAND_LIVE,
        Screen.SPARKS,
        Screen.REWARDS,
        Screen.RECREATION_PICKER,
    }
)
SETUP = frozenset(
    {
        Screen.SCENARIO_SELECT,
        Screen.TRAINEE_SELECT,
        Screen.LEGACY_SELECT,
        Screen.LEGACY_LIST,
        Screen.SUPPORT_FORMATION,
        Screen.BORROW_CARD,
    }
)


@dataclass(frozen=True)
class StartReaders:
    """What the career starter reads (umabot/perception/readers/career_start.py); each raises Unsure, never guesses."""

    has: Callable[[Frame, str], bool]
    tp: Callable[[Frame], int]
    scenario: Callable[[Frame], str | None]
    trainee: Callable[[Frame], str]
    grid_ends: Callable[[Frame], tuple[bool, bool]]  # Trainee Select's grid: (at the top, at the bottom)
    legacy_empty: Callable[[Frame], bool]
    friend_empty: Callable[[Frame], bool]
    start_lit: Callable[[Frame], bool]
    borrow_rows: Callable[[Frame], list[cs.BorrowRow]]
    final: Callable[[Frame], cs.FinalRead]
    deck_name: Callable[[Frame], str] = lambda f: ""  # Support Formation's selected deck (read only for a named deck)
    selected_cell: Callable[[Frame], int | None] = lambda f: None  # Trainee Select's selected cell (never tapped)
    # Set up build's picker (umabot/perception/readers/legacy_list.py); read only when the trainee has a build
    slot_filled: Callable[[Frame, int], bool] = lambda f, slot: False
    list_tab: Callable[[Frame], str] = lambda f: "veteran"
    list_bar: Callable[[Frame], ll.ListBar] = lambda f: ll.ListBar(False, "date acquired", True)
    list_at_top: Callable[[Frame], bool] = lambda f: True
    cell_label: Callable[[Frame, int], ll.CellLabel] = lambda f, col: ll.CellLabel(None, None, True)
    list_selected: Callable[[Frame], int | None] = lambda f: None


def real_start_readers(lib: TemplateLibrary, ocr: Ocr) -> StartReaders:
    return StartReaders(
        has=lambda f, name: lib.find(f.image, name) is not None,
        tp=lambda f: cs.read_tp(f, ocr),
        scenario=lambda f: cs.read_scenario(f, ocr),
        trainee=lambda f: cs.read_trainee(f, ocr),
        grid_ends=cs.grid_ends,
        legacy_empty=cs.legacy_empty,
        friend_empty=cs.friend_empty,
        start_lit=cs.start_lit,
        borrow_rows=lambda f: cs.read_borrow_rows(f, ocr, lib),
        final=lambda f: cs.read_final(f, ocr),
        deck_name=lambda f: cs.read_deck_name(f, ocr),
        selected_cell=cs.selected_cell,
        slot_filled=ll.slot_filled,
        list_tab=ll.list_tab,
        list_bar=lambda f: ll.bar(f, ocr),
        list_at_top=lambda f: ll.at_top(f, ocr),
        cell_label=lambda f, col: ll.cell_label(f, col, ocr),
        list_selected=ll.selected_col,
    )


TRAINEE_DECKS = Path(__file__).resolve().parents[2] / "data" / "trainee_decks.json"


def trainee_deck(card: str, path: Path = TRAINEE_DECKS) -> str | None:
    """The deck (by its name in the game) the run plan gives this trainee card, or None
    (docs/reference/trainee-runs.md)."""
    try:
        decks = json.loads(path.read_text(encoding="utf-8"))["decks"]
    except (OSError, ValueError, KeyError):
        return None
    deck = decks.get(card)
    return str(deck) if deck else None


def same_card(read: str, want: str) -> bool:
    """A card or trainee read ("[Gilded Shrine to Glory] Kitasan Black") against the plan's: title and name each."""
    (rt, rn), (wt, wn) = cs.split_card(read), cs.split_card(want)
    return cs.same_name(rn, wn) and (not wt or cs.same_name(rt, wt))


class StartPolicy:
    """Walks the setup pages to Start Career! (module docstring), then is the career policy. `resumed`: the run was
    started with --resume (a watchdog restart), so a career in progress is the one this command started: played on."""

    def __init__(
        self,
        career: Policy,
        plan: TraineePlan,
        readers: StartReaders,
        run_dir: Path,
        *,
        scenario: str = "grand_concert",
        resumed: bool = False,
        use_tp_items: bool = True,
        log: Callable[[str], None] = print,
        roster: Sequence[str] | None = None,
        guest_legacy: bool = False,
        deck: str | None = None,
        build_targets: Callable[[], BuildPlan | None] | None = None,
        notify: Callable[[str], None] = lambda text: None,
        record_deck: Callable[[str, str], None] | None = None,
    ) -> None:
        self.career = career
        # (career id, deck name): the run DB's careers.deck, once the named deck is selected (master prompt R-1)
        self.record_deck = record_deck
        self.career_id: str | None = None
        # Set up build: the trainee's build, ranked at the first Legacy Select (None: today's Auto-Select)
        self.build_targets = build_targets
        self.notify = notify
        self.build_checked = False
        self.picker: BuildPicker | None = None
        self.force_auto = False  # the build gave up: Auto-Select once, whatever the slots hold
        # Support Formation: page to the deck of this name first (data/trainee_decks.json; config career.select_deck);
        # None keeps the selected deck, as before
        self.deck = deck
        self.deck_ok = False
        self.decks_seen: list[str] = []
        self.guest_legacy = guest_legacy  # Auto-Select with "Include guests" every start (config career.guest_legacy)
        self.roster = list(roster) if roster is not None else owned_roster()  # Trainee Select's order
        self.grid_drags = 0
        self.grid_tried: set[tuple[int, int]] = set()  # (drags, cell) tapped
        self.grid_guessed = False
        self.grid_topped = False  # the grid was seen at its top: the drag count from there is the top shown row
        self.grid_ups = 0
        self.grid_rewound = False  # after a missed guess, the search went back to the grid's top
        self.grid_rewinding = False  # dragging up to the top for that
        self.grid_rewinds = 0
        self.use_tp_items = use_tp_items  # drink a Toughness 30 when TP is short (owner rule: items yes, carats never)
        self.tp_refills = 0
        self.plan = plan
        self.readers = readers
        self.run_dir = Path(run_dir)
        self.scenario = scenario
        self.log = log
        self.started = False  # the career is under way: every look goes to the career policy
        self.pressed = resumed  # Start Career! was confirmed (by this command, before a restart when resumed)
        self.arrows = 0
        self.borrow_opens = 0
        self.borrowed = False
        self.scrolls = 0
        self.unlit = 0
        self.unsure = 0
        self.skips = 0
        self.auto_selected = False
        self.recoveries = 0

    # --- the policy ---------------------------------------------------------------------------------------------------

    def next(self, obs: Observation, ctx: BotContext) -> Step:
        if self.started:
            return self.career.next(obs, ctx)
        self.career_id = ctx.career_id
        if ctx.recovered is not None and self.picker is not None:
            # a picker edge went wrong (no effect, timeout, a restart): its state can't be trusted, so it gives up
            self._build_failed(self.picker.give_up_on_recovery(ctx.recovered).reason)
        if ctx.recovered is not None:
            self.recoveries += 1
            if self.recoveries > MAX_RECOVERIES:
                self._pause(obs, f"{ctx.recovered} ended in recovery again before the career started")
            if "borrow_scroll_down" in ctx.recovered:
                self._pause(obs, f"the Borrow Card list ended without {self.plan.borrow} ({ctx.recovered})")
        if obs.dialog is not None:
            return self._dialog(obs)
        screen = obs.screen
        if screen in IN_CAREER or (screen in (Screen.HOME, Screen.TITLE) and self.pressed):
            return self._hand_over(obs, ctx)
        if screen is Screen.LOADING:
            return Hold(1.0)
        if screen is Screen.TITLE:
            return Do("tap_title")
        if self.pressed and screen in SETUP:
            self._pause(obs, f"{screen.value} after Start Career! was confirmed: the career didn't start")
        try:
            step = self._setup(obs)
        except Unsure as e:
            return self._unsure(obs, e)
        self.unsure = 0
        return step

    def _hand_over(self, obs: Observation, ctx: BotContext) -> Step:
        if not self.pressed:
            self._pause(
                obs,
                f"{obs.screen.value} before Start Career!: a career is already running. --new-career never plays "
                "a career it didn't start; continue it with: umabot run --live --trainee CARD",
            )
        self.started = True
        self.log(f"start: the career is under way ({obs.screen.value}): the career policy plays {self.plan.card}")
        return self.career.next(obs, ctx)

    def _setup(self, obs: Observation) -> Step:
        screen = obs.screen
        if screen is Screen.HOME:
            return self._home(obs)
        if screen is Screen.SCENARIO_SELECT:
            return self._scenario(obs)
        if screen is Screen.TRAINEE_SELECT:
            return self._trainee(obs)
        if screen is Screen.LEGACY_SELECT:
            return self._legacy(obs)
        if screen is Screen.LEGACY_LIST:
            return self._legacy_list(obs)
        if screen is Screen.SUPPORT_FORMATION:
            return self._formation(obs)
        if screen is Screen.BORROW_CARD:
            return self._borrow(obs)
        if screen is Screen.OPENING:
            return self._opening(obs)
        self._pause(obs, f"career start: nothing to do on {screen.value}")

    # --- the pages ----------------------------------------------------------------------------------------------------

    def _home(self, obs: Observation) -> Step:
        if not self.readers.has(obs.frame, CAREER_IDLE):
            self._pause(
                obs,
                "Home shows a career in progress: --new-career never starts a second one "
                "(continue it with: umabot run --live --trainee CARD)",
            )
        tp = self.readers.tp(obs.frame)
        if tp < cs.TP_COST:
            if self.use_tp_items and self.tp_refills < MAX_TP_REFILLS:
                # Home's TP "+": the Recover TP list, Toughness 30's Use, its confirm (OK, one item), its result
                # (Close); the registry's item entries (config/dialogs.yaml recover_tp_*), handled on the way back to
                # Home. A list without a Toughness row, or a carat anywhere but the Carats row's icon: Escape, pause.
                self.tp_refills += 1
                self.log(f"start: TP {tp} < {cs.TP_COST}: a Toughness 30 (try {self.tp_refills})")
                return Do("open_recover_tp")
            self._pause(
                obs,
                f"TP {tp} < {cs.TP_COST}: no career started ("
                + (f"{self.tp_refills} Toughness 30 tries didn't bring it up; " if self.use_tp_items else "")
                + "carats are never used). TP comes back 1 per 10 min",
            )
        self.log(f"start: Home, TP {tp}: CAREER")
        return Do("new_career")

    def _scenario(self, obs: Observation) -> Step:
        got = self.readers.scenario(obs.frame)
        if got == self.scenario:
            # Trainee Select opens its grid anew (on the last trainee played): the search starts over (live 2026-11-22:
            # after a recovery the old drag count tapped cells of a grid shown elsewhere)
            self.grid_drags, self.grid_ups, self.grid_rewinds = 0, 0, 0
            self.grid_tried = set()
            self.grid_guessed = self.grid_topped = self.grid_rewound = self.grid_rewinding = False
            self.log(f"start: scenario {got}: Next")
            return Do("scenario_next")
        if self.arrows >= MAX_ARROWS:
            self._pause(obs, f"scenario {self.scenario} not found after {self.arrows} pages of Scenario Select")
        self.arrows += 1
        self.log(f"start: Scenario Select shows {got or 'another scenario'}, want {self.scenario}: next page")
        return Do("scenario_right")

    def _trainee(self, obs: Observation) -> Step:
        got = self.readers.trainee(obs.frame)
        if same_card(got, self.plan.card):
            self.log(f"start: trainee {got}: Next")
            return Do("trainee_next")
        at_top, at_bottom = self.readers.grid_ends(obs.frame)
        if not self.grid_topped:  # the game opens the grid on the last trainee played (live 2026-11-17)
            if not at_top and self.grid_ups < MAX_GRID_DRAGS:
                self.grid_ups += 1
                return Do("trainee_grid_up")
            if not at_top:
                self._pause(obs, f"Trainee Select: the grid stays scrolled after {self.grid_ups} drags up")
            self.grid_topped = True
        selected = self.readers.selected_cell(obs.frame)
        if selected is not None:  # she isn't the wanted trainee (read above): a tap on her cell would change nothing
            self.grid_tried.add((self.grid_drags, selected))
        if not self.grid_guessed:
            index = next((i for i, c in enumerate(self.roster) if same_card(c, self.plan.card)), None)
            if index is not None:
                row, col = divmod(index, GRID_COLS)
                if row > self.grid_drags + 1 and self.grid_drags < MAX_GRID_DRAGS and not at_bottom:
                    self.grid_drags += 1
                    return Do("trainee_grid_down")
                self.grid_guessed = True
                cell = (row - self.grid_drags) * GRID_COLS + col + 1
                if self.grid_drags <= row <= self.grid_drags + 1 and (self.grid_drags, cell) not in self.grid_tried:
                    self.grid_tried.add((self.grid_drags, cell))
                    self.log(f"start: Trainee Select shows {got!r}: {self.plan.card} at roster cell {cell}")
                    return Do(f"trainee_cell_{cell}")
            self.grid_guessed = True
        if self.grid_rewinding:
            return self._rewind(obs, at_top)
        for cell in range(1, GRID_CELLS + 1):
            if (self.grid_drags, cell) not in self.grid_tried:
                self.grid_tried.add((self.grid_drags, cell))
                return Do(f"trainee_cell_{cell}")
        if self.grid_drags < MAX_GRID_DRAGS and not at_bottom:
            self.grid_drags += 1
            return Do("trainee_grid_down")
        if not self.grid_rewound and self.grid_drags > 0:
            # nothing from the guess down (the roster file's order isn't always the grid's, live 2026-11-22): the rows
            # above were never tapped, so the search goes back to the top and down again, skipping what it tried
            self.grid_rewinding = True
            return self._rewind(obs, at_top)
        self._pause(
            obs,
            f"Trainee Select: {self.plan.card!r} not found in the grid ({self.grid_drags} drags, last shown {got!r})",
        )

    def _rewind(self, obs: Observation, at_top: bool) -> Step:
        """Drags up to the grid's top (one row a drag), then the search starts over there."""
        if not at_top:
            if self.grid_rewinds >= MAX_GRID_DRAGS:
                self._pause(obs, f"Trainee Select: the grid stays scrolled after {self.grid_rewinds} drags up")
            self.grid_rewinds += 1
            self.grid_drags = max(1, self.grid_drags - 1)  # one row up a drag; the top itself is read, not counted
            return Do("trainee_grid_up")
        self.log("start: Trainee Select: not found from the guess down; searching from the top")
        self.grid_drags, self.grid_rewound, self.grid_rewinding = 0, True, False
        return self._trainee(obs)

    def _build(self) -> BuildPicker | None:
        if not self.build_checked:
            self.build_checked = True
            plan = None
            if self.build_targets is not None:
                try:
                    plan = self.build_targets()
                except Exception as e:  # a build that can't be planned is no build
                    self._build_failed(f"no pair ({e})")
            if plan is not None:
                t1, t2 = plan.targets
                self.log(
                    f"start: build: slot 1 {t1.legacy.key} ({t1.tab} cell {t1.position}), "
                    f"slot 2 {t2.legacy.key} ({t2.tab} cell {t2.position})"
                )
                self.picker = BuildPicker(plan, self.readers, self.log)
        return self.picker

    def _build_failed(self, reason: str) -> None:
        msg = f"{self.plan.card}: build not applied: {reason}; Auto-Select instead"
        self.log(f"start: {msg}")
        self.notify(msg)
        self.picker = None
        self.force_auto = True

    def _legacy_list(self, obs: Observation) -> Step:
        picker = self.picker
        if picker is not None:
            step = on_screen(picker, obs)
            if not isinstance(step, Failed):
                return step
            self._build_failed(step.reason)
        return Do("legacy_list_back")

    def _legacy(self, obs: Observation) -> Step:
        picker = self._build()
        if picker is not None:
            step = on_screen(picker, obs)
            if not isinstance(step, Failed):
                return step
            self._build_failed(step.reason)
        if self.force_auto and not self.auto_selected:
            self.auto_selected = True
            return Do("legacy_auto_select")
        if self.guest_legacy and not self.auto_selected:
            # owner 2026-11-16: borrow a followed trainer's legacy; Auto-Select with "Include guests" picks it (monies)
            self.auto_selected = True
            self.log("start: Auto-Select with guests (a followed trainer's legacy, paid in monies, never carats)")
            return Do("legacy_auto_select")
        if not self.readers.legacy_empty(obs.frame):
            self.log("start: both legacies set: Next")
            return Do("legacy_next")
        if self.auto_selected:
            self._pause(obs, "Legacy Select is still empty after Auto-Select: choose two legacies in the game")
        self.auto_selected = True
        self.log("start: a legacy slot is empty: Auto-Select (the owner's own legacies, no guests)")
        return Do("legacy_auto_select")

    def _formation(self, obs: Observation) -> Step:
        f = obs.frame
        if self.deck is not None and not self.deck_ok:
            name = self.readers.deck_name(f)
            if cs.same_deck(name, self.deck):
                self.deck_ok = True
                self.log(f"start: Support Formation: deck {name!r} selected")
                if self.record_deck is not None and self.career_id is not None:
                    self.record_deck(self.career_id, self.deck)  # the plan's name, not the OCR text
            else:
                if any(cs.same_deck(name, seen) for seen in self.decks_seen):
                    self._pause(
                        obs,
                        f"deck {self.deck!r} is not among the decks ({', '.join(self.decks_seen)}): set it up and give "
                        "it that name in the game",
                    )
                self.decks_seen.append(name)
                self.log(f"start: deck {name!r} selected, {self.deck!r} wanted: the next deck")
                return Do("deck_next")
        if not self.borrowed:
            if self.plan.borrow is None:
                if self.readers.friend_empty(f):
                    self._pause(obs, f"the Friends slot is empty and the plan for {self.plan.card} names no borrow")
                self.borrowed = True  # filled already: kept as it is
                self.log("start: no borrow in the plan; the Friends slot is filled: kept")
            else:
                if self.borrow_opens >= MAX_BORROW_OPENS:
                    self._pause(obs, f"{self.plan.borrow} not borrowed after {self.borrow_opens} Borrow Card lists")
                self.borrow_opens += 1
                self.scrolls = 0
                self.log(f"start: Support Formation (the selected deck kept): borrow {self.plan.borrow}")
                return Do("open_borrow")
        if self.readers.friend_empty(f):
            self._pause(obs, "the Friends slot is still empty after the borrow")
        if not self.readers.start_lit(f):
            self.unlit += 1
            if self.unlit >= MAX_UNLIT:
                self._pause(obs, "Start Career! stays greyed with the Friends slot filled (an incomplete deck?)")
            return Hold(UNSURE_WAIT_S)
        self._save_deck(f)
        self.log("start: deck complete: Start Career!")
        return Do("start_career")

    def _borrow(self, obs: Observation) -> Step:
        want = self.plan.borrow
        if want is None or self.borrowed:
            return Do("borrow_close")
        rows = self.readers.borrow_rows(obs.frame)
        hits = [r for r in rows if r.lent and same_card(f"{r.title} {r.name}", want)]
        if hits:
            best = max(hits, key=lambda r: (r.level or 0, -r.index))
            self.borrowed = True
            self.log(f"start: borrow {best.title} {best.name} (Lvl {best.level or '?'}), row {best.index}")
            return Do(f"borrow_row_{best.index}")
        if self.scrolls >= MAX_SCROLLS:
            self._pause(obs, f"{want} is not on the Borrow Card list ({self.scrolls} scrolls)")
        self.scrolls += 1
        seen = ", ".join(f"{r.title} {r.name}" for r in rows) or "no readable row"
        self.log(f"start: {want} not in view ({seen}): scroll down")
        return Do("borrow_scroll_down")

    def _opening(self, obs: Observation) -> Step:
        if not self.pressed:
            self._pause(obs, "an opening scene before Start Career!")
        if self.skips >= MAX_SKIPS:
            self._pause(obs, f"still an opening scene after {self.skips} skips")
        self.skips += 1
        return Do("skip_scene")

    # --- dialogs ------------------------------------------------------------------------------------------------------

    def _dialog(self, obs: Observation) -> Step:
        assert obs.dialog is not None
        did = obs.dialog.id
        if did == "career_start_confirm":
            try:
                return self._final(obs)
            except Unsure as e:
                return self._unsure(obs, e)
        if did == "legacy_auto_select":
            return Confirm(tick=self.guest_legacy)  # "Include guests" ticked only when borrowing guests
        if did == "skip_scene_confirm":
            return Confirm()  # the navigator unticks its box first and confirms only a dialog this run opened
        self._pause(obs, f"career start: dialog {did} was not expected here")

    def _final(self, obs: Observation) -> Step:
        r = self.readers.final(obs.frame)
        if r.tab != "normal":
            self._pause(obs, f"Final Confirmation: Normal Career is not selected ({r.tab or 'unread'})")
        if r.scenario != self.scenario:
            self._pause(obs, f"Final Confirmation names {r.scenario or 'an unknown scenario'}, not {self.scenario}")
        cost = r.tp - r.tp_after
        if cost not in cs.TP_COSTS or r.tp < cost:  # 30, or 15 under a half-cost promotion (owner 2026-11-22)
            self._pause(
                obs,
                f"Final Confirmation: TP {r.tp} -> {r.tp_after}, not a {cs.TP_COST} TP start"
                " (nor a 15 TP half-cost one)",
            )
        self.pressed = True
        self.unsure = 0
        self.log(f"start: Final Confirmation: {r.scenario}, Normal Career, TP {r.tp} -> {r.tp_after}: Start Career!")
        return Confirm()

    # --- helpers ------------------------------------------------------------------------------------------------------

    def _save_deck(self, f: Frame) -> None:
        """The Support Formation frame, kept in the run folder: the simulator needs the live deck (M6 Task 2)."""
        ok, buf = cv2.imencode(".png", f.image)
        if ok:
            try:
                self.run_dir.mkdir(parents=True, exist_ok=True)
                (self.run_dir / "support_formation.png").write_bytes(buf.tobytes())
            except OSError as e:
                self.log(f"start: the Support Formation frame wasn't saved ({e})")

    def _unsure(self, obs: Observation, e: Unsure) -> Step:
        self.unsure += 1
        if self.unsure > MAX_UNSURE:
            self._pause(obs, f"career start: {e} ({MAX_UNSURE} reads in a row)")
        return Hold(UNSURE_WAIT_S)

    def _pause(self, obs: Observation, reason: str) -> NoReturn:
        pause_at(self.run_dir, obs, reason)


def owned_roster(path: Path = OWNED_JSON) -> list[str]:
    """The owner's trainees in their Trainee List order ([] when the file is missing)."""
    try:
        return [str(t["card"]) for t in json.loads(path.read_text(encoding="utf-8"))["trainees"]]
    except (OSError, ValueError, KeyError):
        return []
