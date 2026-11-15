from pathlib import Path

import cv2
import numpy as np
import pytest

from umabot.core.geometry import Rect, Viewport
from umabot.device.port import Frame
from umabot.perception.classify.screens import (
    Screen,
    advance_arrow_score,
    classify,
    inspiration_bg_score,
    load_feature_thresholds,
    load_rules,
)
from umabot.perception.match.templates import TemplateLibrary

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures" / "screens"
LIB = TemplateLibrary(ROOT / "assets" / "templates")
RULES = load_rules(ROOT / "config" / "screens.yaml")
FEATS = load_feature_thresholds(ROOT / "config" / "screens.yaml")
VP = Viewport(client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080))


def frame(img: np.ndarray) -> Frame:
    return Frame(image=img, t=1.0, viewport=VP)


def _cases():  # type: ignore[no-untyped-def]
    for folder in sorted(p for p in FIX.iterdir() if p.is_dir()):
        for img in sorted(folder.glob("*.png")):
            yield pytest.param(img, folder.name, id=f"{folder.name}-{img.stem}")


# Folders whose frames must come out UNKNOWN: `transition` (fades, splashes, half-drawn screens) and `unknown`
# (screens not catalogued yet, such as the Inspiration "GO!" screen and the Race Recommendations dialog).
NOT_A_SCREEN = {"transition", "unknown"}


@pytest.mark.parametrize("img,expected", list(_cases()))
def test_every_fixture_is_classified(img: Path, expected: str) -> None:
    g = classify(frame(cv2.imread(str(img))), LIB, RULES, FEATS)
    if expected in NOT_A_SCREEN:
        assert g.screen is Screen.UNKNOWN and g.confidence == 0.0
    else:
        assert g.screen == Screen(expected)
        assert 0.0 < g.confidence <= 1.0


def test_every_fixture_folder_is_a_screen() -> None:
    assert {p.name for p in FIX.iterdir() if p.is_dir()} <= {s.value for s in Screen}


def test_noise_is_unknown() -> None:
    noise = np.random.default_rng(0).integers(0, 255, (1080, 1920, 3), dtype=np.uint8)
    g = classify(frame(noise), LIB, RULES)
    assert g.screen is Screen.UNKNOWN and g.confidence == 0.0


def test_black_frame_is_unknown() -> None:
    assert classify(frame(np.zeros((1080, 1920, 3), np.uint8)), LIB, RULES).screen is Screen.UNKNOWN


def test_painted_anchor_is_unknown() -> None:  # a turn screen mid-transition: Rest button not drawn yet
    img = cv2.imread(str(sorted((FIX / "career_turn").glob("*.png"))[0])).copy()
    img[790:890, 270:430] = 200
    assert classify(frame(img), LIB, RULES).screen is Screen.UNKNOWN


def test_popup_over_turn_is_popup() -> None:  # Review Focus 1
    turn = cv2.imread(str(sorted((FIX / "career_turn").glob("fs-*.png"))[0])).astype(np.float32)
    popup = cv2.imread(str(sorted((FIX / "popup").glob("*.png"))[0]))
    img = (turn * 0.6).astype(np.uint8)  # the game dims what is behind a dialog
    img[740:808, 430:676] = popup[740:808, 430:676]  # the dialog's Close button (at y 745 in this fixture)
    assert classify(frame(img), LIB, RULES).screen is Screen.POPUP


def test_carat_dialog_is_confident_despite_close_button() -> None:
    img = cv2.imread(str(sorted((FIX / "carat_dialog").glob("*.png"))[0]))
    g = classify(frame(img), LIB, RULES)
    assert g.screen is Screen.CARAT_DIALOG and g.confidence > 0.3


def test_carat_rule_is_first(tmp_path: Path) -> None:
    p = tmp_path / "s.yaml"
    p.write_text("rules:\n  - {screen: home, need: [home_team_rank]}\n  - {screen: carat_dialog, need: [carat_icon]}\n")
    with pytest.raises(ValueError, match="carat_dialog"):
        load_rules(p)


