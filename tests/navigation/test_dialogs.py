"""The dialog registry (plan M3, Task 5). Frames: tests/fixtures/dialogs/<dialog id>/ (one per verified entry)."""

import json
from pathlib import Path

import cv2
import numpy as np
import pytest

from umabot.core.geometry import Rect, Viewport
from umabot.device.fake import FakeDevice
from umabot.device.port import Frame
from umabot.navigation.actor import Actor
from umabot.navigation.carat_guard import CaratBlocked, carat_visible, inside
from umabot.navigation.dialogs import (
    DialogRegistry,
    RegistryError,
    checkbox_ticked,
    ensure_option,
    ensure_unticked,
    item_target,
    no_checkbox_ok,
    option_selected,
    prompt_box,
    reward_area,
    title_band,
)
from umabot.perception.classify.screens import (
    Screen,
    ScreenGuess,
    classify,
    load_feature_thresholds,
    load_rules,
)
from umabot.perception.match.templates import TemplateLibrary

ROOT = Path(__file__).resolve().parents[2]
DLG = ROOT / "tests" / "fixtures" / "dialogs"
LIB = TemplateLibrary(ROOT / "assets" / "templates")
RULES = load_rules(ROOT / "config" / "screens.yaml")
FEATS = load_feature_thresholds(ROOT / "config" / "screens.yaml")
CONFIG = ROOT / "config" / "dialogs.yaml"
REG = DialogRegistry.load(CONFIG, LIB.names(), log=lambda s: None)
VP = Viewport(client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080))
CARAT_FIX = ROOT / "tests" / "fixtures" / "screens" / "carat_dialog" / "20261112-163559-023.png"


def img(path: Path) -> np.ndarray:
    out = cv2.imread(str(path))
    assert out is not None, path
    return out


def frame(path: Path) -> Frame:
    return Frame(image=img(path), t=1.0, viewport=VP)


def fx(rel: str) -> Frame:
    return frame(DLG / rel)


def guess(f: Frame) -> ScreenGuess:
    return classify(f, LIB, RULES, FEATS)


class FakeOcr:
    """Answers the title band with `title` and every other box (the prompt line) with `prompt`."""

    def __init__(self, title: str = "", prompt: str = "") -> None:
        self.title = title
        self.prompt = prompt
        self.boxes: list[tuple[int, int, int, int] | None] = []

    def read_text(self, img: np.ndarray, box: tuple[int, int, int, int] | None = None, multiline: bool = False) -> str:
        self.boxes.append(box)
        return self.title if box is not None and box == title_band(img, LIB) else self.prompt


FIXTURE_DIALOGS = [(p.parent.name, p) for p in sorted(DLG.glob("*/*.png"))]


def test_every_verified_entry_has_a_fixture() -> None:
    have = {d for d, _ in FIXTURE_DIALOGS}
    assert {s.id for s in REG.specs if s.verified} == have
    assert len(list((DLG / "rest_confirm").glob("*.png"))) == 2  # ticked and unticked (fact D1)


@pytest.mark.slow
@pytest.mark.parametrize(("dialog_id", "path"), FIXTURE_DIALOGS, ids=[f"{d}-{p.stem}" for d, p in FIXTURE_DIALOGS])
def test_each_fixture_dialog_identified(dialog_id: str, path: Path) -> None:
    from umabot.perception.ocr.rapid import Ocr

    f = frame(path)
    spec = REG.identify(f, classify(f, LIB, RULES, FEATS), Ocr(), LIB)
    assert spec is not None and spec.id == dialog_id


DATASETS = ROOT / "datasets"
# Labelled dev frames the registry can't name yet, with why (2026-11-13). The navigator only acts on still frames.
KNOWN_MISSES = {
    "ee5b9c3abc43": "lesson confirm fading in",
    "5e212eefc84e": "race entry fading in",
    "b5b8913a449c": "race entry fading out",
    "425199c3fae5": "race entry, Race being pressed: its sparkles cut the prompt line",
    "b6aa9758f979": "race entry, Race being pressed",
    "8e3da718d34b": "race entry, Race being pressed",
    "038486924a92": "lesson confirm: 'Connecting' badge over the title band, Learn being pressed",
}


def dev_dialog_labels() -> list[tuple[str, str, str]]:
    """(session, frame id, dialog id) of every dev frame labelled with fields.dialog. Golden sessions are never
    opened (held out)."""
    sp = DATASETS / "sessions.json"
    if not sp.exists():
        return []
    out: list[tuple[str, str, str]] = []
    for session, split in json.loads(sp.read_text(encoding="utf-8")).items():
        if split != "dev":
            continue
        latest: dict[str, dict[str, object]] = {}
        for line in (DATASETS / session / "labels.jsonl").read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                latest[rec["id"]] = rec
        for fid, rec in latest.items():
            fields = rec.get("fields")
            if isinstance(fields, dict) and "dialog" in fields:
                out.append((session, fid, str(fields["dialog"])))
    return sorted(out)


@pytest.mark.slow
def test_labelled_dev_frames_are_identified() -> None:
    """Every labelled dev dialog frame is named right, or is a known miss (None); never another dialog."""
    labels = dev_dialog_labels()
    if not labels:
        pytest.skip("no datasets/ with fields.dialog labels")
    from umabot.perception.ocr.rapid import Ocr

    ocr = Ocr()
    wrong = []
    for session, fid, dialog_id in labels:
        im = cv2.imread(str(DATASETS / session / f"{fid}.webp"), cv2.IMREAD_COLOR)
        f = Frame(image=im, t=1.0, viewport=VP)
        spec = REG.identify(f, guess(f), ocr, LIB)
        got = None if spec is None else spec.id
        expected = None if fid in KNOWN_MISSES else dialog_id
        if got != expected:
            wrong.append(f"{session}/{fid}: {dialog_id} identified as {got}")
    assert wrong == []
    assert len(labels) >= 140


# --- loading ----------------------------------------------------------------------------------------------------------


def test_shipped_registry_loads_with_carat_first() -> None:
    assert REG.specs[0].id == "carat" and REG.specs[0].action == "pause"
    assert REG.get("rest_confirm").checkbox == "untick"
    assert len({s.id for s in REG.specs}) == len(REG.specs)


# OK being pressed (sparkles): the box is what these frames are for (golden-e: the Recreation confirm over the picker)
PRESSED = {"golden-b-6930fb7db822.png", "golden-e-e102fdb57aae.png"}


@pytest.mark.parametrize("spec_id", sorted(s.id for s in REG.specs if s.verified and (s.button or s.template)))
def test_buttons_and_templates_found_on_their_dialog(spec_id: str) -> None:
    spec = REG.get(spec_id)
    for p in sorted((DLG / spec_id).glob("*.png")):
        if p.name in PRESSED:
            continue
        for name in {spec.button, spec.template} - {None}:
            assert name is not None
            assert LIB.find(img(p), name) is not None, f"{name} not found on {p.name}"


def write(tmp_path: Path, entries: list[dict[str, object]]) -> Path:
    p = tmp_path / "dialogs.yaml"
    p.write_text(json.dumps({"dialogs": entries}), encoding="utf-8")  # JSON is YAML
    return p


CARAT = {"id": "carat", "kind": "carat", "screens": ["carat_dialog"], "action": "pause", "verified": True}
REST = {
    "id": "rest_confirm",
    "kind": "commit",
    "screens": ["dialog"],
    "title": ["Rest"],
    "action": "back",
    "button": "ok_button",
    "verified": True,
}


