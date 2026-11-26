"""The real screen graph, config/graph.yaml (plan M3, Task 6): it loads, its template taps find their buttons, and it
explains every recorded dev session (marked `replay`: needs datasets/, run with -m replay).

Golden sessions are held out: the replay tests take an explicit list of dev sessions, and `read_dev_sessions` refuses
any session sessions.json doesn't call dev before reading a label."""

from itertools import pairwise
from pathlib import Path

import cv2
import numpy as np
import pytest

from umabot.navigation.beats import (
    HIDDEN_STEPS,
    SessionLabels,
    beats_from_session,
    explain,
    graph_gaps,
    read_dev_sessions,
    unknown_runs,
)
from umabot.navigation.dialogs import DialogRegistry
from umabot.navigation.graph import REGISTRY_SCREENS, Edge, ScreenGraph, Tap, Wait
from umabot.perception.classify.screens import Screen
from umabot.perception.match.templates import TemplateLibrary, reference_gray

ROOT = Path(__file__).resolve().parents[2]
LIB = TemplateLibrary(ROOT / "assets" / "templates")
GRAPH = ScreenGraph.load(ROOT / "config" / "graph.yaml", LIB.names())
REG = DialogRegistry.load(ROOT / "config" / "dialogs.yaml", LIB.names(), log=lambda s: None)
FIXTURES = ROOT / "tests" / "fixtures"
DATASETS = ROOT / "datasets"
DEV_SESSIONS = ["dev-a", "golden-b", "golden-c", "dev-d", "golden-d"]  # all dev since their golden rounds


def test_real_graph_loads() -> None:
    path = GRAPH.path(Screen.TRAINING_PREVIEW, Screen.SKILL_LIST)
    assert path is not None and [e.id for e in path] == ["back_training", "open_skills"]


def test_needs_policy_and_commit_edges() -> None:
    career = {
        Screen.EVENT_CHOICE,
        Screen.CONCERT,
        Screen.CAREER_COMPLETE,
        Screen.RACE_DAY,
        Screen.OPENING,
        Screen.SPARKS,
    }
    # M7 dailies: no way back to the career turn; the dailies policy walks them (plan 2026-11-21-m7-dailies)
    dailies = {
        Screen.RACE_MENU,
        Screen.TT_TOP,
        Screen.TT_OPPONENTS,
        Screen.TT_MATCHUP,
        Screen.TT_RACES,
        Screen.TT_CUTIN,
    }
    dailies |= {
        Screen.TT_FINISHED,
        Screen.TT_HIGH_SCORE,
        Screen.TT_RESULT,
        Screen.TT_WINNINGS,
        Screen.TT_CLASS_PROMOTION,
    }
    dailies |= {
        Screen.DAILY_PROGRAMS,
        Screen.DAILY_RACES,
        Screen.DAILY_DIFFICULTY,
        Screen.RUNNER_SELECT,
        Screen.DAILY_LINEUP,
        Screen.DAILY_REWARDS,
    }
    dailies |= {Screen.GIFT_BOX, Screen.MISSIONS, Screen.EVENT_MISSIONS_LIST, Screen.EVENT_MISSIONS}  # Task 3
    assert GRAPH.needs_policy == frozenset(career | dailies)
    # The graph's own commits; the rest (rest, race entry, lessons, skills, concerts) commit in the registry's confirm.
    choices = {f"choose_{n}" for n in range(2, 6)} | {"choose_last"}
    race_again = {"race_again_tt", "race_again_daily"}  # M7 dailies Task 4: the next paid run is the policy's call
    assert {e.id for e in GRAPH.edges if e.commit} == {"train", "choose_top"} | choices | race_again
    # Every commit click goes through Actor.confirm (umabot-dev skill: the full carat check), and nothing else does.
    assert {e.id for e in GRAPH.edges if e.confirm} == {"train", "choose_top"} | choices | race_again


