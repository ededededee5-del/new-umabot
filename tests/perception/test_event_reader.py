"""The event reader (M4 Task 10): effect-line parsing, the panel geometry checks and the reads on recorded frames."""

from __future__ import annotations

from pathlib import Path

import cv2
import pytest

from umabot.core.geometry import Rect, Viewport
from umabot.core.state import Effect, EventChoice, EventRead, SkipQuick
from umabot.device.port import Frame
from umabot.perception.match.templates import TemplateLibrary
from umabot.perception.ocr.rapid import Ocr
from umabot.perception.readers.base import Unsure
from umabot.perception.readers.event import (
    _choice,
    effects_label,
    parse_effect,
    read_choice_labels,
    read_event,
    read_skip_quick,
    read_title,
    shared_unknown,
)

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "tests" / "fixtures" / "readers" / "event"
LIB = TemplateLibrary(ROOT / "assets" / "templates")
VP = Viewport(client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080))


def fx(name: str) -> Frame:
    img = cv2.imread(str(FIX / name))
    assert img is not None, name
    return Frame(image=img, t=1.0, viewport=VP)


def stat(key: str, n: int) -> Effect:
    return Effect(kind="stat", key=key, amount=n)


@pytest.mark.parametrize(
    ("line", "effect"),
    [
        ("Speed +20", stat("speed", 20)),
        ("Wit +5", stat("wit", 5)),
        ("Guts -5", stat("guts", -5)),
        ("Energy +10", Effect(kind="energy", key="energy", amount=10)),
        ("Energy -20", Effect(kind="energy", key="energy", amount=-20)),
        ("Energy \u22125", Effect(kind="energy", key="energy", amount=-5)),  # a real minus sign
        ("Skill Pts +15", Effect(kind="sp", key="sp", amount=15)),
        ("Skill points +15", Effect(kind="sp", key="sp", amount=15)),
        ("Mood +1", Effect(kind="mood", key="mood", amount=1)),
        ("Dance +20", Effect(kind="perf", key="da", amount=20)),
        ("Passion +20", Effect(kind="perf", key="pa", amount=20)),
        ("Vocal +5", Effect(kind="perf", key="vo", amount=5)),
        ("Visual +5", Effect(kind="perf", key="vi", amount=5)),
        ("Composure +5", Effect(kind="perf", key="co", amount=5)),
        ("hint lvl +1", Effect(kind="hint", key="hint", amount=1)),
        ("Deep Breaths hint lvl +2", Effect(kind="hint", key="Deep Breaths", amount=2)),
        ("Friendship with Satono Diamond +5", Effect(kind="bond", key="Satono Diamond", amount=5)),
        ("Friendship with Light Hello -5", Effect(kind="bond", key="Light Hello", amount=-5)),
        ("Randomly Speed +10 or Wit +10", Effect(kind="other", key="random", amount=0)),
        ("Speed +10 or Guts +10", Effect(kind="other", key="random", amount=0)),
    ],
)
def test_parse_effect_table(line: str, effect: Effect) -> None:
    assert parse_effect(line) == effect


@pytest.mark.parametrize(
    "line",
    [
        "",
        "Branch 1",
        "Stat gains based on race grade",
        "Unlock recreation with Light Hello",
        "Speed 20",
        "(Prevented by Migraine)",
    ],
)
def test_parse_effect_none_for_other_lines(line: str) -> None:
    assert parse_effect(line) is None


def test_effects_label() -> None:
    ev = EventRead(
        title="Let's Cook!",
        choices=(
            EventChoice(index=1, label="a", effects=(stat("speed", 20),), parsed=True),
            EventChoice(
                index=2,
                label="b",
                effects=(Effect(kind="energy", key="energy", amount=10), stat("guts", 10)),
                parsed=True,
            ),
            EventChoice(index=3, label="c", effects=(), parsed=False),
        ),
    )
    assert effects_label(ev) == "1:speed+20|2:energy+10,guts+10|3:?"