def load(tmp_path: Path, entries: list[dict[str, object]]) -> DialogRegistry:
    return DialogRegistry.load(write(tmp_path, entries), LIB.names(), log=lambda s: None)


def test_carat_must_be_first(tmp_path: Path) -> None:
    with pytest.raises(RegistryError, match="first entry must be `carat`"):
        load(tmp_path, [REST, CARAT])
    with pytest.raises(RegistryError, match="only the first entry"):
        load(tmp_path, [CARAT, {**REST, "id": "x", "kind": "carat"}])


def test_carat_entry_names_nothing_to_tap(tmp_path: Path) -> None:
    for extra in ({"button": "ok_button"}, {"template": "ok_button"}, {"action": "tap", "button": "ok_button"}):
        with pytest.raises(RegistryError, match="carat"):
            load(tmp_path, [{**CARAT, **extra}])


def test_unverified_entry_cannot_tap(tmp_path: Path) -> None:
    retry = {"id": "connection_error", "kind": "error", "screens": ["dialog"], "title": ["Connection Error"]}
    with pytest.raises(RegistryError, match="unverified"):
        load(tmp_path, [CARAT, {**retry, "action": "tap", "button": "ok_button", "verified": False}])
    load(tmp_path, [CARAT, {**retry, "action": "restart", "verified": False}])


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"button": None}, "confirm button"),  # a commit needs its button
        ({"action": "tap"}, "cancelled"),  # a commit met as an interrupt is cancelled (or paused on), never tapped
        ({"button": "nope"}, "not in the template library"),
        ({"title": [], "text": []}, "recognised by"),
        ({"screens": []}, "screens"),
        ({"screens": ["transition"]}, "transition"),
        ({"then": ["carat_dialog"]}, "then"),
        ({"kind": "info", "action": "tap", "button": None}, "needs a button"),
        ({"kind": "info", "checkbox": "untick"}, "checkbox"),
        ({"kind": "stop", "action": "restart"}, "pauses"),
        ({"kind": "nope"}, "kind"),
        ({"surprise": 1}, "surprise"),
    ],
)
def test_bad_entries_are_refused(tmp_path: Path, change: dict[str, object], message: str) -> None:
    with pytest.raises(RegistryError, match=message):
        load(tmp_path, [CARAT, {**REST, **change}])


def test_duplicate_ids_are_refused(tmp_path: Path) -> None:
    with pytest.raises(RegistryError, match="duplicate"):
        load(tmp_path, [CARAT, REST, REST])


# --- title band and prompt line ---------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("rel", "y0"),
    [
        ("rest_confirm/golden-b-f5af51ef2ada.png", 321),
        ("recreation_confirm/dev-a-39b19a3cf03b.png", 321),
        ("infirmary_confirm/golden-b-ba51a8be87d2.png", 321),
        ("skills_learned/golden-b-0f2ca1b7cd21.png", 321),
        ("race_entry/golden-b-e2ccb2121ac4.png", 250),
        ("lesson_confirm/dev-a-c9006a449de8.png", 27),
    ],
)
def test_title_band_on_titled_dialogs(rel: str, y0: int) -> None:
    band = title_band(fx(rel).image)
    assert band is not None
    x, y, w, h = band
    assert abs(y - y0) <= 2 and 48 <= h <= 54
    assert x <= 440 and x + w >= 670  # the widest title, "Race Recommendations"


EXIT_GAME = "exit_game/live-20261126-045424.png"  # windowed (1291x726), scaled to the reference frame


def test_exit_game_is_named_and_cancelled_never_confirmed() -> None:
    """Live 2026-11-26: the dailies' recovery Escaped a Home it couldn't read and met "Exit Game"; unregistered, it was
    Escaped again and refused, and the run looped for 16.8 min. It is named and its Cancel is tapped; OK closes the
    game and is never the button."""
    f = fx(EXIT_GAME)
    spec = REG.identify(f, guess(f), FakeOcr("Exit Game", "Are you sure you want to exit the game?"), LIB)
    assert spec is not None and spec.id == "exit_game"
    assert spec.kind == "info" and spec.action == "tap" and spec.button == "cancel_button"
    assert LIB.find(f.image, "cancel_button") is not None


def test_no_title_band_on_a_turn_screen() -> None:
    turn = sorted((ROOT / "tests" / "fixtures" / "screens" / "career_turn").glob("*.png"))[0]
    assert title_band(img(turn)) is None


@pytest.mark.parametrize(
    ("rel", "y_range"),
    [  # the line just above the buttons, measured on the frames (reference px)
        ("race_entry/golden-b-e2ccb2121ac4.png", (703, 719)),  # Enter race?
        ("concert_start/dev-a-4904f274ba18.png", (686, 703)),  # Ready to start the concert?
        ("lesson_confirm/dev-a-c9006a449de8.png", (928, 942)),  # Your trainee won't be able to learn ...
        ("skill_confirm/golden-b-1602c34c5fe2.png", (910, 928)),  # Learn the above skills?
        ("bonuses_updated/dev-a-cf7920bbe92e.png", (628, 644)),  # Concert bonuses updated!
    ],
)
def test_prompt_box_finds_the_line_above_the_buttons(rel: str, y_range: tuple[int, int]) -> None:
    box = prompt_box(fx(rel).image, LIB)
    assert box is not None
    _, y, _, h = box
    lo, hi = y_range
    assert y <= lo and y + h >= hi  # the whole line
    assert y >= lo - 8 and y + h <= hi + 8  # and nothing of the line above


TITLE_DOWNLOAD = "data_download/live-20261117-065659.png"  # over the landscape title screen, centred at x 960


def test_a_dialog_centred_on_the_title_screen_has_its_title_and_prompt_read_where_they_are() -> None:
    """Live 2026-11-17: "Data Download" over the title screen read as 'H' / 'Additiona' (the boxes sat at the portrait
    game view's x 255-855); its title spans x 878-1042 and its prompt x 715-1205, y 508-532."""
    image = fx(TITLE_DOWNLOAD).image
    band = title_band(image, LIB)
    assert band is not None
    x, y, w, h = band
    assert abs(y - 322) <= 2 and 48 <= h <= 54
    assert x <= 878 and x + w >= 1042
    box = prompt_box(image, LIB)
    assert box is not None
    px, py, pw, ph = box
    assert px <= 715 and px + pw >= 1205
    assert py <= 508 and py + ph >= 532 and py >= 500 and py + ph <= 540


def test_the_game_data_update_restarts_and_its_download_is_accepted() -> None:
    """Owner ruling (autonomy, 2026-11-17): the game's own data update is what any player accepts. Mid-career "Data
    Update" only offers Title Screen (a restart gets there too); "Data Download" on the title screen taps OK, carat
    check first. The bot sat 4 hours on these two before."""
    update, download = REG.get("data_update"), REG.get("data_download")
    assert (update.kind, update.action) == ("error", "restart")
    assert (download.kind, download.action, download.button) == ("info", "tap", "download_ok_button")
    ok = LIB.find(fx(TITLE_DOWNLOAD).image, "download_ok_button")
    assert ok is not None and 1000 < ok.box[0] < 1150  # the OK, not the Cancel at x 778
    assert download.ocr_confirm
    assert REG.get("update").action == "pause"  # an app update (Steam) still waits for the owner


def test_no_prompt_box_without_a_button_row() -> None:
    assert prompt_box(fx("inspiration_go/golden-b-29b058928dd8.png").image, LIB) is None


# --- identify (fast: OCR faked) ---------------------------------------------------------------------------------------