def test_the_end_of_the_career_is_reached_only_by_the_policy() -> None:  # M4 Task 12
    complete = GRAPH.edge("complete_career")
    assert (complete.src, complete.dst, complete.opens) == (
        Screen.CAREER_COMPLETE,
        (Screen.DIALOG,),
        "complete_career_confirm",
    )
    assert not complete.commit  # the commit is the registry's Finish button (Actor.confirm), reached through Confirm
    assert GRAPH.edge("career_complete_skills").dst == (Screen.SKILL_LIST,)
    assert GRAPH.edge("career_complete_lessons").dst == (Screen.LESSONS,)
    assert (
        Screen.CAREER_COMPLETE in GRAPH.edge("back_skills").dst
        and Screen.CAREER_COMPLETE in GRAPH.edge("back_lessons").dst
    )


def test_every_opened_dialog_is_registered_where_the_edge_lands() -> None:
    # An edge may also land on a screen of its own first (Recreation's partner picker); its dialog destinations must
    # be where the registry looks for the dialog it opens.
    for e in GRAPH.edges:
        if e.opens is not None:
            spec = REG.get(e.opens)
            assert set(e.dst) & REGISTRY_SCREENS <= set(spec.screens), e.id
            assert set(e.dst) & REGISTRY_SCREENS, e.id
    assert set(GRAPH.edge("recreation").dst) - REGISTRY_SCREENS == {Screen.RECREATION_PICKER}


def test_every_commit_dialog_has_an_edge_that_opens_it() -> None:
    # ... or a commit dialog whose confirm opens it (the Grand Concert's Start opens Confirm Playback)
    opened = {e.opens for e in GRAPH.edges} | {s.opens for s in REG.specs}
    assert {s.id for s in REG.specs if s.kind == "commit"} <= opened


def test_the_grand_concert_finale_path() -> None:  # live 2026-11-14, turn 72: Confirm Playback was unregistered
    start = REG.get("concert_start")
    assert start.opens == "concert_playback"
    playback = REG.get("concert_playback")
    assert (playback.kind, playback.button, playback.option, playback.checkbox) == (
        "commit",
        "ok_button",
        "concert_portrait",
        None,  # Confirm Playback has no "Do not show again"
    )
    assert set(playback.then) == {Screen.ON_STAGE, Screen.LOADING, Screen.GRAND_LIVE}
    on_stage = GRAPH.edge("on_stage")
    assert on_stage.src is Screen.ON_STAGE and on_stage.action == Tap(template="on_stage_button")
    assert not on_stage.commit and set(on_stage.dst) == {Screen.LOADING, Screen.GRAND_LIVE, Screen.RESULT}
    assert not any(e.src is Screen.ON_STAGE and e.id != "on_stage" for e in GRAPH.edges)  # never its Back
    assert [e.id for e in GRAPH.edges_from(Screen.GRAND_LIVE)] == ["grand_live_wait"]  # nothing is tapped in the live
    assert isinstance(GRAPH.edge("grand_live_wait").action, Wait)
    path = GRAPH.path(Screen.ON_STAGE, Screen.CAREER_TURN)  # recovery's way home goes through ON STAGE!, never Back
    assert path is not None and path[0].id == "on_stage"
    live = GRAPH.path(Screen.GRAND_LIVE, Screen.CAREER_TURN)
    assert live is not None and [e.id for e in live][:2] == ["grand_live_wait", "boot_wait"]


