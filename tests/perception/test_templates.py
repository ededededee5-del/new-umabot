# Ported from the first build (tests/vision/test_templates.py).
import tomllib
from pathlib import Path

import cv2
import numpy as np
import pytest

from umabot.perception.match.templates import Match, TemplateLibrary, to_reference

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests" / "fixtures" / "screens"
LIB = ROOT / "assets" / "templates"

SETUP_PAGES = ("scenario_select", "trainee_select", "legacy_select", "legacy_list", "support_formation")
# M7 dailies (live 2026-11-21): the Race tab and the Team Trials pages that carry the header bar (TP, team rank, the
# tab bar) and Back; the dailies rules sit above home/result in config/screens.yaml
TT_BARS = ("race_menu", "tt_top", "tt_opponents")
# M7 Task 2, daily races: the pages under the same header bar and tab bar (Daily Programs also shows the TP logo)
DAILY_BARS = ("daily_programs", "daily_races", "daily_difficulty", "runner_select")
# template name -> the fixture folders it may match (it must match at least one frame of each, and nothing elsewhere).
# The `transition` folder holds frames caught mid-animation: any anchor may show there half-drawn, so a match in it is
# never a failure; list `transition` only for an anchor that exists to recognise one (a splash used as a forbid).
EXPECTED = {
    # on_stage: the Grand Concert's ON STAGE! scene has the same Back (never tapped: it returns to the dialog)
    # dailies: the daily race's line-up (with Next) and its paddock show the same Back
    "back_button": {"lessons", "race_list", "skill_list", "training_preview", "on_stage", "daily_lineup", "paddock"},
    "bond_max": {"training_preview"},  # only frames with a maxed card in the first slot
    "cancel_button": {"continue_career", "dialog", "recreation_picker"},
    "carat_icon": {"carat_dialog"},
    "career_rank_header": {"result"},  # the Career Rank screen (M4 Task 12)
    "choices_title": {"event_choice"},
    # dailies: the gift box's Close and the Event Missions list's
    "close_button": {"carat_dialog", "popup", "borrow_card", "gift_box", "event_missions_list"},
    "complete_career_button": {"career_complete"},
    "concert_ff": {"concert_live", "unknown"},  # unknown: the Login Bonus pages (same fast-forward button)
    "concert_success": {"result"},  # a concert result banner (plain SUCCESS)
    "concert_in": {"transition"},  # the "Concert in N turns" splash over a turn or race-day screen
    "connecting": set(),  # the "Connecting" badge: found only on tests/fixtures/overlays (M4 Task 7; was missing here)
    "continue_career_title": {"continue_career"},
    "effects_button": {"event_choice"},
    "end_lessons_button": {"career_complete"},
    "end_skills_button": {"career_complete"},
    "finish_button": set(),  # only on the Complete Career confirm (tests/fixtures/dialogs)
    # Recover TP (live 2026-11-15): the header's TP logo (Home and the setup pages; continue_career opens over Home);
    # the list's Toughness 30 row (the 2026-11-12 Recover TP captures in carat_dialog); the item confirm (dialogs only)
    "tp_header": {"home", "continue_career", *SETUP_PAGES, *TT_BARS, "daily_programs"},
    "tp_item_row": {"carat_dialog"},
    "tp_item_confirm": set(),
    "tp_list_title": {"carat_dialog"},  # the list's own title and its Toughness row's Use (security review anchors)
    "tp_use": {"carat_dialog"},
    "tp_used_line": set(),
    "try_again_button": set(),  # the lost-goal-race retry offer (tests/fixtures/dialogs/goal_failed only)
    "no_races_text": {"race_list"},  # the empty list (live-20261116-170324-no-races only)
    "to_home_button": set(),  # Career Complete's second form (tests/fixtures/dialogs/career_complete_home only)
    "goal_splash": set(),  # the "Turns to Reach Goal" splash: only in tests/fixtures/dialogs
    "outing_bonus": {"unknown"},  # the Uma Outing login page (golden-e d41f8c625850 in screens/unknown)
    "login_bonus": {"unknown"},  # daily Login Bonus pages (golden-e; live ones in fixtures/dialogs)
    "all_rewards_earned": set(),  # its popup (tests/fixtures/dialogs/all_rewards_earned only)
    "event_banner": {"event_choice", "event_dialogue"},  # support-card events only
    "gain_plus": {"training_preview"},
    # The same red '!' marks a facility with a hint and a turn-screen button when something is new (race_day fixture,
    # the summer-camp Training button).
    "hint_badge": {"training_preview", "race_day", "career_turn"},
    "hint_card": {"training_preview"},  # only frames where the selected facility's card has a hint
    "hdr_career": {"career_turn", "event_choice", "event_dialogue", "race_day"},
    "hdr_concert": {"concert"},
    "hdr_learn": {"skill_list"},
    "hdr_lessons": {"lessons"},
    "hdr_race_list": {"race_list"},
    "hdr_training": {"training_preview", "event_dialogue"},  # an event during training keeps the Training header
    "infirmary_off": {"career_turn"},
    "infirmary_off_summer": {"career_turn"},  # summer-camp turn screen only
    # The Home screen's team-rank badge and bottom tab bar; the Continue Career dialog opens over Home, lightly dimmed;
    # the career-setup pages carry them too (home forbids their Back button, setup_back).
    "home_team_rank": {"home", "continue_career", *SETUP_PAGES, "tt_top"},
    "home_tab": {"home", "continue_career", *SETUP_PAGES, "missions"},  # Missions opens from Home with its tab lit
    "scout_tab": {
        "home",
        "continue_career",
        *SETUP_PAGES,
        *TT_BARS,
        "tt_matchup",
        *DAILY_BARS,
        "missions",
        "event_missions",
    },
    # E3 (2026-12-13): the Scout label in a windowed game (1291x726 scaled up); event_missions: one Event Missions page
    # scores 0.958 (its own rules sit above home in config/screens.yaml)
    "scout_tab_win": {"home", "event_missions"},
    "menu_button": {
        "career_turn",
        "concert",
        "event_choice",
        "event_dialogue",
        "lessons",
        "race_day",
        "race_list",
        "skill_list",
        "training_preview",
        "unknown",  # the Race Recommendations dialog
        "on_stage",  # the Grand Concert's ON STAGE! scene (with the Skip / Quick bar)
    },
    # the career-setup pages' Next too (result forbids setup_back); Trainee Select's one frame has it under a sparkle,
    # an empty Legacy Select greys it
    # dailies: Team Trials matchup, Race Finished, Winnings and Class Promotion use the same green Next
    "next_button": {
        "result",
        "scenario_select",
        "legacy_select",
        "trainee_select",
        "tt_matchup",
        "tt_finished",
        "tt_winnings",
        "tt_class_promotion",
        "daily_lineup",  # the daily race's runner list (Next opens Items Selected)
    },
    "next_chibi": {
        "result",
        "tt_result",
        "daily_rewards",
    },  # the after-race Next with the trainee's chibi (alone, or beside Watch Concert)
    "now_loading": {"loading"},
    "now_loading_wide": {"loading"},  # the loading screen filling the whole window (landscape)
    "predictions": {"race_list"},
    "race_day": {"race_day"},
    "rest_button": {"career_turn"},
    "rest_rec_button": {"career_turn"},  # summer camp: "Rest & Recreation" replaces Rest
    "skill_reset": {"skill_list"},  # the Reset button under the skill list
    "skill_plus": {"skill_list"},  # a row's bright '+' (M4.3)
    "skill_obtained": {"skill_list"},  # a learned or ticked row's "Obtained" tag (M4.3)
    "tap_prompt": {"race_placing", "unknown", "tt_cutin"},  # unknown: the Uma Outing bonus shows TAP in the same place
    "title_criware": {"title"},
    "trainee_event": {"event_choice", "event_dialogue"},
    "view_results": {"paddock"},
    "watch_concert": {"result"},  # Grand Concert race result: Watch Concert beside Next
    # M3 Task 5, dialog registry: buttons and the checkbox. The race entry, concert, lesson and skill confirms have no
    # screen fixture; tests/navigation/test_dialogs.py finds each button on its tests/fixtures/dialogs/ frame.
    "ok_button": {"dialog"},  # the Rest and Recreation confirms
    "race_button": set(),
    "title_screen_button": set(),  # the Session Error dialog (tests/fixtures/dialogs/session_error)
    "retry_button": set(),  # the Connection Error dialog (tests/fixtures/dialogs/connection_error)
    "download_ok_button": set(),  # Data Download over the title screen (tests/fixtures/dialogs/data_download)
    "rewards_collected_title": {"popup"},  # the Rewards Collected popup (tests/fixtures/dialogs/rewards_collected)
    "start_button": set(),
    "learn_button": set(),
    "go_button": {"unknown"},  # the Inspiration GO! screen
    "checkbox": {"dialog", "unknown"},  # Rest/Recreation "Do not show again"; the Race Recommendations dialog's box
    # M3 Task 6, screen graph buttons (config/graph.yaml); checked on every dev frame by
    # tests/navigation/test_graph_catalogue.py (-m replay). The Grand Concert finale's frame is in fixtures/buttons/.
    "training_button": {"career_turn"},
    "skills_button": {"career_turn", "race_day"},
    "lessons_button": {"career_turn", "race_day"},
    "recreation_button": {"career_turn"},
    "infirmary_button": {"career_turn"},  # active or greyed: the graph's infirmary edge is guarded
    "races_button": {"career_turn"},
    "career_button": {"home", "continue_career"},  # the dialog opens over Home
    "career_idle": {"home"},  # Home with no career in progress (dev-m3 fixture)
    "lock_races": {"career_turn"},  # padlock on Races before Make Debut (dev-m3-turn-locked fixture)
    "lock_lessons": {"career_turn"},  # padlock on the Grand Concert "?" button before lessons open (turn 5)
    "resume_button": {"continue_career"},
    "race_list_race": {"race_list"},
    "race_row": {"race_list"},  # the fans icon of each pickable row
    "race_day_race": {"race_day"},
    "concert_button": {"concert"},
    "grand_concert_button": set(),
    "concert_lessons": {"concert"},
    "skills_confirm": {"skill_list"},
    "choice_row": {"event_choice"},
    "lesson_cost": {"lessons"},
    "lesson_learnable": {"lessons"},  # the gold "Learnable!" over a lesson card (M4.2, R2)
    # Golden round 3 (golden-d, now dev). The career-setup pages have their own Back button, bottom left; it keeps them
    # from being called home or result.
    # dailies: the same Back (Team Trials; Daily Races, its difficulty rows, Runner Selection)
    "setup_back": {
        *SETUP_PAGES,
        "tt_top",
        "tt_opponents",
        "tt_matchup",
        "daily_races",
        "daily_difficulty",
        "runner_select",
        "missions",  # M7 Task 3: the mission lists' Back
        "event_missions",
    },
    "legacy_view_sparks": {"legacy_list"},
    # Career start (umabot run --new-career, golden-d): each setup page's own label, the Borrow Card list, the opening
    # scene; the confirm buttons only on their tests/fixtures/dialogs/ frames.
    "scenario_record": {"scenario_select"},
    "career_info_button": {"trainee_select"},
    "legacy_tab": {"legacy_select"},
    "perks_button": {"support_formation"},
    "borrow_card_title": {"borrow_card"},
    "borrow_login": {"borrow_card"},
    "scene_nameplate": {"opening"},
    "scene_skip": {"opening", "concert_live", "unknown"},  # the concert live's skip icon too (Login Bonus pages)
    "start_career_button": set(),
    "skip_button": set(),
    "quick_confirm": set(),
    "downloading": {"loading"},  # the white "Downloading NN%" screen
    "now_loading_dim": {"loading"},  # "Loadin(g)", the part of "Now Loading..." no button covers
    "choice_icon": {"event_choice"},  # the icons of the last two choice bars (every dev choice has 2 or 3)
    "choice_icon_upper": {"event_choice"},
    # Golden round 4 (golden-e, now dev): second anchors so uncatalogued screens with the same button stay unknown.
    "concert_title": {"concert_live"},  # "Con" of the "<n> Concert" title
    "placing_tabs": {"race_placing"},  # the race result's Attribute / Skills tabs, dimmed behind a placing
    # M4 Task 10: the event's Skip / Quick toggles. The same buttons are drawn at the bottom left of most Career
    # screens, so they match there too; the reader looks only on event frames (the flow reads them on event_dialogue).
    "skip_on": {
        "career_turn",
        "concert",
        "event_choice",
        "event_dialogue",
        "lessons",
        "loading",
        "race_day",
        "race_list",
        "skill_list",
        "training_preview",
        "on_stage",
    },
    "skip_off": {"career_turn", "event_choice", "event_dialogue", "unknown"},
    # Watching a race whose View Results is locked (live 2026-11-14, dev-m4a): the paddock's padlock and Race button,
    # the runner list's Race!, the race view's Photo and skip buttons, the first-win popup and the Race Playback option
    # (those two only on their tests/fixtures/dialogs/ frames).
    "lock_view_results": {"paddock"},
    "paddock_race": {"paddock"},
    "lineup_race": {"race_lineup"},
    "race_photo": {"race_view"},
    "race_skip": {"race_view"},
    "lineup_race_land": {"race_lineup"},  # the landscape runner list and race (the laptop, live 2026-11-22)
    "race_skip_land": {"race_view"},
    "race_menu_land": {"race_view"},
    "trophy_won": set(),
    "playback_portrait": set(),
    # Recreation's partner picker: the trainee's row tag, a friend row's "Event Progress", a spent row's pink pill
    "recreation_trainee_tag": {"recreation_picker"},
    "recreation_event_progress": {"recreation_picker"},
    "recreation_event_complete": {"recreation_picker"},
    # The Grand Concert finale (live 2026-11-14, dev-m4a) and the screens after Finish (dev-d).
    "confirm_playback_title": {"dialog"},  # Confirm Playback (screens/dialog/dev-m4a-1dd386743fbe)
    "concert_portrait": {"dialog"},
    "on_stage_button": {"on_stage"},
    "live_photo": {"grand_live"},
    "concert_great_success": {"result"},  # dev-m4a's GREAT SUCCESS result
    "reroll_sparks": {"sparks"},
    "sparks_confirm": {"sparks", "dialog"},  # the Sparks screen and its "Keep this set of Sparks?" confirm
    "summary_tabs": {"popup"},  # the trainee summary popup after the Sparks
    "epithet_confirm": {"unknown"},  # the Epithet dialog (no Cancel, no Close: unknown to the classifier)
    "rewards_title": {"rewards", "result"},  # REWARDS pages, without their Next yet or with it (result)
    "quick_off": {
        "career_turn",
        "concert",
        "event_choice",
        "event_dialogue",
        "lessons",
        "loading",
        "race_day",
        "race_list",
        "skill_list",
        "training_preview",
        "unknown",
        "on_stage",
    },
    # --- M7 dailies (live 2026-11-21, datasets/dailies-20261121) ---
    "race_tab_tag": {"race_menu"},
    "hdr_team_trials": {"tt_top", "tt_opponents"},
    "hdr_tt_top": {"tt_matchup", "tt_races", "tt_result"},
    "tt_edit_team": {"tt_top"},
    "tt_select_opponent": {"tt_opponents"},
    "tt_quick_mode": {"tt_races"},
    "tt_cutin_skip": {"tt_cutin"},
    "tt_finished_title": {"tt_finished"},
    "tt_high_score": {"tt_high_score"},
    "race_again": {"tt_result", "daily_rewards"},
    "tt_winnings_title": {"tt_winnings"},
    "tt_class_promotion": {"tt_class_promotion"},
    "tt_class_up_text": set(),  # dialogs only (tests/fixtures/dialogs/tt_class_up)
    "items_selected_title": set(),  # dialogs only
    "item_slot_empty": set(),  # dialogs only
    "items_race_button": set(),  # dialogs only
    "rp_restore_text": set(),  # dialogs only
    "no_button": set(),  # dialogs only
    # --- M7 Task 2, daily races (live 2026-11-21) ---
    "daily_programs_label": {"daily_programs"},
    "hdr_daily_races": {"daily_races", "daily_difficulty"},
    "monies_row_label": {"daily_races"},
    "daily_row_card": {"daily_difficulty"},
    "hdr_runner_select": {"runner_select"},
    # the EX tag over the daily line-up (Next), its line-up with Race! (a race_lineup fixture) and Runner Selection
    "ex_tag_entry": {"daily_lineup", "race_lineup", "runner_select"},
    "details_race_button": set(),  # dialogs only (tests/fixtures/dialogs/race_details)
    "purchase_ticket_title": set(),  # dialogs only (tests/fixtures/dialogs/ticket_purchase)
    # --- M7 Task 3, gift box and missions (live 2026-11-21) ---
    "gift_box_note": {"gift_box"},
    "hdr_missions": {"missions"},
    "hdr_event_missions": {"event_missions"},
    "presents_collected_text": set(),  # dialogs only (tests/fixtures/dialogs/presents_collected)
    "story_event_row": {"event_missions_list"},
    # M7 Task 8: the Event Missions button, tapped only when it is there (none on a day with no story event)
    "event_missions_button": {"missions"},
    "normal_career_selected": set(),  # Final Confirmation's green Normal Career tab: dialogs only (live 2026-11-23)
}
TRANSITION = "transition"