def test_title_identifies_a_rest_dialog() -> None:
    f = fx("rest_confirm/golden-b-f5af51ef2ada.png")
    spec = REG.identify(f, guess(f), FakeOcr(title="Rest"), LIB)
    assert spec is not None and spec.id == "rest_confirm"


def test_ocr_noise_still_matches() -> None:
    f = fx("race_entry/golden-b-e2ccb2121ac4.png")
    spec = REG.identify(f, guess(f), FakeOcr(title="Race Detalls", prompt="Enter race ?"), LIB)
    assert spec is not None and spec.id == "race_entry"


def test_unknown_title_is_none() -> None:
    f = fx("rest_confirm/golden-b-f5af51ef2ada.png")
    logs: list[str] = []
    reg = DialogRegistry(REG.specs, log=logs.append)
    assert reg.identify(f, guess(f), FakeOcr(title="Something New", prompt="Never seen"), LIB) is None
    assert logs and "Something New" in logs[0]  # logged with the text read


@pytest.mark.parametrize(
    ("title", "dialog_id"),
    [("Use Alarm Clock", "alarm_clock")],  # goal_failed: named by its real frame since 2026-11-16 (test below)
)
def test_the_lost_goal_race_retry_dialogs_pause_until_a_real_frame_exists(title: str, dialog_id: str) -> None:
    # No frame of these exists (2026-11-14): text-identified, they pause; nothing is tapped and nothing is Escaped
    # (Escape on Try Again would give the retry up, and the career with it)
    f = fx("rest_confirm/golden-b-f5af51ef2ada.png")
    spec = REG.identify(f, guess(f), FakeOcr(title=title), LIB)
    assert spec is not None and spec.id == dialog_id
    assert spec.action == "pause" and not spec.verified and spec.button is None


def test_the_ten_carat_alarm_clock_purchase_is_the_carat_dialog() -> None:
    # out of alarm clocks the game sells one for 10 carats: Escape and pause (the carat entry), never OK
    f = fx("rest_confirm/golden-b-f5af51ef2ada.png")
    ocr = FakeOcr(title="Purchase Alarm Clock", prompt="Purchase 1 Alarm Clock for 10 Carats?")
    spec = REG.identify(f, guess(f), ocr, LIB)
    assert spec is not None and spec.id == "carat"


def test_two_matches_is_none(tmp_path: Path) -> None:
    reg = load(tmp_path, [CARAT, REST, {**REST, "id": "rest_again"}])
    f = fx("rest_confirm/golden-b-f5af51ef2ada.png")
    assert reg.identify(f, guess(f), FakeOcr(title="Rest"), LIB) is None


def test_only_entries_for_the_guessed_screen() -> None:
    f = fx("rest_confirm/golden-b-f5af51ef2ada.png")
    assert REG.identify(f, ScreenGuess(Screen.CAREER_TURN, 1.0), FakeOcr(title="Rest"), LIB) is None


def with_carat_icon(image: np.ndarray, at: tuple[int, int] = (600, 400)) -> np.ndarray:
    """A dialog frame with the carat icon pasted in (from the Recover TP fixture)."""
    out = image.copy()
    x, y, w, h = LIB.meta["carat_icon"]["box"]
    out[at[1] : at[1] + h, at[0] : at[0] + w] = img(CARAT_FIX)[y : y + h, x : x + w]
    return out


REST_FIX = DLG / "rest_confirm" / "golden-b-f5af51ef2ada.png"


def test_carat_beats_everything() -> None:
    # (the Recover TP list itself is now the TP-item entry while its only carat is the Carats row's: see below)
    f = Frame(image=with_carat_icon(img(REST_FIX)), t=1.0, viewport=VP)
    spec = REG.identify(f, guess(f), FakeOcr(title="Rest", prompt="Enter race?"), LIB)
    assert spec is not None and spec.id == "carat" and spec.action == "pause"


def test_carat_icon_beats_the_guess() -> None:  # the classifier said dialog, the icon is there anyway
    f = Frame(image=with_carat_icon(img(REST_FIX)), t=1.0, viewport=VP)
    spec = REG.identify(f, ScreenGuess(Screen.DIALOG, 1.0), FakeOcr(title="Rest"), LIB)
    assert spec is not None and spec.id == "carat"


@pytest.mark.parametrize(("dialog_id", "path"), FIXTURE_DIALOGS, ids=[f"{d}-{p.stem}" for d, p in FIXTURE_DIALOGS])
def test_no_dialog_showing_carats_is_ever_tapped(dialog_id: str, path: Path) -> None:
    """Hard rule: whatever the dialog, a carat on it makes it the carat entry: pause, no button, no tap."""
    f = Frame(image=with_carat_icon(img(path)), t=1.0, viewport=VP)
    spec = REG.identify(f, guess(f), FakeOcr(title="Rest", prompt="Enter race?"), LIB)
    assert spec is not None and spec.id == "carat"
    assert spec.action == "pause" and spec.button is None and spec.checkbox is None


@pytest.mark.parametrize("where", ["title", "prompt"])
def test_the_word_carat_read_on_a_dialog_is_a_carat_dialog(where: str) -> None:
    f = fx("race_entry/golden-b-e2ccb2121ac4.png")
    ocr = FakeOcr(title="Race Details", prompt="Enter race?")
    setattr(ocr, where, "Use 50 Carats?")
    spec = REG.identify(f, guess(f), ocr, LIB)
    assert spec is not None and spec.id == "carat"


@pytest.mark.parametrize(
    ("name", "x"), [("live-20261118-153035-career.png", 683), ("live-20261118-141954-title.png", 1092)]
)
def test_retry_button_on_the_connection_error_dialog(name: str, x: int) -> None:
    # The dialog sits in the portrait game view during a career and in the middle of the landscape title screen.
    m = LIB.find(fx(f"connection_error/{name}").image, "retry_button")
    assert m is not None and abs(m.center[0] - x) <= 10 and abs(m.center[1] - 704) <= 10


def test_an_error_dialog_may_tap_only_when_verified_with_a_button(tmp_path: Path) -> None:
    retry = {"id": "connection_error", "kind": "error", "screens": ["dialog"], "title": ["Connection Error"]}
    load(tmp_path, [CARAT, {**retry, "action": "tap", "button": "retry_button", "verified": True}])
    with pytest.raises(RegistryError, match="needs a button"):
        load(tmp_path, [CARAT, {**retry, "action": "tap", "verified": True}])
    with pytest.raises(RegistryError, match="error dialog"):
        load(tmp_path, [CARAT, {**retry, "action": "back", "verified": True}])


def test_go_button_on_inspiration_frame() -> None:
    f = fx("inspiration_go/golden-b-29b058928dd8.png")
    ocr = FakeOcr()
    spec = REG.identify(f, guess(f), ocr, LIB)
    assert spec is not None and spec.id == "inspiration_go" and spec.action == "tap"
    m = LIB.find(f.image, "go_button")
    assert m is not None and abs(m.center[0] - 552) <= 10 and abs(m.center[1] - 886) <= 10
    assert ocr.boxes == []  # the template decided; no OCR


# --- checkbox (fact D1) -----------------------------------------------------------------------------------------------

TICKED = "rest_confirm/golden-b-f5af51ef2ada.png"
UNTICKED = "rest_confirm/golden-b-6930fb7db822.png"


def test_checkbox_states() -> None:  # fact D1
    assert checkbox_ticked(fx(TICKED), LIB) is True
    assert checkbox_ticked(fx(UNTICKED), LIB) is False