def test_after_the_career_only_confirm_next_and_close_are_tapped() -> None:
    # Sparks: Confirm only (Reroll Sparks costs TP: no edge); the result pages: Next; a REWARDS page without its Next:
    # one tap where Next shows. The popups are the registry's: Close (and the Epithet's Confirm!), nothing else.
    sparks = GRAPH.edges_from(Screen.SPARKS)
    assert [(e.id, e.action, e.opens) for e in sparks] == [
        ("keep_sparks", Tap(template="sparks_confirm"), "sparks_keep")
    ]
    assert not any(
        "reroll" in e.id or (isinstance(e.action, Tap) and e.action.template == "reroll_sparks") for e in GRAPH.edges
    )
    keep = REG.get("sparks_keep")
    assert (keep.kind, keep.button, keep.then) == ("commit", "sparks_confirm", (Screen.POPUP,))
    rewards = GRAPH.edge("rewards_next")
    assert (
        rewards.action == Tap(at=(555, 995))
        and rewards.change
        and set(rewards.dst)
        == {
            Screen.REWARDS,
            Screen.RESULT,
            Screen.LOADING,
            Screen.HOME,
        }
    )
    assert {Screen.SPARKS, Screen.REWARDS, Screen.LOADING, Screen.HOME} <= set(GRAPH.edge("result_next").dst)
    popups = {"career_summary", "rewards_collected", "career_complete_popup", "story_unlocked"}
    for did in popups:
        spec = REG.get(did)
        # Rewards Collected is a reward (it may give carats: live 2026-11-17), still Close only
        kind = "reward" if did == "rewards_collected" else "info"
        assert (spec.kind, spec.action, spec.button, spec.verified) == (kind, "tap", "close_button", True), did
    epithet = REG.get("epithet")
    assert (epithet.kind, epithet.action, epithet.button, epithet.checkbox) == (
        "info",
        "tap",
        "epithet_confirm",
        "untick",
    )
    follow = REG.get("follow_trainer")  # no frame yet: only a pause (it would change the account)
    assert (follow.kind, follow.action, follow.verified) == ("stop", "pause", False)


def test_the_way_back_to_the_turn_screen() -> None:
    plans = {s: GRAPH.path(s, Screen.CAREER_TURN) for s in (Screen.TITLE, Screen.HOME, Screen.LESSONS)}
    assert [e.id for e in plans[Screen.TITLE] or []] == ["tap_title", "boot_wait"]
    assert [e.id for e in plans[Screen.HOME] or []] == ["open_career", "resume_career"]
    assert [e.id for e in plans[Screen.LESSONS] or []] == ["back_lessons"]


# --- template taps: each one finds its button on a fixture of the screen it leaves ---------------------------------

TEMPLATE_TAPS = [e for e in GRAPH.edges if isinstance(e.action, Tap) and e.action.template is not None]


def fixtures(screen: Screen) -> list[np.ndarray]:
    """Screen fixtures, plus button fixtures: frames of a screen state the classifier fixtures don't show."""
    paths = sorted((FIXTURES / "screens" / screen.value).glob("*.png"))
    paths += sorted((FIXTURES / "buttons" / screen.value).glob("*.png"))
    out = []
    for p in paths:
        img = cv2.imread(str(p))
        assert img is not None, p
        out.append(img)
    return out


@pytest.mark.parametrize("edge", TEMPLATE_TAPS, ids=lambda e: e.id)
def test_tap_template_found_on_its_screen(edge: Edge) -> None:  # on >= 1 fixture of edge.src
    assert isinstance(edge.action, Tap) and edge.action.template is not None
    assert any(LIB.find(img, edge.action.template) for img in fixtures(edge.src))


def test_choice_row_marks_each_choice() -> None:
    # pick top = the first ("A filling soup ..."), then "A slow-cooked stew!"
    img = cv2.imread(str(FIXTURES / "screens" / "event_choice" / "dev-a-13e50cbd826e.png"))
    assert sorted(h.box[1] for h in LIB.find_all(img, "choice_row")) == [618, 729]


def test_lesson_cost_marks_each_card() -> None:  # pick top = the first lesson card
    img = cv2.imread(str(FIXTURES / "screens" / "lessons" / "fs-20261112-195207-831.png"))
    assert sorted(h.box[1] for h in LIB.find_all(img, "lesson_cost")) == [368, 598, 827]  # three cards, 230 px apart


# --- the recorded dev sessions (replay) -----------------------------------------------------------------------------


@pytest.fixture(scope="module")
def dev() -> SessionLabels:
    if not (DATASETS / "sessions.json").exists():
        pytest.skip("no datasets/")
    return read_dev_sessions(DATASETS, DEV_SESSIONS)


@pytest.mark.replay
@pytest.mark.parametrize("session", DEV_SESSIONS)
def test_recorded_sessions_have_no_graph_gaps(dev: SessionLabels, session: str) -> None:
    beats = beats_from_session(dev, session)
    assert len(beats) > 100
    assert graph_gaps(GRAPH, REG, beats) == []


