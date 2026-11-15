"""Menu events (live 2026-11-14): the Grand Concert tutorial's three screens, read as labels."""

from __future__ import annotations

from umabot.policy.events.menu import menu_choice


def test_tutorial_opening_says_no_thanks() -> None:
    assert menu_choice(("Yes, I'd like to know more.", "No, I think I'm okay.")) == (2, "menu_exit")


def test_tutorial_menu_says_thats_all() -> None:
    labels = ("The Grand Concert", "Performance Points", "Lessons", "That's all, thank you.")
    assert menu_choice(labels) == (4, "menu_exit")


def test_are_you_sure_says_yep() -> None:
    assert menu_choice(("Yep!", "On second thought...")) == (1, "menu_confirm")


def test_curly_apostrophe_and_ocr_bar() -> None:
    assert menu_choice(("Lessons", "That\u2019s all, thank you.")) == (2, "menu_exit")
    assert menu_choice(("No, I think |'m okay.", "Yes")) == (1, "menu_exit")


def test_acupuncturist_reconsider_is_accepted() -> None:
    # old UmaBot (decide/events.py): the game asks again after a pick; accept, or it comes back forever
    labels = ("Let's reconsider...", "Sure, go ahead!")
    assert menu_choice(labels, title="Just an Acupuncturist, No Worries!") == (2, "menu_reconsider")
    assert menu_choice(labels, title="Some Other Event") is None
    assert menu_choice(labels) is None


def test_an_ordinary_event_is_not_a_menu() -> None:
    assert menu_choice(("A filling soup that can be made in a jiffy!", "A slow-cooked stew!")) is None
    assert menu_choice(()) is None