def test_no_checkbox_is_none() -> None:
    assert checkbox_ticked(fx("race_entry/golden-b-e2ccb2121ac4.png"), LIB) is None


def actor(dev: FakeDevice) -> Actor:
    return Actor(dev, LIB, FakeOcr(), log=lambda s: None)


def test_ensure_unticked_taps_box_then_verifies() -> None:
    ticked, unticked = img(DLG / TICKED), img(DLG / UNTICKED)
    dev = FakeDevice([ticked, ticked, unticked], VP)  # read, the actor's fresh frame, read again
    assert ensure_unticked(actor(dev), dev.frame, LIB, "rest_confirm:checkbox") is True
    assert len(dev.clicks) == 1
    p, label = dev.clicks[0]
    m = LIB.find(ticked, "checkbox")
    assert m is not None
    x, y, w, h = m.box
    assert x <= p.x * 1920 <= x + w and y <= p.y * 1080 <= y + h  # inside the box
    assert label == "rest_confirm:checkbox"


def test_ensure_unticked_gives_up_after_two_taps() -> None:  # the box stays ticked
    dev = FakeDevice([img(DLG / TICKED)], VP)
    assert ensure_unticked(actor(dev), dev.frame, LIB) is False and len(dev.clicks) == 2


def test_ensure_unticked_leaves_an_unticked_box_alone() -> None:
    dev = FakeDevice([img(DLG / UNTICKED)], VP)
    assert ensure_unticked(actor(dev), dev.frame, LIB) is True and dev.clicks == []


def test_ensure_unticked_without_a_box_is_unsure() -> None:
    dev = FakeDevice([img(DLG / "race_entry" / "golden-b-e2ccb2121ac4.png")], VP)
    assert ensure_unticked(actor(dev), dev.frame, LIB) is False and dev.clicks == []


def test_ensure_unticked_never_taps_with_a_carat_on_screen() -> None:
    dev = FakeDevice([with_carat_icon(img(DLG / TICKED))], VP)
    with pytest.raises(CaratBlocked):
        ensure_unticked(actor(dev), dev.frame, LIB)
    assert dev.clicks == []


# --- M4 Task 12: the Complete Career confirm ----------------------------------------------------------------------


@pytest.mark.slow
def test_complete_career_confirm_is_not_a_carat() -> None:  # Global Constraints: carat false positive
    from umabot.navigation.carat_guard import carat_visible
    from umabot.perception.ocr.rapid import Ocr

    f = fx("complete_career_confirm/dev-d-ccb81a3eb878.png")
    assert not carat_visible(f, LIB)
    spec = REG.identify(f, guess(f), Ocr(), LIB)
    assert spec is not None and spec.id == "complete_career_confirm"
    pasted = Frame(image=with_carat_icon(f.image), t=1.0, viewport=VP)
    fired = REG.identify(pasted, guess(pasted), Ocr(), LIB)
    assert fired is not None and fired.id == "carat"  # and a carat on it still fires


def test_complete_career_confirm_is_a_verified_commit_with_a_finish_button() -> None:
    spec = REG.get("complete_career_confirm")
    assert (spec.kind, spec.button, spec.verified, spec.checkbox) == ("commit", "finish_button", True, None)
    assert set(spec.then) == {"loading", "result"}


# --- a race watched because View Results is locked (live 2026-11-14, dev-m4a) -----------------------------------------

TROPHY = "trophy_won/dev-m4a-cbaa83e63e45.png"
TROPHY_PRESSED = ROOT / "tests" / "fixtures" / "race_watch" / "dev-m4a-75e1a1947b35.png"  # Close being pressed
PLAYBACK = "race_playback/dev-m4a-3253e1c4aa5b.png"  # Landscape selected, "Do not show again" unticked
PLAYBACK_PORTRAIT = ROOT / "tests" / "fixtures" / "race_watch" / "dev-m4a-dd25db042860.png"  # Portrait, fading out


def test_the_trophy_won_popup_is_a_reward_named_before_the_carat_check() -> None:
    f = fx(TROPHY)
    assert carat_visible(f, LIB)  # its reward row shows the carat icon ...
    ocr = FakeOcr(title="Use 50 Carats?", prompt="Purchase Carats")
    spec = REG.identify(f, guess(f), ocr, LIB)
    assert spec is not None and spec.id == "trophy_won"  # ... and it is named by its lettering, no OCR read
    assert (spec.kind, spec.action, spec.button) == ("reward", "tap", "close_button") and ocr.boxes == []
    pressed = frame(TROPHY_PRESSED)  # Close being pressed: sparkles hide it, the classifier can't call it a popup
    named = REG.identify(pressed, guess(pressed), ocr, LIB)
    assert named is not None and named.id == "trophy_won"


def test_the_reward_area_holds_the_carat_icon_and_not_the_close_button() -> None:
    f = fx(TROPHY)
    area = reward_area(f.image, REG.get("trophy_won"), LIB)
    icon, close = LIB.find(f.image, "carat_icon"), LIB.find(f.image, "close_button")
    assert area is not None and icon is not None and close is not None
    ax, ay, aw, ah = area
    x, y, w, h = icon.box
    assert ax <= x and ay <= y and x + w <= ax + aw and y + h <= ay + ah
    assert not inside(*close.center, area)


def paste_carat(image: np.ndarray, x: int, y: int) -> np.ndarray:
    out = image.copy()
    cx, cy, w, h = LIB.meta["carat_icon"]["box"]
    out[y : y + h, x : x + w] = img(CARAT_FIX)[cy : cy + h, cx : cx + w]
    return out


@pytest.mark.parametrize(
    ("x", "y"),
    [(600, 400), (560, 600), (300, 740), (291, 480)],  # in the trophy art, beside the reward, over Close, above it
)
def test_a_carat_anywhere_else_on_the_trophy_popup_makes_it_a_carat_dialog(x: int, y: int) -> None:
    f = Frame(image=paste_carat(fx(TROPHY).image, x, y), t=1.0, viewport=VP)
    spec = REG.identify(f, guess(f), FakeOcr(), LIB)
    assert spec is not None and spec.id == "carat"


def test_a_trophy_popup_with_another_button_is_a_carat_dialog() -> None:
    # A confirm (OK/Cancel) under the lettering is something that may cost: never the reward
    image = fx(TROPHY).image.copy()
    image[688:722, 658:710] = img(DLG / PLAYBACK)[688:722, 658:710]  # the OK label
    f = Frame(image=image, t=1.0, viewport=VP)
    assert LIB.find(image, "ok_button") is not None
    spec = REG.identify(f, ScreenGuess(Screen.POPUP, 1.0), FakeOcr(), LIB)
    assert spec is not None and spec.id == "carat"


def test_without_its_lettering_the_trophy_popup_is_a_carat_dialog() -> None:
    image = fx(TROPHY).image.copy()
    image[230:295, 360:790] = 120
    f = Frame(image=image, t=1.0, viewport=VP)
    spec = REG.identify(f, ScreenGuess(Screen.POPUP, 1.0), FakeOcr(), LIB)
    assert spec is not None and spec.id == "carat"


# M7 dailies Task 3: the gift box's "You collected the above presents!" lists Carats 530 first (live 2026-11-21)
PRESENTS = ["presents_collected/live-20261121-046eebf1bdb5.png", "presents_collected/live-20261121-e82dda8ec034.png"]


