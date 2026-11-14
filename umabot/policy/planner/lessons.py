"""Which Grand Concert lesson to learn (M4.2): a pure function of the Lessons screen, the points, energy and the turn.

Adapted from the owner's old UmaBot (uma_ref/own/umabot @ 68f5fb9, uma_bot/game/knowledge.py `lesson_pick`,
`_song_key`, `_technique_key`, `_technique_value`, `hold_energy_technique`, `gc_song_rank`; the owner's own code).
The rules, unchanged:

- only "Learnable!" cards (the game's own verdict on the points);
- songs first: each fills the concert's hype gauge, and three per concert earn Great Success. Among songs the
  researched priority list decides (the two +10% friendship songs, the skill-point and Speed training songs, ...);
- then techniques, which unlock the next songs: the rank-mode stat order (Speed, Power, Wit, Stamina, Guts) and size,
  then skill points, energy, then hints. A technique paid from the scarcest point type, or from Visual (the songs need
  it most and no card earns it), drops 60;
- an energy technique waits while energy is high (>= 70) and the next concert is more than two turns away.

The design's full planner (cadence counter, reserve, song plan: spec §4.4) replaces this later; this is the old bot's
greedy pick, which played live careers.
"""

from __future__ import annotations

import difflib
import re
from collections.abc import Mapping, Sequence

from umabot.core.state import LessonCard

LESSON_RULE = "GC-LESSON-PICK"  # the old bot's greedy pick (knowledge.py lesson_pick)
# All 21 buyable songs, best first (old research_notes/grand_concert.md s1 and s5). Global titles; the game decorates
# some ("Present March♪", "Full Speed Ahead! Umadol Power☆"), so titles are compared on their letters.
GC_SONG_PRIORITY = (
    "Precious Treasure Box",
    "Fanfare for the Future!",
    "Grow Up and Shine!",
    "Run for Our Dream!",
    "Our Blue Bird Days",
    "Run n' Run!",
    "Full Speed Ahead!",
    "Here Comes Our Time",
    "Dream Sky",
    "Present March",
    "The World's at Our Whim",
    "Sky-Blue Spring",
    "Believe in Miracles!",
    "Zero Is Where the Center Stands!",
    "Sunbeam Cheer",
    "Seven Colors Scenery",
    "Go This Way",
    "Ring Ring Diary",
    "Getaway! Fallin' Love",
    "Hey, Guess What!",
    "Hoppity Sunny Days",
)
LESSON_STAT_ORDER = ("speed", "power", "wit", "stamina", "guts")
SONG_TIERS = (("friendship",), ("skill pt", "skill point"), ("speed", "wit"))
ENERGY_LESSON_HOLD = 70  # energy from here up: an energy lesson would mostly be wasted
SCARCE_PENALTY = 60
SONGS_SAVE = "vi"  # Visual: the songs need it most and no support card earns it


def _letters(text: str) -> str:
    return re.sub(r"[^a-z ]", "", str(text or "").lower())


def song_rank(name: str) -> int:
    """Lower is better; a song not on the list comes last."""
    low = _letters(name)
    for i, song in enumerate(GC_SONG_PRIORITY):
        want = _letters(song)
        if want in low or difflib.SequenceMatcher(None, want, low[: len(want)]).ratio() >= 0.8:
            return i
    return len(GC_SONG_PRIORITY)


def technique_value(effect: str) -> int:
    """Stat techniques by the rank-mode stat order and size, then skill points, energy, then hints. (Old note: valuing
    energy above skill points, or two-stat lessons as both stats, lost 65 rating in the simulator, so this order
    stays; `hold_energy_technique` keeps energy lessons for a turn that needs them.)"""
    low = str(effect or "").lower()
    m = re.search(r"\+\s*(\d+)", low)
    n = int(m.group(1)) if m else 0
    for i, stat in enumerate(LESSON_STAT_ORDER):
        if stat in low:
            return 300 - 20 * i + n
    if "skill pt" in low:
        return 200 + n
    return 150 + n if "energy" in low else 100 + n


def song_key(card: LessonCard) -> tuple[int, int]:
    """A known title by the researched order; an unknown one by what it gives (friendship, skill points, Speed and
    Wit, then Stamina or Guts last)."""
    rank = song_rank(card.name)
    if rank < len(GC_SONG_PRIORITY):
        return (0, rank)
    text = card.effect.lower()
    tier = next((i for i, words in enumerate(SONG_TIERS) if any(w in text for w in words)), len(SONG_TIERS))
    if tier == len(SONG_TIERS) and any(w in text for w in ("stamina", "guts")):
        tier += 1
    return (1 + tier, rank)


def technique_key(card: LessonCard, points: Mapping[str, int]) -> int:
    """Stat order and size, less SCARCE_PENALTY when it is paid from the scarcest type or from Visual."""
    pays = {t for t, v in card.cost.items() if v}
    scarce = bool(points) and min(points, key=lambda t: points[t]) in pays
    return technique_value(card.effect) - (SCARCE_PENALTY if scarce or SONGS_SAVE in pays else 0)


def hold_energy_technique(card: LessonCard, energy: int | None, turn: int | None, concert_turns: Sequence[int]) -> bool:
    """Energy lessons wait for a turn that needs them, unless a concert is close: techniques unlock its songs."""
    if card.kind != "energy" or energy is None or turn is None:
        return False
    next_concert = min((c for c in concert_turns if c >= turn), default=None)
    return energy >= ENERGY_LESSON_HOLD and next_concert is not None and next_concert - turn > 2


def lesson_pick(
    cards: Sequence[LessonCard],
    points: Mapping[str, int],
    energy: int | None,
    turn: int | None,
    concert_turns: Sequence[int],
) -> LessonCard | None:
    """The card to learn, or None: songs first, then the best technique."""
    ok = [c for c in cards if c.learnable and not hold_energy_technique(c, energy, turn, concert_turns)]
    songs = [c for c in ok if c.song]
    if songs:
        return min(songs, key=song_key)
    return max(ok, key=lambda c: technique_key(c, points)) if ok else None