def noise(seed: int = 0) -> np.ndarray:
    return np.random.default_rng(seed).integers(0, 255, (1080, 1920, 3), dtype=np.uint8)


def write_template(lib: Path, name: str, img: np.ndarray, box: tuple[int, int, int, int], pad: int) -> None:
    lib.mkdir(parents=True, exist_ok=True)
    x, y, w, h = box
    cv2.imwrite(str(lib / f"{name}.png"), img[y : y + h, x : x + w])
    sx, sy = max(0, x - pad), max(0, y - pad)
    sw, sh = min(1920 - sx, w + 2 * pad), min(1080 - sy, h + 2 * pad)
    with (lib / "templates.toml").open("a", encoding="utf-8") as f:
        f.write(f"[{name}]\nbox = [{x}, {y}, {w}, {h}]\nthreshold = 0.85\nsearch = [{sx}, {sy}, {sw}, {sh}]\n")


@pytest.fixture
def synthetic(tmp_path: Path) -> tuple[TemplateLibrary, np.ndarray]:
    frame = noise(1)
    patch = noise(2)[:30, :40]
    frame[300:330, 500:540] = patch
    write_template(tmp_path / "lib", "patch", frame, (500, 300, 40, 30), pad=40)
    return TemplateLibrary(tmp_path / "lib"), patch