@pytest.mark.parametrize("rel", PRESENTS)
def test_presents_collected_with_carats_is_a_reward_not_carat_dialog(rel: str) -> None:
    f = fx(rel)
    assert carat_visible(f, LIB)  # its Carats row shows the icon ...
    g = guess(f)
    assert g.screen is Screen.POPUP  # ... the classifier's carat_dialog rule doesn't win on it ...
    ocr = FakeOcr(title="Use 50 Carats?", prompt="Purchase Carats")
    spec = REG.identify(f, g, ocr, LIB)
    assert spec is not None and spec.id == "presents_collected"  # ... and its lettering names it, no OCR read
    assert (spec.kind, spec.action, spec.button) == ("reward", "tap", "close_button") and ocr.boxes == []
    area = reward_area(f.image, spec, LIB)
    icon, close = LIB.find(f.image, "carat_icon"), LIB.find(f.image, "close_button")
    assert area is not None and icon is not None and close is not None
    ax, ay, aw, ah = area
    x, y, w, h = icon.box
    assert ax <= x and ay <= y and x + w <= ax + aw and y + h <= ay + ah
    assert not inside(*close.center, area)


@pytest.mark.parametrize(
    ("x", "y"),
    [(293, 230), (600, 400), (293, 900), (560, 600)],  # the second row's icon, the list, over the lettering, mid-list
)
def test_a_carat_anywhere_else_on_presents_collected_makes_it_a_carat_dialog(x: int, y: int) -> None:
    f = Frame(image=paste_carat(fx(PRESENTS[0]).image, x, y), t=1.0, viewport=VP)
    spec = REG.identify(f, guess(f), FakeOcr(), LIB)
    assert spec is not None and spec.id == "carat"


def test_a_carat_dialog_guess_is_never_a_reward() -> None:
    f = fx(TROPHY)
    spec = REG.identify(f, ScreenGuess(Screen.CARAT_DIALOG, 1.0), FakeOcr(), LIB)
    assert spec is not None and spec.id == "carat"


REWARD = {
    "id": "trophy_won",
    "kind": "reward",
    "screens": ["popup"],
    "template": "trophy_won",
    "action": "tap",
    "button": "close_button",
    "verified": True,
}


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"button": "ok_button"}, "nothing else"),
        ({"action": "back", "button": None}, "nothing else"),
        ({"template": None, "title": ["Trophy Won!"]}, "template only"),
        ({"title": ["Trophy Won!"]}, "template only"),
        ({"screens": ["dialog"]}, "a popup"),
        ({"screens": ["popup", "dialog"]}, "a popup"),
        ({"verified": False}, "unverified|real frame"),
        ({"option": "playback_portrait"}, "option"),
    ],
)
def test_a_reward_entry_may_only_close(tmp_path: Path, change: dict[str, object], message: str) -> None:
    load(tmp_path, [CARAT, REWARD])
    with pytest.raises(RegistryError, match=message):
        load(tmp_path, [CARAT, {**REWARD, **change}])


def test_the_unlock_requirements_and_race_playback_entries() -> None:
    unlock = REG.get("unlock_requirements")
    assert (unlock.kind, unlock.action, unlock.button, unlock.then) == ("info", "tap", "close_button", ("paddock",))
    playback = REG.get("race_playback")
    assert (playback.kind, playback.button, playback.checkbox, playback.option) == (
        "commit",
        "ok_button",
        "untick",
        "playback_portrait",
    )
    f = fx(PLAYBACK)
    spec = REG.identify(f, guess(f), FakeOcr(title="Race Playback"), LIB)
    assert spec is not None and spec.id == "race_playback"
    f = fx("unlock_requirements/dev-m4a-1eeb44347a9b.png")
    spec = REG.identify(f, guess(f), FakeOcr(title="Unlock Requirements"), LIB)
    assert spec is not None and spec.id == "unlock_requirements"


def test_the_race_playback_title_band_and_checkbox() -> None:
    band = title_band(fx(PLAYBACK).image)
    assert band is not None and abs(band[1] - 321) <= 2
    assert checkbox_ticked(fx(PLAYBACK), LIB) is False  # grey tick: unticked, as it opened


def test_option_states() -> None:
    assert option_selected(fx(PLAYBACK), LIB, "playback_portrait") is False  # Landscape selected
    assert option_selected(frame(PLAYBACK_PORTRAIT), LIB, "playback_portrait") is True
    assert option_selected(fx(TICKED), LIB, "playback_portrait") is None  # no such option on the Rest confirm


def test_ensure_option_taps_the_portrait_radio_then_verifies() -> None:
    landscape, portrait = img(DLG / PLAYBACK), img(PLAYBACK_PORTRAIT)
    dev = FakeDevice([landscape, landscape, portrait], VP)  # read, the actor's fresh frame, read again
    assert ensure_option(actor(dev), dev.frame, LIB, "playback_portrait", "race_playback:option") is True
    assert len(dev.clicks) == 1
    p, label = dev.clicks[0]
    assert abs(p.x * 1920 - 590) <= 6 and abs(p.y * 1080 - 458) <= 6  # the Portrait radio (owner: ref 590, 458)
    assert label == "race_playback:option"


def test_ensure_option_gives_up_after_two_taps_and_leaves_a_selected_one_alone() -> None:
    dev = FakeDevice([img(DLG / PLAYBACK)], VP)
    assert ensure_option(actor(dev), dev.frame, LIB, "playback_portrait") is False and len(dev.clicks) == 2
    dev = FakeDevice([img(PLAYBACK_PORTRAIT)], VP)
    assert ensure_option(actor(dev), dev.frame, LIB, "playback_portrait") is True and dev.clicks == []
    dev = FakeDevice([img(DLG / TICKED)], VP)
    assert ensure_option(actor(dev), dev.frame, LIB, "playback_portrait") is False and dev.clicks == []


def test_ensure_option_never_taps_with_a_carat_on_screen() -> None:
    dev = FakeDevice([paste_carat(img(DLG / PLAYBACK), 300, 200)], VP)  # (600, 400) would cover the option itself
    assert option_selected(dev.frame(), LIB, "playback_portrait") is False
    with pytest.raises(CaratBlocked):
        ensure_option(actor(dev), dev.frame, LIB, "playback_portrait")
    assert dev.clicks == []


def test_only_a_commit_dialog_names_an_option(tmp_path: Path) -> None:
    info = {"id": "x", "kind": "info", "screens": ["popup"], "title": ["X"], "action": "back", "verified": True}
    with pytest.raises(RegistryError, match="option"):
        load(tmp_path, [CARAT, {**info, "option": "playback_portrait"}])
    with pytest.raises(RegistryError, match="not in the template library"):
        load(tmp_path, [CARAT, {**REST, "option": "nope"}])


def test_the_recreation_picker_is_never_taken_for_the_recreation_confirm() -> None:
    # Both have the green "Recreation" title; the picker has no OK (AkiraVD frames, tests/fixtures/screens/
    # recreation_picker). Called a dialog (its trainee tag not drawn yet), it must stay unnamed: confirming it would
    # look for a checkbox and an OK it doesn't have.
    pick = ROOT / "tests" / "fixtures" / "screens" / "recreation_picker" / "akiravd-panel_riko_step3.png"
    f = frame(pick)
    assert REG.identify(f, ScreenGuess(Screen.DIALOG, 1.0), FakeOcr(title="Recreation"), LIB) is None
    confirm = fx("recreation_confirm/dev-a-39b19a3cf03b.png")
    spec = REG.identify(confirm, guess(confirm), FakeOcr(title="Recreation"), LIB)
    assert spec is not None and spec.id == "recreation_confirm"


# --- the Grand Concert finale (live 2026-11-14, dev-m4a) and the dialogs after Finish (dev-d) -------------------------