def test_unknown_screen_name_rejected(tmp_path: Path) -> None:
    p = tmp_path / "s.yaml"
    p.write_text("rules:\n  - {screen: carat_dialog, need: [carat_icon]}\n  - {screen: hoem, need: [x]}\n")
    with pytest.raises(ValueError):
        load_rules(p)


def fixture(folder: str, name: str) -> np.ndarray:
    img = cv2.imread(str(FIX / folder / f"{name}.png"))
    assert img is not None, f"{folder}/{name}.png"
    return img


def screen_of(img: np.ndarray) -> Screen:
    return classify(frame(img), LIB, RULES, FEATS).screen


def test_summer_camp_turn_is_career_turn_by_rest_and_recreation() -> None:  # golden-b round 1: 8 frames unknown
    img = fixture("career_turn", "golden-b-6a1713417569")
    assert screen_of(img) is Screen.CAREER_TURN
    img[790:890, 270:430] = 200  # Rest & Recreation not drawn yet
    assert screen_of(img) is Screen.UNKNOWN


def test_race_result_with_watch_concert_is_result() -> None:  # the Next button bounces; Watch Concert stays put
    img = fixture("result", "golden-b-1d0c8e01e32d")
    assert screen_of(img) is Screen.RESULT
    img[1000:1045, 340:510] = 230
    assert screen_of(img) is Screen.RESULT  # the Next label beside it, when caught still
    img[1005:1040, 640:720] = 230
    assert screen_of(img) is Screen.UNKNOWN


def test_race_list_without_header_text_is_found_by_predictions() -> None:  # the header label slides in late
    img = fixture("race_list", "golden-b-51f5615aca40")
    assert screen_of(img) is Screen.RACE_LIST
    img[890:930, 300:420] = 230
    assert screen_of(img) is Screen.UNKNOWN


def test_race_list_header_alone_is_not_race_list() -> None:  # the header changes before the list is drawn
    assert screen_of(fixture("transition", "dev-a-c758cb3c6bb2")) is Screen.UNKNOWN


def test_concert_countdown_splash_is_not_a_screen() -> None:  # "Concert in 5 turns" over a race-day screen
    img = fixture("transition", "golden-b-85751cff765d")
    assert screen_of(img) is Screen.UNKNOWN
    img[495:600, 255:495] = cv2.imread(str(FIX / "race_day" / "golden-b-6f474be58dff.png"))[495:600, 255:495]
    assert screen_of(img) is Screen.RACE_DAY  # the splash is the only thing holding it back


def test_glowing_race_day_banner_is_race_day() -> None:  # the old template's background scored 0.64 here
    assert screen_of(fixture("race_day", "golden-b-6f474be58dff")) is Screen.RACE_DAY


def test_faded_tap_prompt_is_race_placing() -> None:  # TAP blinks; caught half-faded
    assert screen_of(fixture("race_placing", "golden-b-d65ba0960e26")) is Screen.RACE_PLACING


def test_inspiration_event_is_event_dialogue() -> None:  # no header and no banner on the Inspiration screens
    img = fixture("event_dialogue", "golden-b-58f705715027")
    assert inspiration_bg_score(img) > 0.8
    assert screen_of(img) is Screen.EVENT_DIALOGUE
    img[790:960, 262:850] = 120  # text box not drawn yet
    assert screen_of(img) is Screen.UNKNOWN


def test_inspiration_background_is_not_found_on_other_screens() -> None:
    for folder in ("career_turn", "result", "unknown", "event_choice", "skill_list", "loading"):
        for p in sorted((FIX / folder).glob("*.png")):
            assert inspiration_bg_score(cv2.imread(str(p))) < 0.3, p.name


def test_event_on_dark_scene_is_found_by_its_header() -> None:  # the old header template included background rows
    assert screen_of(fixture("event_dialogue", "golden-b-d7ead313e1ea")) is Screen.EVENT_DIALOGUE
    assert screen_of(fixture("event_choice", "golden-b-a87b16389025")) is Screen.EVENT_CHOICE