OCR = Ocr()


def energy(n: int) -> Effect:
    return Effect(kind="energy", key="energy", amount=n)


def effects_of(ev: EventRead) -> list[tuple[Effect, ...]]:
    return [c.effects for c in ev.choices]


@pytest.mark.slow
def test_reads_the_cook_event() -> None:  # dev-a 13e50cbd826e
    ev = read_event(fx("dev-a-13e50cbd826e.png"), OCR, LIB)
    assert ev.title == "Let's Cook!"
    assert effects_of(ev) == [(stat("speed", 20),), (energy(10), stat("guts", 10))]
    assert [c.index for c in ev.choices] == [1, 2] and all(c.parsed for c in ev.choices)
    assert [c.label for c in ev.choices] == ["A filling soup that can be made in a jiffy!", "A slow-cooked stew!"]


@pytest.mark.slow
def test_reads_three_choices() -> None:  # dev-a cb72533eef3d
    ev = read_event(fx("dev-a-cb72533eef3d.png"), OCR, LIB)
    assert ev.title == "New Year's Resolutions"
    assert effects_label(ev) == "1:speed+25|2:energy+20|3:sp+20"


@pytest.mark.slow
def test_negative_effects_and_long_labels() -> None:  # golden-b e5bb8185c5e2
    ev = read_event(fx("golden-b-e5bb8185c5e2.png"), OCR, LIB)
    assert effects_label(ev) == "1:energy+10|2:energy-5,power+10,guts+5"
    assert ev.choices[0].label.startswith("We could take a leisurely stroll")


@pytest.mark.slow
def test_hint_card_is_a_hint_effect() -> None:  # golden-d a8bcdcab7973: a skill card under the third choice
    ev = read_event(fx("golden-d-a8bcdcab7973.png"), OCR, LIB)
    assert effects_label(ev) == "1:speed+20|2:energy+10,guts+10|3:hint+2"
    assert ev.choices[2].parsed


@pytest.mark.slow
def test_performance_effect() -> None:  # golden-c d60caa7138be
    assert effects_label(read_event(fx("golden-c-d60caa7138be.png"), OCR, LIB)) == "1:energy+15|2:pa+20"


@pytest.mark.slow
def test_random_branches_read_at_their_odds() -> None:  # golden-b 7e337a7ea531: "Branch 1 / Branch 2", random skill
    # M5 Task 2: was unparsed in M4; the shared race-grade and random-skill lines no longer block a choice
    ev = read_event(fx("golden-b-7e337a7ea531.png"), OCR, LIB)
    assert ev.title == "Solid Showing" and [c.parsed for c in ev.choices] == [True, True]
    assert effects_label(ev) == "1:energy-20|2:energy-10@0.5,energy-30@0.5"


@pytest.mark.slow
def test_one_choice_unparsed_and_the_other_read() -> None:  # golden-b 3dc1414e70d9: "Unlock recreation with ..."
    ev = read_event(fx("golden-b-3dc1414e70d9.png"), OCR, LIB)
    assert [c.parsed for c in ev.choices] == [False, True]
    assert effects_label(ev) == "1:?|2:bond-5,wit+40,sp+40,hint+5"


@pytest.mark.slow
@pytest.mark.parametrize(
    ("name", "title"),
    [
        ("golden-b-5da6870e8c25.png", "Maruzensky's Treasure"),  # a card icon before the title
        ("golden-d-1fbfa0f5b744.png", "Rain or Shine"),
        ("golden-c-dfd8aa47781f.png", "Happenstance Introduced Through Intervention"),  # two lines
        ("golden-b-bbccaea4c21e.png", "I Love Complicated Things!"),  # the panel shows the Log
    ],
)
def test_reads_the_title(name: str, title: str) -> None:
    assert read_title(fx(name), OCR, LIB) == title