def test_an_info_dialog_that_taps_may_untick_its_box_first(tmp_path: Path) -> None:  # the Epithet
    tap = {"id": "x", "kind": "info", "screens": ["unknown"], "title": ["X"], "action": "tap", "button": "ok_button"}
    load(tmp_path, [CARAT, {**tap, "checkbox": "untick", "verified": True}])
    with pytest.raises(RegistryError, match="checkbox"):  # Escaped, not tapped: nothing to untick for
        load(tmp_path, [CARAT, {**tap, "action": "back", "checkbox": "untick", "verified": True}])


def test_only_a_commit_dialog_opens_another_commit_dialog(tmp_path: Path) -> None:
    second = {**REST, "id": "second", "title": ["Second"]}
    load(tmp_path, [CARAT, {**REST, "opens": "second"}, second])
    with pytest.raises(RegistryError, match="not a commit dialog"):
        load(tmp_path, [CARAT, {**REST, "opens": "nope"}])
    info = {"id": "x", "kind": "info", "screens": ["popup"], "title": ["X"], "action": "back", "verified": True}
    with pytest.raises(RegistryError, match="not a commit dialog"):
        load(tmp_path, [CARAT, {**REST, "opens": "x"}, info])
    with pytest.raises(RegistryError, match="only a commit dialog's confirm"):
        load(tmp_path, [CARAT, {**info, "opens": "rest_confirm"}, REST])
    with pytest.raises(RegistryError, match="only a commit dialog's confirm"):
        load(tmp_path, [CARAT, {**REST, "opens": "rest_confirm"}])


def test_the_grand_concert_start_opens_confirm_playback() -> None:
    assert REG.get("concert_start").opens == "concert_playback"
    playback = REG.get("concert_playback")
    assert (playback.kind, playback.button, playback.option, playback.checkbox) == (
        "commit",
        "ok_button",
        "concert_portrait",
        None,
    )


@pytest.mark.parametrize(
    ("dialog_id", "name", "ocr"),
    [
        ("concert_playback", "dev-m4a-34ce90a9f2c6", FakeOcr(title="Cudn", prompt="LandscapePortrait")),  # real reads
        ("concert_playback", "golden-c-cfb520457362", FakeOcr()),
        ("sparks_keep", "dev-d-8bfee3ed1309", FakeOcr("Confirmation", "You won't be able to reroll Sparks later.")),
        ("career_summary", "dev-d-6f4ea5823c07", FakeOcr()),  # no title band: its tabs name it
        ("epithet", "dev-d-57cb98bff1cf", FakeOcr(title="Epithet")),
        ("rewards_collected", "dev-d-856c7481f880", FakeOcr("Rewards Collected", "You earned the above rewards!")),
        ("career_complete_popup", "dev-d-c58b04a6cfce", FakeOcr(title="Career Complete")),
        ("career_complete_home", "live-20261116-052949", FakeOcr(title="Career Complete")),  # To Home, no Close
        ("story_unlocked", "dev-d-9f2222cbd045", FakeOcr("Story Unlocked", "It is possible to unlock an Event Story.")),
        # live 2026-11-17 Kitasan turn 72: the 18-song reward, Girls' Legend U, over the Grand Concert
        ("song_acquired", "live-20261117-195752", FakeOcr("Song Acquired", "You got a new song!")),
    ],
)
def test_the_dialogs_after_finish_and_the_finale_are_named(dialog_id: str, name: str, ocr: FakeOcr) -> None:
    f = fx(f"{dialog_id}/{name}.png")
    spec = REG.identify(f, guess(f), ocr, LIB)
    assert spec is not None and spec.id == dialog_id


def test_the_epithet_needs_its_title_too() -> None:
    # Its Confirm! alone is not enough (other green Confirm buttons score 0.84-0.88 on that template).
    f = fx("epithet/dev-d-57cb98bff1cf.png")
    assert REG.identify(f, guess(f), FakeOcr(title="Strategy"), LIB) is None


def test_the_portrait_option_on_confirm_playback() -> None:
    assert option_selected(fx("concert_playback/dev-m4a-34ce90a9f2c6.png"), LIB, "concert_portrait") is False
    assert option_selected(fx("concert_playback/dev-m4a-1dd386743fbe.png"), LIB, "concert_portrait") is True
    assert option_selected(fx("concert_playback/golden-c-cfb520457362.png"), LIB, "concert_portrait") is False


def test_the_epithet_box_reads_unticked_as_recorded() -> None:  # grey tick (dev-d 57cb98bff1cf, f55ef95713ac)
    assert checkbox_ticked(fx("epithet/dev-d-57cb98bff1cf.png"), LIB) is False


def test_no_dialog_after_finish_names_a_forbidden_button() -> None:
    # Reroll Sparks (TP), Edit Team, the summary's Change: none is ever a registry button.
    buttons = {s.button for s in REG.specs}
    assert "reroll_sparks" not in buttons and REG.get("career_complete_popup").button == "close_button"


# --- career-start and after-restart splash pages (live 2026-11-15) ------------------------------------------------


@pytest.mark.parametrize(
    ("dialog_id", "name"),
    [("goal_splash", "live-20261115-093532"), ("outing_login_bonus", "live-20261115-101147")],
)
def test_the_splash_pages_are_named_by_their_lettering_and_tapped_there(dialog_id: str, name: str) -> None:
    f = fx(f"{dialog_id}/{name}.png")
    ocr = FakeOcr()
    spec = REG.identify(f, ScreenGuess(Screen.UNKNOWN, 0.0), ocr, LIB)
    assert spec is not None and spec.id == dialog_id and ocr.boxes == []  # the template names it: no OCR read
    assert (spec.kind, spec.action, spec.button) == ("info", "tap", spec.template)
    assert LIB.find(f.image, spec.button) is not None


@pytest.mark.parametrize(
    "path",
    [
        "login_bonus/live-20261120-142717.png",  # live 2026-11-20, after a restart past the reset (night)
        "login_bonus/live-20261120-142722.png",  # its next page (tomorrow's reward)
        "../screens/unknown/golden-e-b7197c41be78.png",  # the same page by day (golden-e)
        "../screens/unknown/golden-e-73804fa855b7.png",
    ],
)
def test_the_login_bonus_page_is_named_and_fast_forwarded(path: str) -> None:
    f = fx(path)
    ocr = FakeOcr()
    spec = REG.identify(f, ScreenGuess(Screen.UNKNOWN, 0.0), ocr, LIB)
    assert spec is not None and spec.id == "login_bonus" and ocr.boxes == []
    assert (spec.kind, spec.action, spec.button) == ("info", "tap", "scene_skip")
    skip = LIB.find(f.image, "scene_skip")
    assert skip is not None and skip.center[0] > 850 and skip.center[1] > 980  # the bottom-right fast-forward
    assert not carat_visible(f, LIB)  # the carat it hands out is not the carat icon: the tap's guard lets it through


def test_all_rewards_earned_is_an_info_popup_closed_with_close() -> None:  # live 2026-11-20 after Kitasan's S+
    f = fx("all_rewards_earned/live-20261120-143840.png")
    ocr = FakeOcr()  # OCR read its title as "" and the line above Close as "ad": the lettering names it
    spec = REG.identify(f, ScreenGuess(Screen.POPUP, 0.0), ocr, LIB)
    assert spec is not None and spec.id == "all_rewards_earned" and ocr.boxes == []
    assert (spec.kind, spec.action, spec.button) == ("info", "tap", "close_button")
    assert LIB.find(f.image, "close_button") is not None