def test_training_event_on_training_header_is_event_dialogue() -> None:
    assert screen_of(fixture("event_dialogue", "golden-b-cb8c764c9bbd")) is Screen.EVENT_DIALOGUE


def test_trainee_event_without_header_text_is_event_dialogue() -> None:
    img = fixture("event_dialogue", "golden-b-4d3589c67416")
    assert screen_of(img) is Screen.EVENT_DIALOGUE
    img[160:210, 220:380] = 230  # the "Trainee Event" banner label
    assert screen_of(img) is Screen.EVENT_DIALOGUE  # the line waits for its tap: the advance arrow (round 5)
    img[935:1000, 735:810] = 245
    assert screen_of(img) is Screen.UNKNOWN


def test_racing_carnival_home_is_home_by_its_tab_bar() -> None:  # golden-c round 2: the team-rank anchor 0.73
    img = fixture("home", "golden-c-5e5d4b1b3318")
    assert screen_of(img) is Screen.HOME
    img[1040:1070, 515:590] = 230  # the selected "Home" tab label
    assert screen_of(img) is Screen.UNKNOWN


def test_home_crossfading_with_now_loading_is_not_home() -> None:  # "Now Loading" ghosted over the Scout tab
    assert screen_of(fixture("transition", "dev-d-8218cee65da7")) is Screen.UNKNOWN


def test_continue_career_over_home_is_confident() -> None:  # the dialog opens over Home; its tab bar shows through
    img = fixture("continue_career", "dev-a-5cbccb14131f")
    assert LIB.find(img, "scout_tab") and LIB.find(img, "home_tab")  # Home is matched too ...
    g = classify(frame(img), LIB, RULES, FEATS)
    assert g.screen is Screen.CONTINUE_CAREER
    assert not any(k.startswith("ambiguous_with") for k in g.scores)  # ... and expected


def test_landscape_now_loading_is_loading() -> None:  # golden-c round 2: the loading screen can fill the window
    img = fixture("loading", "golden-c-5593cb2e04c1")
    assert screen_of(img) is Screen.LOADING
    img[980:1045, 1480:1740] = 255
    assert screen_of(img) is Screen.UNKNOWN


def test_support_event_before_the_header_is_drawn_is_event_dialogue() -> None:  # golden-c round 2 (Connecting)
    img = fixture("event_dialogue", "golden-c-2ea49810e686")
    assert screen_of(img) is Screen.EVENT_DIALOGUE
    img[165:200, 240:410] = 120  # the "Support Card Event" banner label
    assert screen_of(img) is Screen.EVENT_DIALOGUE  # the line waits for its tap: the advance arrow (round 5)
    img[935:1000, 735:810] = 245
    assert screen_of(img) is Screen.UNKNOWN


def test_race_result_with_the_chibi_next_button_is_result() -> None:  # dev-d: URA Finale races have no concert
    img = fixture("result", "dev-d-ccca4ff88869")
    assert screen_of(img) is Screen.RESULT
    img[1005:1040, 510:600] = 120  # the button's "Next" label
    assert screen_of(img) is Screen.UNKNOWN


def test_skill_list_before_the_list_is_drawn_is_not_skill_list() -> None:  # header and portrait, no list yet
    assert screen_of(fixture("transition", "golden-b-1b38a891bb1f")) is Screen.UNKNOWN
    for p in sorted((FIX / "skill_list").glob("*.png")):
        assert screen_of(cv2.imread(str(p))) is Screen.SKILL_LIST, p.name


# --- golden round 3 (golden-d, now dev) ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "folder,name,without_back",
    [
        ("scenario_select", "golden-d-2bef5bd1b534", Screen.RESULT),  # Back + a big green Next
        ("support_formation", "golden-d-19cfa3adc5bc", Screen.HOME),  # Back + Start Career!, the Home tab bar below
    ],
)
def test_career_setup_pages_are_not_home_or_result(folder: str, name: str, without_back: Screen) -> None:
    img = fixture(folder, name)  # never acted on as Home or a result
    assert screen_of(img) is Screen(folder)
    img[884:938, 172:258] = 255  # their Back button (bottom left) is what holds both back
    assert screen_of(img) is without_back