@pytest.mark.replay
def test_every_hidden_step_is_needed_and_fits(dev: SessionLabels) -> None:
    """Each listed hidden step explains its pair, and without it that pair is a gap (no stale entries)."""
    found = {}
    for session in DEV_SESSIONS:
        beats = beats_from_session(dev, session)
        for a, b in pairwise(beats):
            if b.frames[0] in HIDDEN_STEPS:
                found[b.frames[0]] = (explain(GRAPH, REG, a, b), explain(GRAPH, REG, a, b, hidden={}))
    assert set(found) == set(HIDDEN_STEPS)
    for fid, (with_it, without) in found.items():
        assert with_it == f"hidden {HIDDEN_STEPS[fid]}" and without is None, fid


@pytest.mark.replay
def test_unknown_runs_are_only_uncatalogued_screens(dev: SessionLabels) -> None:
    """The M3 report lists these: uncatalogued views (Inspiration intro, the title's logos, the career's start and end)
    and dialogs the registry doesn't know yet. None sits between two turn screens."""
    for session in DEV_SESSIONS:
        beats = beats_from_session(dev, session)
        runs = unknown_runs(beats)
        assert all(b.dialog is None for b in runs)
        for i, b in enumerate(beats[1:-1], start=1):
            if b in runs:
                assert not (beats[i - 1].screen is Screen.CAREER_TURN and beats[i + 1].screen is Screen.CAREER_TURN)


# --- the template rule on every dev frame (umabot-dev skill): >= threshold on its own screens, <= 0.78 elsewhere ---

# template -> (screens it is found on, screens it may show behind: a dialog or popup over that screen, or Continue
# Career over Home). Transition frames are never counted (anything may show half drawn).
BEHIND = {"dialog", "popup", "carat_dialog"}
TEMPLATE_SCREENS = {
    "training_button": ({"career_turn"}, BEHIND),
    "skills_button": ({"career_turn", "race_day"}, BEHIND),
    "lessons_button": ({"career_turn", "race_day"}, BEHIND),
    "recreation_button": ({"career_turn"}, BEHIND),
    "infirmary_button": ({"career_turn"}, BEHIND),
    "races_button": ({"career_turn"}, BEHIND),
    "career_button": ({"home"}, {"continue_career"}),
    "resume_button": ({"continue_career"}, set()),
    "race_list_race": ({"race_list"}, BEHIND),
    "race_day_race": ({"race_day"}, BEHIND),
    "concert_button": ({"concert"}, BEHIND),
    "grand_concert_button": ({"concert"}, BEHIND),
    "concert_lessons": ({"concert"}, BEHIND),
    "skills_confirm": ({"skill_list"}, BEHIND),
    "skill_plus": ({"skill_list"}, BEHIND),  # M4.3 skill_plus_<n>: elsewhere <= 0.66 (2026-11-14, all dev sessions)
    "choice_row": ({"event_choice"}, set()),
    "lesson_cost": ({"lessons"}, BEHIND),
    # M4 Task 12: the end of the career
    "complete_career_button": ({"career_complete"}, BEHIND),
    "end_skills_button": ({"career_complete"}, BEHIND),
    "end_lessons_button": ({"career_complete"}, BEHIND),
    # the paddock's Race (watch_race); the runner list and race view have no labelled dev frame yet (dev-m4a)
    "paddock_race": ({"paddock"}, BEHIND),
}
ELSEWHERE_MAX = 0.78


def score(gray: np.ndarray, name: str) -> float:
    sx, sy, sw, sh = LIB.meta[name]["search"]
    tpl = LIB._image(name)
    return float(cv2.matchTemplate(gray[sy : sy + sh, sx : sx + sw], tpl, cv2.TM_CCOEFF_NORMED).max())


def test_template_screens_cover_every_graph_template_this_task_added() -> None:
    added = {"training_button", "skills_button", "lessons_button", "recreation_button", "infirmary_button"}
    assert added <= set(TEMPLATE_SCREENS) and set(TEMPLATE_SCREENS) <= set(LIB.names())