def test_the_mid_career_goal_splash_is_named_too() -> None:  # dev-m4a 2b05dd3198fb: "1 Turn to Reach Goal"
    from umabot.perception.dataset import Dataset

    root = ROOT / "datasets"
    if not (root / "sessions.json").exists():
        pytest.skip("no datasets/")
    f = Frame(image=Dataset(root).image("2b05dd3198fb"), t=1.0, viewport=VP)
    spec = REG.identify(f, ScreenGuess(Screen.UNKNOWN, 0.0), FakeOcr(), LIB)
    assert spec is not None and spec.id == "goal_splash"


def test_the_title_is_read_from_the_front_dialog_not_the_picker_behind_it() -> None:
    # live 2026-11-15 turn 53: the partner picker's dimmed band (y 252) passed as green above the confirm's (y 321);
    # the title was read from the picker's and the confirm went unnamed
    f = fx("recreation_confirm/live-20261115-222008.png")
    band = title_band(f.image, LIB)
    assert band is not None and band[1] == 321
    spec = REG.identify(f, guess(f), FakeOcr(title="Recreation"), LIB)
    assert spec is not None and spec.id == "recreation_confirm"


# --- Recover TP with a Toughness 30 item (live 2026-11-15; owner rule: TP items may be spent, carats never) --------

TP_LIST = DLG / "recover_tp_list" / "live-20261115-225917.png"
CARAT_ROW_ICON = (287, 118, 72, 72)  # the Carats row's icon on the list (the carat_icon match)


@pytest.mark.parametrize("path", [TP_LIST, CARAT_FIX], ids=["live-2026-11-15", "m1-2026-11-12"])
def test_the_recover_tp_list_is_the_item_entry_and_taps_the_toughness_row_only(path: Path) -> None:
    f = frame(path)
    assert carat_visible(f, LIB)  # its Carats row shows the icon ...
    for g in (guess(f), ScreenGuess(Screen.CARAT_DIALOG, 1.0)):  # ... whatever the classifier says
        ocr = FakeOcr(title="Use 50 Carats?", prompt="Purchase Carats")
        spec = REG.identify(f, g, ocr, LIB)
        assert spec is not None and spec.id == "recover_tp_list" and spec.kind == "item" and ocr.boxes == []
    target = item_target(f.image, REG.get("recover_tp_list"), LIB)
    assert target is not None
    (x, y), area = target
    assert abs(x - 763) <= 12 and abs(y - 269) <= 12  # Toughness 30's Use, never the Carats row's (763, 151)
    ax, ay, aw, ah = area
    cx, cy, cw, ch = CARAT_ROW_ICON
    assert ax <= cx and ay <= cy and cx + cw <= ax + aw and cy + ch <= ay + ah  # the icon is inside the area ...
    assert not inside(x, y, area) and y - (ay + ah) >= 40  # ... and the tap far below it


@pytest.mark.parametrize(
    "at", [(600, 400), (700, 140), (300, 240), (500, 900)]
)  # Use buttons, the Toughness row, Close
def test_a_carat_anywhere_else_on_the_recover_tp_list_makes_it_the_carat_dialog(at: tuple[int, int]) -> None:
    f = Frame(image=with_carat_icon(img(TP_LIST), at), t=1.0, viewport=VP)
    spec = REG.identify(f, guess(f), FakeOcr(), LIB)
    assert spec is not None and spec.id == "carat"


def test_without_its_toughness_row_the_recover_tp_list_is_the_carat_dialog() -> None:  # none held: no row to use
    image = img(TP_LIST).copy()
    image[225:330, 270:830] = 245
    f = Frame(image=image, t=1.0, viewport=VP)
    spec = REG.identify(f, guess(f), FakeOcr(), LIB)
    assert spec is not None and spec.id == "carat"


def test_a_recover_tp_list_with_ok_or_cancel_is_the_carat_dialog() -> None:  # a confirm over it may cost carats
    image = img(TP_LIST).copy()
    image[688:722, 658:710] = img(DLG / PLAYBACK)[688:722, 658:710]  # an OK label
    f = Frame(image=image, t=1.0, viewport=VP)
    assert LIB.find(image, "ok_button") is not None
    spec = REG.identify(f, guess(f), FakeOcr(), LIB)
    assert spec is not None and spec.id == "carat"


@pytest.mark.parametrize(
    ("dialog_id", "name", "ocr"),
    [
        ("recover_tp_confirm", "live-20261115-230038", FakeOcr(title="Recover TP")),
        ("recover_tp_done", "live-20261115-230101", FakeOcr("Recover TP", "Used 1 Toughness 30 to restore 30 TP.")),
    ],
)
def test_the_toughness_confirm_and_its_result_are_named(dialog_id: str, name: str, ocr: FakeOcr) -> None:
    f = fx(f"{dialog_id}/{name}.png")
    assert not carat_visible(f, LIB)
    spec = REG.identify(f, guess(f), ocr, LIB)
    assert spec is not None and spec.id == dialog_id and spec.action == "tap"


ITEM = {
    "id": "recover_tp_list",
    "kind": "item",
    "screens": ["popup"],
    "template": "tp_item_row",
    "action": "tap",
    "item_area": [-100, -125, 110, 110],
    "tap_offset": [387, 38],
    "anchors": ["tp_list_title"],
    "tap_check": "tp_use",
    "during": "open_recover_tp",
    "verified": True,
}


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"action": "back"}, "taps"),
        ({"template": None}, "template"),
        ({"title": ["Recover TP"]}, "template only"),
        ({"item_area": None}, "item_area"),
        ({"tap_offset": None}, "tap_offset"),
        ({"tap_offset": [-60, -90]}, "inside"),  # a tap inside the area allowed to show carats
        ({"button": "close_button"}, "button"),
        ({"verified": False}, "unverified|real frame"),
        ({"anchors": []}, "anchors"),
        ({"tap_check": None}, "tap_check"),
        ({"during": None}, "during"),
    ],
)
def test_an_item_entry_is_checked(tmp_path: Path, change: dict[str, object], message: str) -> None:
    load(tmp_path, [CARAT, ITEM])
    with pytest.raises(RegistryError, match=message):
        load(tmp_path, [CARAT, {**ITEM, **change}])


def test_only_an_item_entry_has_an_item_area(tmp_path: Path) -> None:
    with pytest.raises(RegistryError, match=r"item_area|tap_offset"):
        load(tmp_path, [CARAT, {**REST, "item_area": [0, 0, 10, 10]}])


@pytest.mark.parametrize(
    ("what", "box"),
    [
        ("its list title", (480, 30, 160, 45)),  # no "Recover TP" header: not this list
        ("the Carats row icon", (282, 112, 84, 84)),  # its own carat icon missing: not the list as captured
        ("the Use where the tap lands", (715, 245, 100, 50)),  # no Use under the tap
    ],
)
def test_the_item_list_needs_every_positive_anchor(what: str, box: tuple[int, int, int, int]) -> None:
    # security review 2026-11-16: a popup laid out like the list (a "Toughness 30" row, a button at +387,+38) must not
    # be taken for it
    image = img(TP_LIST).copy()
    x, y, w, h = box
    image[y : y + h, x : x + w] = 245
    f = Frame(image=image, t=1.0, viewport=VP)
    spec = REG.identify(f, guess(f), FakeOcr(), LIB)
    assert spec is None or spec.id != "recover_tp_list", what