@pytest.mark.parametrize(
    "folder,name,anchor",
    [
        ("scenario_select", "golden-d-2bef5bd1b534", (665, 110, 140, 20)),  # "Scenario Record"
        ("trainee_select", "golden-d-2ca73a7ec2bd", (640, 340, 90, 22)),  # "Career Info"
        ("legacy_select", "golden-d-284267f8b75d", (282, 552, 60, 18)),  # "Legacy 1"
        ("support_formation", "golden-d-6f3b6e95c01b", (848, 898, 54, 24)),  # "Perks"
        ("borrow_card", "golden-d-f2eeef5e8690", (487, 44, 130, 20)),  # "Borrow Card" (a popup without it)
        ("opening", "golden-d-7689a879ebb2", (290, 845, 160, 14)),  # the rule under the speaker's name
    ],
)
def test_career_setup_pages_need_their_own_label(folder: str, name: str, anchor: tuple[int, int, int, int]) -> None:
    img = fixture(folder, name)
    assert screen_of(img) is Screen(folder)
    x, y, w, h = anchor
    img[y : y + h, x : x + w] = img[y - 2 * h : y - h, x : x + w]  # paint the label over with what is above it
    assert screen_of(img) is not Screen(folder)


def test_downloading_screen_is_loading() -> None:  # white screen, "Downloading NN%" bottom left
    img = fixture("loading", "golden-d-90e68ad41582")
    assert screen_of(img) is Screen.LOADING
    img[985:1017, 170:312] = 255
    assert screen_of(img) is Screen.UNKNOWN


def test_small_now_loading_over_a_dimmed_screen_is_loading() -> None:  # the Quick and menu buttons cover its ends
    img = fixture("loading", "golden-d-a09579d92adc")
    assert screen_of(img) is Screen.LOADING
    img[1025:1062, 770:862] = img[1000:1037, 770:862]  # the visible "Loadin" covered with the dimmed scene above it
    assert screen_of(img) is Screen.UNKNOWN


def test_choices_without_effects_are_event_choice() -> None:  # a tutorial event: no Effects button, Log panel
    img = fixture("event_choice", "golden-d-4db37ad8bce5")
    assert screen_of(img) is Screen.EVENT_CHOICE
    img[620:668, 268:318] = 255  # one choice bar left: dev labels that "transition" (13 frames), so not a screen
    assert screen_of(img) is Screen.UNKNOWN


# --- golden round 4 (golden-e, now dev) ---------------------------------------------------------------------------
# Uncatalogued screens that carry a known screen's only anchor: the Login Bonus pages have the concert's fast-forward
# button, the Uma Outing bonus has TAP where a race placing has it. Each rule now needs a second, positive anchor.


@pytest.mark.parametrize("name", ["golden-e-b7197c41be78", "golden-e-73804fa855b7"])
def test_login_bonus_pages_are_not_concert_live(name: str) -> None:  # the same fast-forward button, bottom right
    img = fixture("unknown", name)
    assert LIB.find(img, "concert_ff") is not None
    assert screen_of(img) is Screen.UNKNOWN


def test_concert_live_needs_its_title() -> None:  # "<n> Concert" on the music-staff band at the top
    img = fixture("concert_live", "dev-a-7724fe060052")
    assert screen_of(img) is Screen.CONCERT_LIVE
    img[30:100, 470:620] = img[30:100, 469:470]  # the "Con" of "Concert" smeared out
    assert screen_of(img) is Screen.UNKNOWN


def test_uma_outing_bonus_is_not_race_placing() -> None:  # TAP where a race placing shows it, over the dimmed Home
    img = fixture("unknown", "golden-e-d41f8c625850")
    assert LIB.find(img, "tap_prompt") is not None
    assert screen_of(img) is Screen.UNKNOWN