@pytest.mark.slow
def test_panel_not_shown_is_unsure_panel() -> None:  # golden-b bbccaea4c21e: the Log view
    with pytest.raises(Unsure) as e:
        read_event(fx("golden-b-bbccaea4c21e.png"), OCR, LIB)
    assert e.value.field == "panel"


@pytest.mark.slow
def test_panel_sliding_in_is_refused() -> None:  # golden-d df8fc509af33: the first bar is 7 px low
    with pytest.raises(Unsure) as e:
        read_event(fx("golden-d-df8fc509af33.png"), OCR, LIB)
    assert e.value.field == "moving"


@pytest.mark.slow
def test_bars_not_matching_rows_is_unsure_choices() -> None:  # golden-d 08cfa16c6ef8: 3 rows, the list shows 2 bars
    with pytest.raises(Unsure) as e:
        read_event(fx("golden-d-08cfa16c6ef8.png"), OCR, LIB)
    assert e.value.field == "choices"


@pytest.mark.slow
def test_panel_from_another_event_is_unsure_choices() -> None:  # Review Focus 2: a panel left over from the last event
    mixed = fx("dev-a-13e50cbd826e.png").image.copy()
    other = fx("golden-b-e5bb8185c5e2.png").image
    mixed[:, 960:] = other[:, 960:]  # this event's game view, the other event's panel
    with pytest.raises(Unsure) as e:
        read_event(Frame(image=mixed, t=1.0, viewport=VP), OCR, LIB)
    assert e.value.field == "choices"


@pytest.mark.parametrize(
    ("name", "skip", "quick"),
    [("dev-a-4294c7b40870.png", True, False), ("golden-b-f51f85bbba18.png", False, False)],
)
def test_skip_quick_states(name: str, skip: bool, quick: bool) -> None:
    assert read_skip_quick(fx(name), LIB) == SkipQuick(skip=skip, quick=quick)


def test_skip_quick_unsure_when_quick_is_hidden() -> None:  # dev-a 661993113e51: a hand over the Quick button
    with pytest.raises(Unsure, match="skip_quick"):
        read_skip_quick(fx("dev-a-661993113e51.png"), LIB)


def test_skip_quick_unsure_under_a_tap_effect() -> None:  # golden-b 157e4e3cc0b4: horseshoes drawn over Skip
    with pytest.raises(Unsure, match="skip_quick"):
        read_skip_quick(fx("golden-b-157e4e3cc0b4.png"), LIB)


def menu(name: str) -> Frame:
    img = cv2.imread(str(ROOT / "tests" / "fixtures" / "menu_events" / name))
    assert img is not None, name
    return Frame(image=img, t=1.0, viewport=VP)


@pytest.mark.slow
def test_reads_the_tutorial_menu_labels() -> None:  # live 2026-11-14: no Effects panel; the rows themselves are read
    labels = read_choice_labels(menu("dev-m4a-tutorial-menu.png"), OCR, LIB)
    assert len(labels) == 4 and "grand concert" in labels[0].lower() and "that's all" in labels[3].lower()


@pytest.mark.slow
def test_reads_the_tutorial_are_you_sure_labels() -> None:
    labels = read_choice_labels(menu("dev-m4a-tutorial-are-you-sure.png"), OCR, LIB)
    assert len(labels) == 2 and labels[0].lower().startswith("yep") and "second thought" in labels[1].lower()


@pytest.mark.slow
def test_reads_the_cook_event_labels() -> None:
    assert read_choice_labels(fx("dev-a-13e50cbd826e.png"), OCR, LIB) == (
        "A filling soup that can be made in a jiffy!",
        "A slow-cooked stew!",
    )


@pytest.mark.parametrize(
    ("name", "x2"),
    [("dev-a-13e50cbd826e.png", True), ("golden-b-3dc1414e70d9.png", True), ("dev-a-4294c7b40870.png", False)],
)
def test_skip_x2_reads_the_second_arrow(name: str, x2: bool) -> None:
    # live 2026-11-14: x2 (both arrows white) skips whole events; x1 (second arrow dark) pages through them
    assert read_skip_quick(fx(name), LIB).skip_x2 is x2