def test_the_recover_tp_entries_belong_to_the_refill_edge_and_its_ok_reads_for_carats() -> None:
    for d in ("recover_tp_list", "recover_tp_confirm", "recover_tp_done"):
        assert REG.get(d).during == "open_recover_tp"
    assert REG.get("recover_tp_confirm").ocr_confirm


def test_the_synthetic_carat_fixture_is_the_list_without_its_toughness_row() -> None:  # none held
    f = fx("carat/synthetic-m1-no-toughness-row.png")
    spec = REG.identify(f, guess(f), FakeOcr(), LIB)
    assert spec is not None and spec.id == "carat"


def test_the_try_again_offer_is_a_commit_the_policy_confirms_and_pauses_as_an_interrupt() -> None:
    # live 2026-11-16 (Kikuka Sho, 7th): named by its Try Again button; met unopened it pauses (Escape would give the
    # retry up, and the career with it); opened by tap_placing, the race flow decides and confirms
    f = fx("goal_failed/live-20261116-023533.png")
    spec = REG.identify(f, guess(f), FakeOcr(title="Try Again"), LIB)
    assert spec is not None and spec.id == "goal_failed"
    assert (spec.kind, spec.action, spec.button) == ("commit", "pause", "try_again_button")
    m = LIB.find(f.image, "try_again_button")
    assert m is not None and abs(m.center[0] - 686) <= 12 and abs(m.center[1] - 774) <= 12


def test_a_concert_confirm_and_a_resumed_career_may_land_on_a_result() -> None:
    # live 2026-11-16: the concert's live passed unseen and the result stood still; a restart resumed on a concert
    # result: each waited 20 s ("frozen") and restarted the game, six times in a day
    from umabot.navigation.graph import ScreenGraph

    assert Screen.RESULT in REG.get("concert_start").then
    graph = ScreenGraph.load(ROOT / "config" / "graph.yaml")
    assert Screen.RESULT in graph.edge("resume_career").dst


def test_ensure_ticked_taps_an_unticked_box_then_verifies() -> None:
    # 2026-11-16: Auto-Select's "Include guests" ticked to borrow a followed trainer's legacy (owner's choice)
    from umabot.navigation.dialogs import ensure_checkbox

    ticked, unticked = img(DLG / TICKED), img(DLG / UNTICKED)
    dev = FakeDevice([unticked, unticked, ticked], VP)
    assert ensure_checkbox(actor(dev), dev.frame, LIB, want=True, label="legacy_auto_select:checkbox") is True
    assert len(dev.clicks) == 1
    dev = FakeDevice([ticked], VP)
    assert ensure_checkbox(actor(dev), dev.frame, LIB, want=True) is True and dev.clicks == []


# --- Rewards Collected that gives carats (live 2026-11-17, after Meisho Doto's career: an event's 300 carats) -------
GIFT = "rewards_collected/live-20261117-093113-carats.png"


def test_rewards_collected_giving_carats_is_a_reward_closed_with_close() -> None:
    """The bot paused on it (a carat dialog): it gives carats, Close only. Named like Trophy Won: by its lettering,
    no OK/Cancel, every carat icon inside the reward row's icon."""
    f = fx(GIFT)
    assert carat_visible(f, LIB)
    ocr = FakeOcr(title="Use 50 Carats?", prompt="Purchase Carats")
    spec = REG.identify(f, guess(f), ocr, LIB)
    assert spec is not None and spec.id == "rewards_collected"
    assert (spec.kind, spec.action, spec.button) == ("reward", "tap", "close_button") and ocr.boxes == []
    area = reward_area(f.image, spec, LIB)
    icon, close = LIB.find(f.image, "carat_icon"), LIB.find(f.image, "close_button")
    assert area is not None and icon is not None and close is not None
    ax, ay, aw, ah = area
    x, y, w, h = icon.box
    assert ax <= x and ay <= y and x + w <= ax + aw and y + h <= ay + ah
    assert not inside(*close.center, area)


def test_rewards_collected_without_carats_is_still_named() -> None:
    f = fx("rewards_collected/dev-d-856c7481f880.png")
    spec = REG.identify(f, guess(f), FakeOcr(), LIB)
    assert spec is not None and spec.id == "rewards_collected"


@pytest.mark.parametrize(("x", "y"), [(600, 400), (480, 560), (300, 680), (294, 220)])
def test_a_carat_anywhere_else_on_rewards_collected_makes_it_a_carat_dialog(x: int, y: int) -> None:
    f = Frame(image=paste_carat(fx(GIFT).image, x, y), t=1.0, viewport=VP)
    spec = REG.identify(f, guess(f), FakeOcr(), LIB)
    assert spec is not None and spec.id == "carat"


def test_rewards_collected_with_another_button_is_a_carat_dialog() -> None:
    image = fx(GIFT).image.copy()
    image[688:722, 658:710] = img(DLG / PLAYBACK)[688:722, 658:710]  # an OK label
    f = Frame(image=image, t=1.0, viewport=VP)
    spec = REG.identify(f, ScreenGuess(Screen.POPUP, 1.0), FakeOcr(), LIB)
    assert spec is not None and spec.id == "carat"


def test_the_grand_concert_finale_has_its_own_confirm_that_ticks_the_skip_box() -> None:
    """Owner 2026-11-22: "select the box so we always skip it". The finale's confirm is told from the other concerts'
    by its checkbox (only it has one); it ticks "Skip the Grand Concert cutscene". The other concerts are unchanged."""
    spec = REG.get("grand_concert_confirm")
    assert spec.kind == "commit" and spec.checkbox == "tick" and spec.template == "checkbox"
    assert spec.verified and spec.action == "back"  # verified on its live frame (laptop 2026-11-22, turn 72)
    assert spec.button == REG.get("concert_start").button and spec.opens == "concert_playback"
    assert REG.get("concert_start").checkbox is None


def test_the_finale_confirms_box_reads_unticked_on_its_live_frame() -> None:
    """Live 2026-11-22 (laptop, turn 72): "Skip the Grand Concert cutscene" was unticked; the confirm ticks it."""
    from umabot.navigation.dialogs import checkbox_ticked

    f = fx("grand_concert_confirm/laptop-20261122-053107.png")
    assert checkbox_ticked(f, LIB) is False
    assert checkbox_ticked(fx("concert_start/dev-a-4904f274ba18.png"), LIB) is None  # the other concerts: no box


# Final Confirmation without the "TP Usage x2" checkbox (live 2026-11-23, runs/20261123-234654-0e882549): Normal Career
# / Independent Training tabs instead; the bot confirms only with Normal Career selected (Independent costs double TP).
TABS = DLG / "career_start_confirm" / "live-20261123-normal-career-tab.png"


def test_no_checkbox_but_normal_career_selected_is_ok() -> None:
    f = frame(TABS)
    spec = REG.get("career_start_confirm")
    assert checkbox_ticked(f, LIB) is None
    assert spec.no_checkbox_needs == "normal_career_selected"
    assert no_checkbox_ok(f, LIB, spec) is True


def test_unselected_normal_career_tab_is_not_ok() -> None:
    img = cv2.imread(str(TABS))
    tab = img[168:194, 280:530].astype("int16") + 60  # the white (unselected) tab is ~50 grey levels brighter
    img[168:194, 280:530] = tab.clip(0, 255).astype("uint8")
    assert no_checkbox_ok(Frame(image=img, t=1.0, viewport=VP), LIB, REG.get("career_start_confirm")) is False


def test_a_dialog_without_the_alternative_needs_its_checkbox() -> None:
    assert no_checkbox_ok(frame(TABS), LIB, REG.get("rest_confirm")) is False