def test_race_placing_needs_the_race_result_behind_it() -> None:  # the dimmed result's Attribute / Skills tabs
    img = fixture("race_placing", "dev-a-9c3fd615ec52")
    assert screen_of(img) is Screen.RACE_PLACING
    img[105:150, 750:910] = img[105:150, 749:750]
    assert screen_of(img) is Screen.UNKNOWN


# --- after golden round 5 (golden-f, now dev): the event-frame convention -------------------------------------------
# The advance arrow under the text box's right end is the game's own "tap to go on": a still, opaque text box with
# its line drawn and the arrow is event_dialogue whatever the header and banner are doing (they fade in over the first
# line, and an Inspiration's chrome hides before its statue line). Lessons' LEARNED splashes have no arrow and go back
# to Lessons by themselves; a dimmed scene with a greyed box is mid-animation. Both stay transition (not a screen).

ARROW_EVENTS = [
    "golden-f-98ce0a96bcce",  # pre-race event: no Career header yet, banner without its "Trainee Event" label
    "golden-e-06ad310a34dd",  # practice-review line: no header, no banner
    "golden-e-d7023aa8e967",  # pre-race event, label faded; the green arrow over green grass
    "golden-b-43f8e5452d84",  # Inspiration statue line, chrome fading out; orange arrow
]


@pytest.mark.parametrize("name", ARROW_EVENTS)
def test_event_line_waiting_for_its_tap_is_event_dialogue(name: str) -> None:
    img = fixture("event_dialogue", name)
    assert advance_arrow_score(img) >= FEATS["advance_arrow"]
    assert screen_of(img) is Screen.EVENT_DIALOGUE


@pytest.mark.parametrize("name", ARROW_EVENTS)
def test_without_its_arrow_the_line_is_not_a_screen(name: str) -> None:  # the arrow is the positive anchor
    img = fixture("event_dialogue", name)
    img[935:1000, 735:810] = 245  # the arrow painted out with the box's white
    assert advance_arrow_score(img) == 0.0
    assert screen_of(img) is Screen.UNKNOWN


@pytest.mark.parametrize("name", ["golden-e-febd44dd7e45", "golden-f-ed8c85c22ec8"])
def test_lessons_splash_and_dimmed_line_are_not_a_screen(name: str) -> None:  # SONG LEARNED; greyed box after a choice
    assert screen_of(fixture("transition", name)) is Screen.UNKNOWN


def test_advance_arrow_is_not_found_off_event_screens() -> None:
    for folder in sorted(p for p in FIX.iterdir() if p.is_dir()):
        if folder.name in ("event_dialogue", "event_choice", "transition", "unknown"):
            continue
        for p in sorted(folder.glob("*.png")):
            assert advance_arrow_score(cv2.imread(str(p))) < 0.3, p.name


def test_two_rules_for_the_same_screen_do_not_halve_confidence() -> None:
    g = classify(frame(fixture("race_list", "dev-a-864c3dbbe5eb")), LIB, RULES, FEATS)  # header and Predictions
    assert g.screen is Screen.RACE_LIST
    assert g.confidence > 0.5
    assert not any(k.startswith("ambiguous_with") for k in g.scores)


class _Spy(TemplateLibrary):
    """Records what classify asks the library for."""

    def __init__(self, directory: Path) -> None:
        super().__init__(directory)
        self.exact: list[str] = []
        self.dims: set[int] = set()

    def find(self, frame: np.ndarray, name: str, search=None, exclude=None):  # type: ignore[no-untyped-def]
        self.exact.append(name)
        self.dims.add(frame.ndim)
        return super().find(frame, name, search, exclude)

    def find_fast(self, frame: np.ndarray, name: str):  # type: ignore[no-untyped-def]
        self.dims.add(frame.ndim)
        return super().find_fast(frame, name)


def test_classify_searches_the_full_view_anchors_coarse_to_fine() -> None:  # ~100 ms of exact search per frame
    lib = _Spy(ROOT / "assets" / "templates")
    g = classify(frame(fixture("dialog", "dev-a-2f7ee819c449")), lib, RULES, FEATS)
    assert g.screen is Screen.DIALOG
    assert not {"carat_icon", "close_button", "cancel_button"} & set(lib.exact)
    assert lib.dims == {2}  # one grey reference frame for every template