# --- M5 Task 1: "Branch N" groups (live 2026-11-15, the post-race Victory! panel) ----------------------------------


def test_branch_groups_share_their_chance() -> None:
    lines = [("Branch 1", 0.99), ("Energy -5", 0.99), ("Branch 2", 0.99), ("Energy -20", 0.99)]
    c = _choice(2, "Let's take this energy", lines, last_y=800)
    assert c.parsed
    assert [(e.key, e.amount, e.chance) for e in c.effects] == [("energy", -5, 0.5), ("energy", -20, 0.5)]


@pytest.mark.parametrize("header", ["Branch l", "Branch I", "Branch|"])
def test_branch_header_ocr_variants(header: str) -> None:
    lines = [(header, 0.99), ("Energy -5", 0.99), ("Branch2", 0.99), ("Energy -20", 0.99)]
    c = _choice(1, "x", lines, last_y=800)
    assert c.parsed and [e.chance for e in c.effects] == [0.5, 0.5]


@pytest.mark.parametrize(
    "headers",
    [("Branch 1",), ("Branch 1", "Branch 3"), ("Branch 2", "Branch 1")],  # a lone one: the rest cut off; out of order
)
def test_branch_headers_must_be_numbered_one_to_n(headers: tuple[str, ...]) -> None:
    lines = [x for h in headers for x in ((h, 0.99), ("Energy -5", 0.99))]
    assert not _choice(2, "x", lines, last_y=800).parsed


def test_a_branch_cut_by_the_panel_bottom_is_unparsed() -> None:
    c = _choice(2, "x", [("Branch 1", 0.99), ("Energy -5", 0.99)], last_y=930)  # TRUNCATED_BELOW is 922
    assert not c.parsed


def test_effects_label_marks_a_branch_chance() -> None:
    half = Effect(kind="energy", key="energy", amount=-5, chance=0.5)
    ev = EventRead(title="Victory!", choices=(EventChoice(index=1, label="a", effects=(half,), parsed=True),))
    assert effects_label(ev) == "1:energy-5@0.5"


# --- M5 Task 2: lines every choice shares don't block a choice ----------------------------------------------------

SHARED = ["Stat gains based on race grade", "Chance to gain a random skill"]


def test_lines_every_choice_shares_are_neutral() -> None:
    assert shared_unknown([SHARED, SHARED]) == {0, 1}


def test_an_ocr_slip_in_a_shared_line_still_matches() -> None:
    assert shared_unknown([SHARED, ["Stat gains based on race qrade", SHARED[1]]]) == {0, 1}


def test_a_line_only_one_choice_has_stays_unknown() -> None:
    assert shared_unknown([SHARED, [SHARED[0]]]) == {1}  # choice 2's line is in choice 1; not the other way round
    assert shared_unknown([["Get Practice Poor status"], []]) == set()


@pytest.mark.parametrize(
    ("a", "b"),
    [("All stats +10", "All stats +20"), ("Maximum Energy +4", "Maximum Energy +8"), ("Stamina +10", "Stamina +20")],
)
def test_lines_that_differ_in_a_number_are_not_shared(a: str, b: str) -> None:  # final review, critical
    assert shared_unknown([[a], [b]]) == set()


def test_a_random_line_is_never_neutral() -> None:
    line = "Randomly either speed +5 or stamina +5"
    assert shared_unknown([[line], [line]]) == set()


@pytest.mark.slow
def test_victory_panel_reads_both_choices() -> None:  # live 2026-11-15 014749 (the post-race Victory! panel)
    ev = read_event(fx("live-20261115-014749-victory.png"), OCR, LIB)
    assert ev.title == "Victory!" and all(c.parsed for c in ev.choices)
    half = [Effect(kind="energy", key="energy", amount=n, chance=0.5) for n in (-5, -20)]
    assert effects_of(ev) == [(energy(-15),), tuple(half)]