@pytest.mark.replay
def test_button_templates_keep_the_template_rule_on_every_dev_frame(dev: SessionLabels) -> None:
    best: dict[str, float] = dict.fromkeys(TEMPLATE_SCREENS, 0.0)
    worst_elsewhere: dict[str, tuple[float, str]] = {n: (0.0, "") for n in TEMPLATE_SCREENS}
    for rec in dev.frames():
        if not rec.verified or rec.screen in (None, "transition"):
            continue
        img = cv2.imread(str(DATASETS / rec.session / f"{rec.id}.webp"), cv2.IMREAD_COLOR)
        assert img is not None, rec.id
        gray = reference_gray(img)
        for name, (own, behind) in TEMPLATE_SCREENS.items():
            s = score(gray, name)
            if rec.screen in own:
                best[name] = max(best[name], s)
            elif rec.screen not in behind and s > worst_elsewhere[name][0]:
                worst_elsewhere[name] = (s, f"{rec.session}/{rec.id} ({rec.screen})")
    for name in TEMPLATE_SCREENS:
        assert best[name] >= LIB.meta[name]["threshold"], name
        assert worst_elsewhere[name][0] <= ELSEWHERE_MAX, (name, worst_elsewhere[name])


# Where "CAREER" is written on Home's Career button, in reference pixels (x0, y0, x1, y1), per look seen live:
# a career in progress (Maruzensky, golden-c fixture; Kitasan, dev-m3 fixture, whose chibi covers the "C") and no
# career (the plain button, dev-m3 idle fixture). A template can't cover them all: the art behind the letters changes
# with the trainee (live 2026-11-13, career_button scored 0.69 on Kitasan's Home).
CAREER_TEXT = {
    "golden-c-5e5d4b1b3318.png": (688, 913, 822, 943),
    "dev-m3-home-kitasan.png": (691, 913, 825, 943),
    "dev-m3-home-idle.png": (650, 918, 770, 950),
}


def test_open_career_taps_a_fixed_point_on_every_career_button_look() -> None:
    edge = GRAPH.edge("open_career")
    assert isinstance(edge.action, Tap) and edge.action.at is not None, "a template tap misses some trainees' buttons"
    assert edge.guard == "career_in_progress"  # the idle look is refused before the tap
    x, y = edge.action.at
    for name, (x0, y0, x1, y1) in CAREER_TEXT.items():
        assert x0 <= x <= x1 and y0 <= y <= y1, f"{name}: ({x}, {y}) is off the CAREER text"


def test_advance_event_watches_the_text_box() -> None:
    # Live 2026-11-13: a new text page moved the whole frame by 1.45 (under still_diff); the text box moved 5.9-14.3.
    edge = GRAPH.edge("advance_event")
    assert edge.change and edge.change_region == (264, 790, 580, 160)
    x, y, w, h = edge.change_region
    tap = edge.action.at if isinstance(edge.action, Tap) else None
    assert tap is not None and x <= tap[0] <= x + w and y <= tap[1] <= y + h  # the tap lands in the box it watches


def test_event_choices_and_the_effects_button() -> None:  # Task 7 (M4.1)
    top = GRAPH.edge("choose_top")
    for n in range(2, 6):
        e = GRAPH.edge(f"choose_{n}")
        assert e.action == Tap(template="choice_row", index=n)
        assert (e.src, e.dst, e.timeout_s) == (top.src, top.dst, top.timeout_s)
        assert e.commit and e.confirm and e.guard is None
    show = GRAPH.edge("show_effects")
    assert show.src is Screen.EVENT_CHOICE and show.dst == (Screen.EVENT_CHOICE,)
    assert show.action == Tap(template="effects_button") and show.change and not show.commit and not show.confirm
    assert not GRAPH.path(Screen.EVENT_CHOICE, Screen.CAREER_TURN)  # a choice is still the policy's call