class _Exact(TemplateLibrary):
    def find_fast(self, frame: np.ndarray, name: str):  # type: ignore[no-untyped-def]
        return self.find(frame, name)


EXACT = _Exact(ROOT / "assets" / "templates")


@pytest.mark.parametrize("img,expected", list(_cases()))
def test_classify_is_the_same_with_the_exact_search(img: Path, expected: str) -> None:
    f = frame(cv2.imread(str(img)))
    fast, exact = classify(f, LIB, RULES, FEATS), classify(f, EXACT, RULES, FEATS)
    assert fast.screen == exact.screen
    assert fast.confidence == pytest.approx(exact.confidence, abs=0.02)


def test_career_complete_classified() -> None:  # M4 Task 12: dev-d a46490c89878 (skill points left) and eddeaf7e0af5
    for name in ("dev-d-a46490c89878", "dev-d-eddeaf7e0af5"):
        g = classify(frame(fixture("career_complete", name)), LIB, RULES, FEATS)
        assert g.screen is Screen.CAREER_COMPLETE and g.confidence > 0.3, name


def test_career_complete_needs_its_button_and_not_the_dimmed_screen_behind_a_dialog() -> None:
    turn = fixture("career_complete", "dev-d-a46490c89878")
    turn[790:960, 270:830] = 200  # the three buttons not drawn yet
    assert screen_of(turn) is Screen.UNKNOWN
    confirm = cv2.imread(
        str(ROOT / "tests" / "fixtures" / "dialogs" / "complete_career_confirm" / "dev-d-ccb81a3eb878.png")
    )
    assert screen_of(confirm) is Screen.DIALOG  # the dimmed screen behind the Finish dialog is not Career complete


def test_the_career_rank_screen_is_a_result() -> None:  # the Next button: the policy reads the rank, then is done
    assert screen_of(fixture("result", "dev-d-494168f9d1fc")) is Screen.RESULT


# --- a race watched because View Results is locked (live 2026-11-14, dev-m4a) ---------------------------------------

DIALOGS = ROOT / "tests" / "fixtures" / "dialogs"


def dialog_fixture(dialog_id: str, name: str) -> np.ndarray:
    img = cv2.imread(str(DIALOGS / dialog_id / f"{name}.png"))
    assert img is not None, f"{dialog_id}/{name}.png"
    return img


def test_a_locked_view_results_is_still_the_paddock() -> None:
    for name in ("dev-m4a-b3d589efdc81", "golden-f-5562b32d101d"):
        img = fixture("paddock", name)
        assert LIB.find(img, "lock_view_results") is not None, name
        assert screen_of(img) is Screen.PADDOCK, name


def test_the_runner_list_needs_its_race_button() -> None:
    img = fixture("race_lineup", "dev-m4a-27527600edae")
    assert screen_of(img) is Screen.RACE_LINEUP
    img[960:1015, 440:670] = 120  # Race! not drawn yet
    assert screen_of(img) is Screen.UNKNOWN


def test_the_race_view_is_known_by_its_photo_button_even_while_skip_is_hidden() -> None:
    gate = fixture("race_view", "dev-m4a-bd070fae770e")  # the gate opening: no skip button
    assert LIB.find(gate, "race_skip") is None
    assert screen_of(gate) is Screen.RACE_VIEW
    gate[1000:1060, 722:785] = 90  # the Photo button
    assert screen_of(gate) is Screen.UNKNOWN


def test_the_trophy_won_popup_is_a_popup_not_a_carat_dialog() -> None:
    # It GIVES carats (First Win: Carats x30): the carat icon shows as a reward. Only the TROPHY WON! lettering at its
    # place keeps the first rule from calling it a carat dialog; the registry and the Actor check the rest.
    img = dialog_fixture("trophy_won", "dev-m4a-cbaa83e63e45")
    assert LIB.find(img, "carat_icon") is not None
    assert screen_of(img) is Screen.POPUP
    img[230:295, 360:790] = 120  # without the lettering it is a carat dialog again
    assert screen_of(img) is Screen.CARAT_DIALOG


