import pytest

from umabot.core.state import Goal
from umabot.perception.readers.base import Unsure
from umabot.perception.readers.goal import goal_label, parse_goal


def race(name: str, place: int | None) -> Goal:
    return Goal(kind="race", race=name, place=place, fans=None)


@pytest.mark.parametrize(
    ("text", "goal"),
    [
        ("Run in Junior Make Debut", race("Junior Make Debut", None)),  # dev-a 000140198c43
        ("Run in Arima Kinen", race("Arima Kinen", None)),  # golden-b f1769bdd4566
        ("Place top 5 in Japanese Derby", race("Japanese Derby", 5)),  # dev-a 5775d184d181
        ("Place 1st in Arima Kinen", race("Arima Kinen", 1)),
        ("Place top 3 in St. Lite Kinen", race("St. Lite Kinen", 3)),  # the game's own short names stay as shown
        ("Place top 3 in Japan C.", race("Japan C.", 3)),
        ("place TOP 3 IN tenno sho (spring)", race("tenno sho (spring)", 3)),  # case-insensitive
        # what OCR reads on the dev frames: the digit 1 as T, "in" as "In", I/l/U confusions in the race name
        ("Place Tst in ORA Finale Quallfier", race("URA Finale Qualifier", 1)),  # golden-c baa61e72e858
        ("Place Tst In Osaka Hal", race("Osaka Hai", 1)),  # golden-e 30d62e6ea736
        ("Place top 5 In Asanl Hal F.S.", race("Asahi Hai F.S.", 5)),  # dev-a 4e141edc0023
        ("Earn 5000 fans", Goal(kind="fans", race=None, place=None, fans=5000)),  # golden-d 47c45a0942dd
        ("Earn 5,000 fans", Goal(kind="fans", race=None, place=None, fans=5000)),
        ("Earn 15,000 Fans", Goal(kind="fans", race=None, place=None, fans=15000)),
        ("Earn 5000 ans", Goal(kind="fans", race=None, place=None, fans=5000)),  # OCR drops the f (live 2026-11-15)
    ],
)
def test_parse_goal(text: str, goal: Goal) -> None:
    assert parse_goal(text) == goal


@pytest.mark.parametrize(
    "text",
    ["Collect 3 shiny horseshoes", "", "Place top in Arima Kinen", "Place 2nd in Arima Kinen", "Earn fans", "Run in"],
)
def test_unknown_goal_is_unsure(text: str) -> None:
    with pytest.raises(Unsure, match="goal"):
        parse_goal(text)


def test_goal_needs_its_parts() -> None:
    with pytest.raises(ValueError, match="race"):
        Goal(kind="race", race=None, place=1, fans=None)
    with pytest.raises(ValueError, match="fans"):
        Goal(kind="fans", race=None, place=None, fans=None)


def test_goal_label_is_the_bench_label_form() -> None:
    assert goal_label(race("Japanese Derby", 5)) == "race:Japanese Derby:5"
    assert goal_label(race("Arima Kinen", None)) == "race:Arima Kinen:run"
    assert goal_label(Goal(kind="fans", race=None, place=None, fans=5000)) == "fans:5000"