def test_no_escape_after_a_race_screen_the_bot_has_not_seen() -> None:
    """Review Focus 4 / ruling 3: a lost goal race shows a screen with no frame; recovery's Escape could decline the
    retry. These two edges pause on an uncatalogued screen instead."""
    # A watched race ends on the same screens (race_skip), and starting it may show the uncatalogued landscape view.
    assert {e.id for e in GRAPH.edges if e.on_unknown == "pause"} == {
        "view_results",
        "tap_placing",
        "start_race",
        "race_skip",
        "start_race_land",  # the same two in landscape (live 2026-11-22, the laptop)
        "race_skip_land",
    }


def test_a_locked_view_results_is_refused_and_the_race_is_watched() -> None:
    # Live 2026-11-14, turn 25, G3 Shinzan Kinen: the locked View Results opened Unlock Requirements and the run paused.
    view = GRAPH.edge("view_results")
    assert (view.guard, view.arg) == ("unlocked", "lock_view_results")
    watch = GRAPH.edge("watch_race")
    # the laptop shows no Race Playback dialog: the landscape runner list comes straight after (live 2026-11-22)
    assert (watch.src, watch.dst, watch.opens) == (Screen.PADDOCK, (Screen.DIALOG, Screen.RACE_LINEUP), "race_playback")
    assert watch.action == Tap(template="paddock_race") and not watch.commit and not watch.confirm
    playback = REG.get("race_playback")
    assert set(playback.then) == {Screen.LOADING, Screen.RACE_LINEUP}
    assert Screen.RACE_LINEUP in GRAPH.edge("boot_wait").dst
    start = GRAPH.edge("start_race")
    assert (start.src, start.dst, start.action) == (
        Screen.RACE_LINEUP,
        (Screen.RACE_VIEW,),
        Tap(template="lineup_race"),
    )
    skip = GRAPH.edge("race_skip")
    assert skip.src is Screen.RACE_VIEW and skip.action == Tap(template="race_skip") and skip.change
    assert set(skip.dst) == {Screen.RACE_VIEW, Screen.RACE_PLACING, Screen.RESULT}
    path = GRAPH.path(Screen.RACE_LINEUP, Screen.CAREER_TURN)
    assert path is not None and [e.id for e in path][:2] == ["start_race", "race_skip"]


def test_the_owner_tapped_points_lie_on_the_watched_race_buttons() -> None:
    # The owner's walk (dev-m4a): Race ~(643, 990), Portrait ~(590, 458), Race! ~(553, 987), skip ~(826, 1032).
    cases = [
        ("screens/paddock/dev-m4a-b3d589efdc81.png", "paddock_race", (643, 990), (563, 960, 722, 1021)),
        ("screens/race_lineup/dev-m4a-27527600edae.png", "lineup_race", (553, 987), (435, 957, 670, 1018)),
        ("screens/race_view/dev-m4a-56cc04763b7c.png", "race_skip", (826, 1032), (797, 1003, 855, 1060)),
    ]
    for rel, name, owner, (x0, y0, x1, y1) in cases:
        img = cv2.imread(str(FIXTURES / rel))
        m = LIB.find(img, name)
        assert m is not None, rel
        cx, cy = m.center
        assert x0 <= cx <= x1 and y0 <= cy <= y1, (name, m.center)  # the tap lands on the button
        assert abs(cx - owner[0]) <= 40 and abs(cy - owner[1]) <= 20, (name, m.center)


# Fixture frames that show the "Connecting" badge (found by the template, then checked by eye: 2026-11-14).
CONNECTING_FRAMES = {
    "screens/tt_matchup/live-20261121-b39d555c8c2a.png",  # M7 dailies: the badge over a matchup
    "screens/event_missions/live-20261121-281bbaff98e5.png",  # M7 dailies: the badge over the event's missions
    "overlays/connecting/golden-c-038486924a92.png",
    "readers/training/golden-b-2bd1364e28d2.png",
    "readers/race_list/golden-d-3782439cfc25.png",  # row 2 selected, the badge up (Task 11)
    "screens/event_dialogue/golden-f-98ce0a96bcce.png",
    "screens/event_dialogue/golden-b-d7ead313e1ea.png",
    "screens/event_dialogue/golden-e-d7023aa8e967.png",
    "screens/event_dialogue/golden-c-2ea49810e686.png",
    "screens/event_choice/golden-b-a87b16389025.png",
    "screens/transition/dev-a-c758cb3c6bb2.png",
    "screens/event_dialogue/golden-b-4d3589c67416.png",
    "readers/event/golden-b-bbccaea4c21e.png",  # an event fixture (Task 10) with the badge up
}