def test_the_unlock_requirements_and_race_playback_dialogs() -> None:
    assert screen_of(dialog_fixture("unlock_requirements", "dev-m4a-1eeb44347a9b")) is Screen.POPUP
    assert screen_of(dialog_fixture("race_playback", "dev-m4a-3253e1c4aa5b")) is Screen.DIALOG


# --- Recreation's partner picker (AkiraVD/uma-autoplay frames, MIT; tests/fixtures/README.md) ------------------------


def test_recreation_picker_needs_its_trainee_row() -> None:
    img = fixture("recreation_picker", "akiravd-panel_riko_step3")
    assert screen_of(img) is Screen.RECREATION_PICKER
    img[488:514, 650:812] = 255  # the "Trainee Umamusume" tag not drawn yet: a plain dialog (the registry's to name)
    assert screen_of(img) is Screen.DIALOG


def test_recreation_confirm_is_never_the_picker() -> None:
    # "Go on a fun outing?" opens over the picker (AkiraVD core/execute.py): its OK keeps it a dialog
    confirm = cv2.imread(str(ROOT / "tests" / "fixtures" / "dialogs" / "recreation_confirm" / "dev-a-39b19a3cf03b.png"))
    picker = fixture("recreation_picker", "akiravd-panel_riko_step3")
    img = picker.copy()
    img[640:760, 280:830] = confirm[640:760, 280:830]  # the confirm's button row (Cancel and OK) over the picker
    assert screen_of(img) is Screen.DIALOG


# --- the Grand Concert finale (live 2026-11-14, dev-m4a) and the screens after Finish (dev-d) -------------------------


def test_on_stage_needs_its_button() -> None:
    img = fixture("on_stage", "dev-m4a-72d5744ea662")
    img[560:680, 460:640] = 120  # the ON STAGE! lettering
    assert screen_of(img) is Screen.UNKNOWN


def test_the_grand_concert_live_is_known_by_its_photo_button() -> None:
    img = fixture("grand_live", "dev-m4a-889a657982f6")  # the stage and a lyric line; no skip, no fast-forward
    assert LIB.find(img, "concert_ff") is None and LIB.find(img, "race_photo") is None
    img[995:1065, 790:870] = 0  # the Photo button
    assert screen_of(img) is Screen.UNKNOWN


def test_the_sparks_screen_needs_both_its_buttons() -> None:
    img = fixture("sparks", "dev-d-2b9653a7a158")
    no_reroll = img.copy()
    no_reroll[955:1010, 330:520] = 255
    assert screen_of(no_reroll) is Screen.UNKNOWN
    no_confirm = img.copy()
    no_confirm[965:1015, 620:750] = 120
    assert screen_of(no_confirm) is Screen.UNKNOWN


def test_the_keep_sparks_confirm_is_a_dialog_over_the_sparks() -> None:
    assert screen_of(dialog_fixture("sparks_keep", "dev-d-8bfee3ed1309")) is Screen.DIALOG


def test_a_rewards_page_is_a_result_once_its_next_shows() -> None:
    assert screen_of(fixture("rewards", "dev-d-7fa15e4ec27d")) is Screen.REWARDS  # counters running: no Next
    assert screen_of(fixture("result", "dev-d-f2b74a481daf")) is Screen.RESULT  # the same page with its Next
    img = fixture("rewards", "dev-d-7fa15e4ec27d")
    img[10:100, 340:760] = 200  # the REWARDS lettering
    assert screen_of(img) is Screen.UNKNOWN


def test_the_epithet_dialog_is_no_screen_of_its_own() -> None:  # the registry names it on an unknown frame
    assert screen_of(dialog_fixture("epithet", "dev-d-57cb98bff1cf")) is Screen.UNKNOWN