def test_find_locates_pasted_patch(synthetic: tuple[TemplateLibrary, np.ndarray]) -> None:
    lib, patch = synthetic
    frame = noise(3)
    frame[310:340, 520:560] = patch
    m = lib.find(frame, "patch")
    assert isinstance(m, Match)
    assert abs(m.center[0] - 540) <= 1 and abs(m.center[1] - 325) <= 1 and m.score > 0.95


def test_find_on_a_smaller_frame_scales_to_reference(tmp_path: Path) -> None:
    frame = np.full((1080, 1920, 3), 200, np.uint8)  # a drawn shape survives resizing; noise would not
    cv2.circle(frame, (520, 315), 18, (20, 60, 220), -1)
    cv2.rectangle(frame, (505, 300), (535, 330), (0, 0, 0), 3)
    write_template(tmp_path / "lib", "shape", frame, (495, 290, 50, 50), pad=40)
    lib = TemplateLibrary(tmp_path / "lib")
    small = cv2.resize(frame, (1291, 726), interpolation=cv2.INTER_AREA)
    assert to_reference(small).shape == (1080, 1920, 3)
    m = lib.find(small, "shape")
    assert m is not None and abs(m.center[0] - 520) <= 3 and abs(m.center[1] - 315) <= 3


def test_find_searches_a_given_box_instead_of_the_default(synthetic: tuple[TemplateLibrary, np.ndarray]) -> None:
    lib, patch = synthetic
    frame = noise(3)
    frame[800:830, 1500:1540] = patch  # far outside the template's own search box
    assert lib.find(frame, "patch") is None
    m = lib.find(frame, "patch", search=(1450, 760, 140, 110))
    assert m is not None and m.box[:2] == (1500, 800)
    assert lib.find(frame, "patch", search=(100, 100, 140, 110)) is None