def test_connecting_template_on_its_frames_only() -> None:  # Task 7 (M4.1), R17
    assert "connecting" in LIB.meta
    threshold = LIB.meta["connecting"]["threshold"]
    for p in sorted(FIXTURES.glob("*/*/*.png")):
        rel = p.relative_to(FIXTURES).as_posix()
        img = cv2.imread(str(p))
        assert img is not None, p
        s = score(reference_gray(img), "connecting")
        if rel in CONNECTING_FRAMES:
            assert s >= threshold and LIB.find(img, "connecting") is not None, (rel, s)
        else:
            assert s <= ELSEWHERE_MAX, (rel, s)


DAILIES = GRAPH.needs_policy - {
    Screen.EVENT_CHOICE,
    Screen.CONCERT,
    Screen.CAREER_COMPLETE,
    Screen.RACE_DAY,
    Screen.OPENING,
    Screen.SPARKS,
}
RACE_AGAIN = ("race_again_tt", "race_again_daily")


@pytest.mark.parametrize("screen", sorted(DAILIES, key=lambda s: s.value), ids=lambda s: s.value)
def test_every_dailies_screen_reaches_home_without_a_commit(screen: Screen) -> None:
    # M7 dailies Task 4: recovery from any dailies screen walks home by Back / Close / Next, never by a step that opens
    # a dialog (Items Selected spends RP or a ticket) or one that only looks like a way out through the loading screen
    path = GRAPH.path(screen, Screen.HOME)
    assert path, f"no way home from {screen.value}"
    for e in path:
        assert not e.commit and e.opens is None, (screen.value, e.id)
        assert Screen.LOADING not in e.dst, (screen.value, e.id)


def test_no_dailies_edge_lists_the_loading_screen() -> None:
    # The navigator waits through a loading screen that isn't a destination; listed, it made boot_wait look like a way
    # home from every dailies screen (tt_opponents -> pick_banner_1 -> loading -> home), though boot_wait never ends
    # on a dailies screen
    assert [e.id for e in GRAPH.edges if e.src in DAILIES and Screen.LOADING in e.dst] == []


def test_race_again_edges_are_commits() -> None:
    # Race Again starts the next paid run: only the dailies policy asks for it (path-finding never takes a commit, and
    # the navigator never swaps a missing button for one), it is sent once, and it goes through Actor.confirm. With
    # nothing left it opens the out-of-RP / out-of-tickets prompt, named so it reaches the flow (the day's done signal)
    for eid, prompt in zip(RACE_AGAIN, ("rp_restore", "ticket_purchase"), strict=True):
        e = GRAPH.edge(eid)
        assert e.commit and e.confirm and e.opens == prompt, eid
        spec = REG.get(prompt)  # answered by Navigator.cancel's tap on its safe button, never its OK / Restore
        assert (spec.kind, spec.action, spec.button) == (
            "info",
            "tap",
            "no_button" if prompt == "rp_restore" else "cancel_button",
        )


def test_race_and_lesson_buttons_check_for_their_padlock() -> None:
    # Live 2026-11-13: a locked button ignores taps; without the guard the bot read that as a hung game.
    for edge_id, lock in (("open_races", "lock_races"), ("open_lessons", "lock_lessons")):
        edge = GRAPH.edge(edge_id)
        assert (edge.guard, edge.arg) == ("unlocked", lock), edge_id


def test_choice_row_marks_the_tutorial_menu() -> None:
    # live 2026-11-14: four rows; the bottom one ("That's all, thank you.") ends the Grand Concert tutorial
    img = cv2.imread(str(FIXTURES / "menu_events" / "dev-m4a-tutorial-menu.png"))
    tops = sorted(h.box[1] for h in LIB.find_all(img, "choice_row"))
    assert len(tops) == 4 and 700 < tops[-1] < 800


