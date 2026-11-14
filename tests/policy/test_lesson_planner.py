"""The lesson pick (M4.2), ported from the owner's old UmaBot knowledge.py: songs first, then techniques by value."""

from __future__ import annotations

from umabot.core.state import PERF, LessonCard, LessonKind
from umabot.policy.planner.lessons import (
    ENERGY_LESSON_HOLD,
    GC_SONG_PRIORITY,
    hold_energy_technique,
    lesson_pick,
    song_rank,
    technique_value,
)

CONCERTS = (24, 36, 48, 60, 72)
POINTS = dict.fromkeys(PERF, 100)


def card(
    index: int,
    name: str,
    effect: str,
    kind: LessonKind = "stat",
    learnable: bool = True,
    **cost: int,
) -> LessonCard:
    full = {t: cost.get(t, 0) for t in PERF}
    if not any(full.values()):
        full["da"] = 10
    return LessonCard(index=index, name=name, kind=kind, effect=effect, cost=full, learnable=learnable)


def pick(*cards: LessonCard, points: dict[str, int] | None = None, energy: int = 50, turn: int = 10) -> int | None:
    c = lesson_pick(cards, POINTS if points is None else points, energy, turn, CONCERTS)
    return None if c is None else c.index


def test_nothing_learnable_picks_nothing() -> None:
    assert pick(card(1, "Dance Step Basics", "Speed +5", learnable=False)) is None
    assert pick() is None


def test_only_learnable_cards_are_picked() -> None:
    speed = card(1, "Dance Step Advanced Class", "Speed +12", learnable=False)
    guts = card(2, "Makeup Basics", "Guts +5")
    assert pick(speed, guts) == 2


def test_a_learnable_song_comes_before_any_technique() -> None:
    speed = card(1, "Dance Step Advanced Class", "Speed +12")
    song = card(2, "Ring Ring Diary", "Training Stamina Gain +1", kind="song", pa=21, vi=21)
    assert pick(speed, song) == 2


def test_songs_by_the_researched_order() -> None:
    ring = card(1, "Ring Ring Diary", "Training Stamina Gain +1", kind="song", pa=21, vi=21)
    box = card(2, "Precious Treasure Box", "Speed +26", kind="song", da=42, vi=26)
    miracles = card(3, "Believe in Miracles!", "Training Wit Gain +1", kind="song", pa=21, co=21)
    assert pick(ring, box, miracles) == 2
    assert pick(ring, miracles) == 3  # Believe in Miracles! is ranked above Ring Ring Diary


def test_song_rank_ignores_the_games_decorations() -> None:
    assert song_rank("Present March♪") == GC_SONG_PRIORITY.index("Present March")
    assert song_rank("Hoppity Sunny Days♪") == GC_SONG_PRIORITY.index("Hoppity Sunny Days")
    assert song_rank("Full Speed Ahead! Umadol Power☆") == GC_SONG_PRIORITY.index("Full Speed Ahead!")
    assert song_rank("Not a Song") == len(GC_SONG_PRIORITY)


def test_technique_value_order() -> None:
    # stats in the rank-mode order (Speed, Power, Wit, Stamina, Guts) and size, then Skill Pts, Energy, then hints
    values = [
        technique_value(e)
        for e in (
            "Speed +12",
            "Speed +5",
            "Power +8",
            "Wit +8",
            "Stamina +12",
            "Guts +12",
            "Skill Pts +12",
            "Energy +30",
            "Skill Hint Lvl +3 (Mile)",
        )
    ]
    assert values == sorted(values, reverse=True)
    assert technique_value("Stamina +6 Skill Pts +6") == technique_value("Stamina +6")  # the best stat counts


def test_a_technique_paid_from_the_scarcest_type_loses_its_lead() -> None:
    points = {"da": 12, "pa": 80, "vo": 80, "vi": 80, "co": 80}  # Dance is the scarcest
    speed = card(1, "Dance Step Basics", "Speed +5", da=10)
    stamina = card(2, "Audience Involvement Intermediate Class", "Stamina +8", pa=16)
    assert pick(speed, stamina, points=points) == 2
    plenty = {"da": 80, "pa": 12, "vo": 80, "vi": 80, "co": 80}  # now Passion is the scarcest: Speed leads
    assert pick(speed, stamina, points=plenty) == 1


def test_visual_points_are_kept_for_the_songs() -> None:
    power_vi = card(1, "Watch a Top-Tier Idol's Concert", "Power +12", vi=24)  # a made-up Visual-paid Power lesson
    wit = card(2, "Composure Training Basics", "Wit +5", co=10)
    assert pick(power_vi, wit) == 2


def test_energy_lessons_wait_while_energy_is_high_and_the_concert_far() -> None:
    energy = card(1, "Relaxing Body Massage", "Energy +30", kind="energy", pa=30)
    hint = card(2, "Group Lesson Basics", "Skill Hint Lvl +1 (Long)", kind="hint", co=15)
    assert pick(energy, hint, energy=ENERGY_LESSON_HOLD, turn=10) == 2
    assert pick(energy, hint, energy=ENERGY_LESSON_HOLD - 1, turn=10) == 1
    assert pick(energy, hint, energy=90, turn=22) == 1  # two turns before the concert: techniques unlock its songs
    assert pick(energy, energy.model_copy(update={"index": 3}), energy=90, turn=10) is None


def test_hold_energy_technique_needs_energy_and_turn() -> None:
    energy = card(1, "Relaxing Body Massage", "Energy +30", kind="energy", pa=30)
    assert not hold_energy_technique(energy, None, 10, CONCERTS)
    assert not hold_energy_technique(energy, 90, None, CONCERTS)
    assert not hold_energy_technique(energy, 90, 74, CONCERTS)  # after the last concert: nothing to wait for
    assert hold_energy_technique(energy, 90, 10, CONCERTS)