def test_find_leaves_out_matches_wholly_inside_the_excluded_area(synthetic: tuple[TemplateLibrary, np.ndarray]) -> None:
    lib, patch = synthetic
    frame = noise(3)
    frame[300:330, 500:540] = patch
    assert lib.find(frame, "patch", exclude=(500, 300, 40, 30)) is None  # exactly the match's box
    assert lib.find(frame, "patch", exclude=(450, 250, 200, 200)) is None
    assert lib.find(frame, "patch", exclude=(505, 300, 40, 30)) is not None  # reaches out of it: still counts
    assert lib.find(frame, "patch", exclude=(500, 301, 40, 30)) is not None
    assert lib.find(frame, "patch", exclude=(0, 0, 100, 100)) is not None  # elsewhere


def test_max_mean_refuses_a_match_brighter_than_its_cap(tmp_path: Path) -> None:
    # A greyed button and its active twin have the same shapes; normalised matching scores both ~0.99. `max_mean`
    # caps the matched box's mean grey level (0..255).
    frame = noise(6) // 2  # dim
    patch = (noise(7)[:30, :40] // 2).astype(np.uint8)
    frame[300:330, 500:540] = patch
    lib_dir = tmp_path / "lib"
    write_template(lib_dir, "dim", frame, (500, 300, 40, 30), pad=40)
    toml = lib_dir / "templates.toml"
    toml.write_text(toml.read_text(encoding="utf-8") + "max_mean = 100\n", encoding="utf-8")
    lib = TemplateLibrary(lib_dir)
    assert lib.find(frame, "dim") is not None and lib.find_fast(frame, "dim") is not None
    bright = frame.copy()
    bright[300:330, 500:540] = patch + 120  # the same shapes, brighter
    assert (
        lib.find(bright, "dim") is None and lib.find_fast(bright, "dim") is None and lib.find_all(bright, "dim") == []
    )


def test_min_mean_refuses_a_match_darker_than_its_floor(tmp_path: Path) -> None:
    # The skill list's dimmed '+' (a row the points can't pay for) has the bright one's shape: `min_mean` keeps it out.
    frame = noise(6)
    patch = noise(7)[:30, :40]
    frame[300:330, 500:540] = patch
    lib_dir = tmp_path / "lib"
    write_template(lib_dir, "lit", frame, (500, 300, 40, 30), pad=40)
    toml = lib_dir / "templates.toml"
    toml.write_text(toml.read_text(encoding="utf-8") + "min_mean = 100\n", encoding="utf-8")
    lib = TemplateLibrary(lib_dir)
    assert lib.find(frame, "lit") is not None
    dim = frame.copy()
    dim[300:330, 500:540] = patch // 3  # the same shapes, darker
    assert lib.find(dim, "lit") is None and lib.find_all(dim, "lit") == []


def test_skill_plus_finds_bright_plus_buttons_only() -> None:
    lib = TemplateLibrary(LIB)
    with_dim = cv2.imread(str(ROOT / "tests" / "fixtures" / "readers" / "skill_list" / "dev-d-abf92f7af2f4.png"))
    assert lib.find_all(with_dim, "skill_plus") == []  # Pressure's '+' is dimmed: 37 points left, it costs 144
    bright = cv2.imread(str(FIXTURES / "skill_list" / "fs-20261112-195157-368.png"))
    assert [m.box[1] for m in sorted(lib.find_all(bright, "skill_plus"), key=lambda m: m.box[1])] == [618, 774]


def test_greyed_infirmary_templates_never_match_the_active_button() -> None:
    lib = TemplateLibrary(LIB)
    active = cv2.imread(str(ROOT / "tests" / "fixtures" / "infirmary" / "golden-b-7711fcbd06e4-active.png"))
    greyed = cv2.imread(str(FIXTURES / "career_turn" / "fs-20261112-195119-792.png"))
    assert lib.find(active, "infirmary_off") is None and lib.find(active, "infirmary_off_summer") is None
    assert lib.find(greyed, "infirmary_off") is not None


def test_find_returns_none_when_absent(synthetic: tuple[TemplateLibrary, np.ndarray]) -> None:
    lib, _ = synthetic
    assert lib.find(noise(4), "patch") is None


def test_find_all_returns_each_copy(tmp_path: Path) -> None:
    frame = noise(5)
    patch = noise(6)[:30, :40]
    f0 = frame.copy()
    f0[100:130, 100:140] = patch
    write_template(tmp_path / "lib", "p", f0, (100, 100, 40, 30), pad=1000)
    lib = TemplateLibrary(tmp_path / "lib")
    for x, y in [(200, 200), (600, 400), (900, 800)]:
        frame[y : y + 30, x : x + 40] = patch
    assert len(lib.find_all(frame, "p")) == 3


def test_unknown_template_raises(synthetic: tuple[TemplateLibrary, np.ndarray]) -> None:
    lib, _ = synthetic
    with pytest.raises(KeyError):
        lib.find(noise(), "nope")


def test_shipped_library_has_every_expected_template() -> None:
    meta = tomllib.loads((LIB / "templates.toml").read_text(encoding="utf-8"))
    assert set(EXPECTED) <= set(meta)


FOLDERS = {f.name: sorted(f.glob("*.png")) for f in sorted(FIXTURES.iterdir()) if f.is_dir()}


def test_every_template_has_an_expectation() -> None:
    assert set(EXPECTED) == set(TemplateLibrary(LIB).names())


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_template_found_on_its_screens(name: str) -> None:
    lib = TemplateLibrary(LIB)
    for folder in EXPECTED[name]:
        assert any(lib.find(cv2.imread(str(p)), name) for p in FOLDERS[folder]), f"{name} not found in {folder}"


# Matches outside a template's screens that no caller ever searches for, with the reason (template -> fixture names).
# hint_card: in the landscape loading screen the crown logo falls inside the default card-column box (0.76); the
# training reader only searches one card slot at a time, on a training screen.
# hint_badge: the red "!" on the Career complete screen's Skills and Lessons buttons looks like it (0.88); the
# reader only searches a card slot on a training screen.
OUTSIDE_ITS_USE = {
    # the run started on the skill list over an event whose Skip was off (live 2026-11-14)
    "skip_off": {"dev-m4a-start-on-skills.png"},
    "hint_card": {"golden-c-5593cb2e04c1.png"},
    # the Unlock Requirements popup opens over the paddock; its dimmed Attribute / Skills tabs show through (0.98). The
    # race_placing rule also needs TAP, and the classifier calls the popup a popup first.
    "placing_tabs": {"dev-m4a-0d846d81adfd.png"},
    "hint_badge": {"dev-d-a46490c89878.png", "dev-d-eddeaf7e0af5.png"},
    # Legacy Select's list (Set up build) has a big green Confirm where the skill list has its own (0.98); the skill
    # flow only searches skills_confirm on the skill list, and the list's own rule is legacy_view_sparks
    "skills_confirm": {
        "laptop-20261122-211905-top-asc.png",
        "laptop-20261122-211911-top-selected.png",
        "laptop-20261122-211736-row1.png",
        "laptop-20261122-211801-row1-selected.png",
        "laptop-20261122-211807-desc.png",
        "laptop-20261122-210344-guests.png",
        "laptop-20261122-210355-guest-selected-redacted.png",
        # Runner Selection's Confirm under the grid (0.99), same case; the daily flow taps it by point (graph.yaml)
        "live-20261121-08bd79ad0826.png",
        "live-20261121-550c0cf9b93c.png",
    },
    # the title screen's menu button is the landscape race's (0.96); the race_view rule forbids title_criware
    "race_menu_land": {"dev-a-7b20a2f6ec16.png", "dev-a-b87ddb7f7fb5.png"},
    # the "Connecting" badge is an overlay over any screen: these screen fixtures really show it (R17; the full list is
    # CONNECTING_FRAMES in tests/navigation/test_graph_catalogue.py)
    "connecting": {
        "golden-f-98ce0a96bcce.png",
        "golden-b-d7ead313e1ea.png",
        "golden-e-d7023aa8e967.png",
        "golden-c-2ea49810e686.png",
        "golden-b-a87b16389025.png",
        "golden-b-4d3589c67416.png",
        "live-20261121-b39d555c8c2a.png",  # a Team Trials matchup with the badge up
        "live-20261121-281bbaff98e5.png",  # the Story Event's Limited-Time missions with the badge up
    },
}


@pytest.mark.parametrize("name", sorted(EXPECTED))
def test_template_never_found_elsewhere(name: str) -> None:
    lib = TemplateLibrary(LIB)
    for folder, paths in FOLDERS.items():
        if folder in EXPECTED[name] or folder == TRANSITION:
            continue
        for p in paths:
            if p.name in OUTSIDE_ITS_USE.get(name, set()):
                continue
            m = lib.find(cv2.imread(str(p)), name)
            assert m is None, f"{name} matched {folder}/{p.name} at {m.score:.3f}"


# --- find_fast: the full-view dialog anchors searched coarse-to-fine (equivalence with the exact search) -------------

FULL_VIEW = ("carat_icon", "close_button", "cancel_button")
GAME_VIEW = [150, 0, 810, 1080]
DATASETS = ROOT / "datasets"


def same_hit(fast: Match | None, exact: Match | None) -> bool:
    """What find_fast promises: both None, or the same box within 1 px and the same score within 0.01."""
    if fast is None or exact is None:
        return fast is None and exact is None
    near = abs(fast.box[0] - exact.box[0]) <= 1 and abs(fast.box[1] - exact.box[1]) <= 1
    return near and fast.box[2:] == exact.box[2:] and abs(fast.score - exact.score) <= 0.01


def test_the_full_view_anchors_are_the_coarse_to_fine_ones() -> None:
    lib = TemplateLibrary(LIB)
    assert {n for n in lib.names() if "coarse" in lib.meta[n]} == set(FULL_VIEW)
    assert all(lib.meta[n]["search"] == GAME_VIEW for n in FULL_VIEW)


def test_find_fast_is_find_for_other_templates() -> None:
    lib = TemplateLibrary(LIB)
    img = cv2.imread(str(sorted((FIXTURES / "career_turn").glob("*.png"))[0]))
    for name in ("rest_button", "hdr_career", "menu_button", "next_button"):
        assert lib.find_fast(img, name) == lib.find(img, name)


ALL_FIXTURES = sorted((ROOT / "tests" / "fixtures").rglob("*.png"))


@pytest.mark.parametrize("name", FULL_VIEW)
def test_find_fast_matches_find_on_every_fixture(name: str) -> None:
    lib = TemplateLibrary(LIB)
    found = 0
    for p in ALL_FIXTURES:
        img = cv2.imread(str(p))
        exact = lib.find(img, name)
        found += exact is not None
        fast = lib.find_fast(img, name)
        assert same_hit(fast, exact), f"{p.name}: fast {fast}, exact {exact}"
    assert found > 0


@pytest.mark.slow
@pytest.mark.parametrize("name", FULL_VIEW)
def test_find_fast_matches_find_on_every_dev_frame(name: str) -> None:
    if not (DATASETS / "sessions.json").exists():
        pytest.skip("no datasets/")
    from umabot.perception.dataset import Dataset

    ds = Dataset(DATASETS)
    lib = TemplateLibrary(LIB)
    recs = ds.frames(split="dev")
    assert recs
    for rec in recs:
        img = ds.image(rec.id)
        exact, fast = lib.find(img, name), lib.find_fast(img, name)
        assert same_hit(fast, exact), f"{rec.id}: fast {fast}, exact {exact}"


def _anchor(name: str) -> np.ndarray:
    img = cv2.imread(str(LIB / f"{name}.png"))
    assert img is not None
    return img


def _edge_positions(lo: int, span: int, size: int) -> list[int]:
    """Every phase (mod 4) at both ends of the search span, and the middle."""
    hi = lo + span - size
    return sorted({*range(lo, lo + 4), (lo + hi) // 2, *range(hi - 3, hi + 1)})


@pytest.mark.parametrize("name", FULL_VIEW)
def test_find_fast_finds_a_paste_at_the_edges_of_the_search_area(name: str) -> None:
    lib = TemplateLibrary(LIB)
    tpl = _anchor(name)
    h, w = tpl.shape[:2]
    sx, sy, sw, sh = lib.meta[name]["search"]
    bg = cv2.imread(str(FIXTURES / "career_turn" / "fs-20261112-195119-792.png"))
    for x in _edge_positions(sx, sw, w):
        for y in _edge_positions(sy, sh, h):
            img = bg.copy()
            img[y : y + h, x : x + w] = tpl
            exact = lib.find(img, name)
            assert exact is not None and exact.box[:2] == (x, y)
            assert same_hit(lib.find_fast(img, name), exact), (x, y)


@pytest.mark.parametrize("name", FULL_VIEW)
def test_find_fast_agrees_on_pastes_half_outside_the_search_area(name: str) -> None:
    lib = TemplateLibrary(LIB)
    tpl = _anchor(name)
    h, w = tpl.shape[:2]
    sx, sy, sw, sh = lib.meta[name]["search"]
    bg = cv2.imread(str(FIXTURES / "career_turn" / "fs-20261112-195119-792.png"))
    for x, y in [(sx - w // 2, sy + 300), (sx + sw - w // 2, sy + 300), (sx + 200, sy + sh - h // 2)]:
        img = bg.copy()
        x0, y0 = max(0, x), max(0, y)
        img[y0 : y + h, x0 : x + w] = tpl[y0 - y : min(h, 1080 - y), x0 - x : min(w, 1920 - x)]
        assert same_hit(lib.find_fast(img, name), lib.find(img, name)), (x, y)


@pytest.mark.parametrize("name", FULL_VIEW)
def test_find_fast_finds_a_dimmed_faded_anchor(name: str) -> None:  # a dialog over a dimmed screen, half drawn
    lib = TemplateLibrary(LIB)
    tpl = _anchor(name).astype(np.float32)
    h, w = tpl.shape[:2]
    bg = cv2.imread(str(sorted((FIXTURES / "event_dialogue").glob("*.png"))[0]))
    for alpha, dim in [(1.0, 0.4), (0.85, 0.6), (0.7, 1.0)]:
        img = (bg.astype(np.float32) * dim).astype(np.uint8)
        x, y = 401, 517
        img[y : y + h, x : x + w] = (alpha * tpl * dim + (1 - alpha) * img[y : y + h, x : x + w]).astype(np.uint8)
        exact = lib.find(img, name)
        assert same_hit(lib.find_fast(img, name), exact), (alpha, dim, exact)


def test_tp_header_found_on_a_rank_a_home() -> None:
    """Live 2026-11-22 (laptop): with Team Rank A the bigger wreath crowds the "TP" logo; it scored 0.825 under the cut
    0.85, the Toughness 30 tap found no target and recovery restarted the game three times."""
    lib = TemplateLibrary(LIB)
    assert lib.find(cv2.imread(str(FIXTURES / "home" / "laptop-20261122-180734-rank-a.png")), "tp_header") is not None