def test_choice_row_marks_the_tutorial_are_you_sure() -> None:
    # live 2026-11-14: "Yep!" on top ends the tutorial, "On second thought..." (last) goes back to the menu
    img = cv2.imread(str(FIXTURES / "menu_events" / "dev-m4a-tutorial-are-you-sure.png"))
    assert len(LIB.find_all(img, "choice_row")) == 2


def test_an_event_may_end_on_the_race_list_lessons_or_the_recreation_picker() -> None:
    # live 2026-11-17 (Kitasan): advance_event ended on race_list 4 times, on lessons and on recreation_picker once
    # each; none was an arrival, so each waited out its 15 s timeout and recovery backed out (~17 s each)
    edges = ["advance_event", "choose_top", "choose_2", "choose_3", "choose_4", "choose_5"]
    for e in edges:
        dst = set(GRAPH.edge(e).dst)
        assert {"race_list", "lessons", "recreation_picker"} <= {s.value for s in dst}, e


def test_a_trainee_cell_tap_is_seen_on_the_name_plate() -> None:
    """Live 2026-11-22 (laptop, night run): picking another trainee moved the whole frame by 1.36-1.43, under still_diff
    1.5, so taps that worked were called no_effect (Tosen Jordan, Meisho Doto: recovery, a restart, the loop stopped).
    The name plate moves 49-58 for another trainee; the same trainee, re-tapped, moves it 3 at most (its shimmer)."""
    from umabot.navigation.watch import diff, region_thumb, thumb

    folder = FIXTURES / "screens" / "trainee_select"
    img = {n: cv2.imread(str(folder / f"laptop-20261122-selected-{n}.png")) for n in ("2", "3", "4-a", "4-b")}
    for cell in range(1, 11):
        edge = GRAPH.edge(f"trainee_cell_{cell}")
        assert edge.change and edge.change_region is not None and edge.change_diff is not None
        box, bar = edge.change_region, edge.change_diff
        for a, b in (("2", "3"), ("3", "4-a"), ("2", "4-b")):  # another trainee: a change
            assert diff(thumb(img[a]), thumb(img[b])) < 1.5  # why the whole frame can't tell
            assert diff(region_thumb(img[a], box), region_thumb(img[b], box)) > bar
        assert diff(region_thumb(img["4-a"], box), region_thumb(img["4-b"], box)) < bar  # the same trainee: none


def test_the_landscape_runner_list_and_race_view() -> None:
    """Live 2026-11-22 (the laptop, Tosen Jordan, Hopeful Stakes with View Results locked): no Race Playback dialog, the
    runner list and the race in landscape; recovery restarts reopened the same screen until the restart budget ran
    out. After the race the game is portrait again (the result, TROPHY WON!)."""
    start = GRAPH.edge("start_race_land")
    assert (start.src, start.dst, start.action, start.on_unknown) == (
        Screen.RACE_LINEUP,
        (Screen.RACE_VIEW,),
        Tap(template="lineup_race_land"),
        "pause",
    )
    skip = GRAPH.edge("race_skip_land")
    assert skip.src is Screen.RACE_VIEW and skip.action == Tap(template="race_skip_land") and skip.change
    assert set(skip.dst) == {Screen.RACE_VIEW, Screen.RACE_PLACING, Screen.RESULT} and skip.on_unknown == "pause"
    path = GRAPH.path(Screen.RACE_LINEUP, Screen.CAREER_TURN)  # a route through the graph keeps the portrait taps
    assert path is not None and [e.id for e in path][:2] == ["start_race", "race_skip"]


def test_a_training_or_an_event_can_end_on_a_goal_banner_or_a_paddock() -> None:
    """Live 2026-11-22 (laptop, Manhattan Cafe): a training that met the fan goal ended on GOAL COMPLETE! (a result
    screen with Next), and an event's last page went straight to a race's paddock. Neither was a listed arrival: the
    edges timed out and recovery restarted the game."""
    assert Screen.RESULT in GRAPH.edge("train").dst
    assert Screen.PADDOCK in GRAPH.edge("advance_event").dst
