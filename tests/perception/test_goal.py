import pytest

from umabot.core.state import Goal
from umabot.perception.readers.base import Unsure
from umabot.perception.readers.goal import fans_to_go, goal_label, parse_goal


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
        ("Earn 12000 tans", Goal(kind="fans", race=None, place=None, fans=12000)),  # f read as t (live 2026-11-17)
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


# --- a race goal's entry criteria (live 2026-11-16: Arima Kinen needed fans; the bot never raced for them) --------


@pytest.mark.parametrize(
    ("line", "n"),
    [
        ("Entry criteria met!", 0),
        ("Entry criteria met", 0),
        ("Criteria: 1,190 fans to go", 1190),
        ("1190 fans to go", 1190),
        ("Criteria 520 fans to go", 520),
        ("Criteria: 1,190 Fans to go", 1190),
    ],
)
def test_fans_to_go(line: str, n: int) -> None:
    assert fans_to_go(line) == n


@pytest.mark.parametrize("line", [None, "", "Run in Junior Make Debut", "Place top 3 in Arima Kinen", "fans to go"])
def test_fans_to_go_is_unknown_for_anything_else(line: str | None) -> None:  # never guessed: no action on it
    assert fans_to_go(line) is None


# audit 2026-11-18 §2: each OCR variant of "fans" was fixed one at a time ("ans" 11-15, "tans" 11-17), and each new one
# stopped a live career. "Earn N ..." is only ever the fans goal: a short word close to "fans" is read as it.
@pytest.mark.parametrize(
    ("text", "fans"),
    [("Earn 6000 fars", 6000), ("Earn 6000 fan5", 6000), ("Earn 9000 fams", 9000), ("Earn 9000 tans.", 9000)],
)
def test_a_misread_fans_word_is_still_the_fans_goal(text: str, fans: int) -> None:
    assert parse_goal(text) == Goal(kind="fans", race=None, place=None, fans=fans)


@pytest.mark.parametrize("text", ["Earn 6000", "Earn 6000 wins", "Earn 6000 fans in Arima Kinen", "Earn 6000 x"])
def test_an_earn_line_that_isnt_about_fans_is_still_unsure(text: str) -> None:
    with pytest.raises(Unsure, match="goal"):
        parse_goal(text)


@pytest.mark.parametrize(("text", "fans"), [("Ear 12000 fans", 12000), ("Eam 4,000 fans", 4000)])
def test_a_damaged_earn_still_reads_as_the_fan_goal(text: str, fans: int) -> None:
    """Live 2026-11-22 (laptop, Haru Urara turn 46): OCR dropped the n of "Earn" ("Ear 12000 fans") and the career
    paused. "Earn N fans" is the only goal that starts so; "rn" read as "m" is the other usual confusion."""
    g = parse_goal(text)
    assert (g.kind, g.fans) == ("fans", fans)


def test_other_words_before_a_number_are_still_refused() -> None:
    with pytest.raises(Unsure):
        parse_goal("Win 12000 fans")
