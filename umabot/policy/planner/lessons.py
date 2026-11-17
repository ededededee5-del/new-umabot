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

With `kb.songs` on (knowledge-base plan Task 7, U2), a song planner per concert period applies on top:
- a learnable song is bought while the period has fewer than 3 (Great Success, KB-A 6.4), as before;
- in the Classic turns a song past `classic_song_cap` waits unless it ranks in the top `cap_exempt_rank` (the
  friendship and SP songs): the tokens are banked for the next period (KB-A 6.4);
- waste guard: with 3 songs in and the concert at most 1 turn away, a technique is bought only when its immediate
  value beats the tokens it costs, because its progress toward a song resets at the concert (KB-B Part C);
- from Senior on there is no cap: songs whenever learnable, toward 18.
Out of scope: reserving a song through "Schedule this song?" (never recorded: the bot must never open that dialog).
"""

from __future__ import annotations

import difflib
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from umabot.core.state import LessonCard
from umabot.policy.scenarios.kb import SongsConfig, TokensConfig
from umabot.policy.value.tokens import token_price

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


GREAT_SUCCESS_SONGS = 3  # songs bought before a concert for Great Success (KB-A 6.4)
_STAT_WORDS = ("speed", "stamina", "power", "guts", "wit", "wisdom")


@dataclass(frozen=True)
class LessonContext:
    """What the pick knows besides the cards: the totals, energy, turn, the concert turns, and this period's count."""

    points: Mapping[str, int]
    energy: int | None
    turn: int | None
    concert_turns: Sequence[int]
    period_songs: int = 0  # songs learned toward the next concert (period_counts)
    period_techniques: int = 0
    songs_total: int = 0  # songs learned this career
    cfg: SongsConfig | None = None  # None or disabled: the old greedy pick
    tokens: TokensConfig | None = None  # the waste guard's token price; None: no guard
    hold_energy: bool = False  # KB U4: energy techniques wait for a Rest they can replace (energy_pick)


def period_counts(period_concert: int | None, songs: int, techniques: int, next_concert: int | None) -> tuple[int, int]:
    """This period's (songs, techniques): the stored counts while they lead up to the same concert, else (0, 0)."""
    if period_concert is None or next_concert is None or period_concert != next_concert:
        return (0, 0)
    return (songs, techniques)


def technique_rating(card: LessonCard, cfg: SongsConfig) -> float:
    """A technique's immediate value in rating points (the waste guard): stats, skill points, energy, hint levels."""
    low = str(card.effect or "").lower()
    total = 0.0
    for word, n in re.findall(r"([a-z]+(?: pt)?)[^+\d]*\+\s*(\d+)", low):
        amount = int(n)
        if word in _STAT_WORDS:
            total += cfg.stat_rating * amount
        elif word.startswith("skill"):
            total += cfg.sp_rating * amount
        elif word == "energy":
            total += cfg.energy_rating * amount
        elif word.startswith("hint") or "hint" in word:
            total += cfg.hint_rating * amount
    return total


def _next_concert(turn: int | None, concert_turns: Sequence[int]) -> int | None:
    return None if turn is None else min((c for c in concert_turns if c >= turn), default=None)


def _song_allowed(card: LessonCard, ctx: LessonContext, cfg: SongsConfig) -> bool:
    if ctx.period_songs < GREAT_SUCCESS_SONGS or ctx.turn is None:
        return True
    first, last = cfg.classic_turns
    if first <= ctx.turn <= last and ctx.period_songs >= cfg.classic_song_cap:
        return song_rank(card.name) < cfg.cap_exempt_rank
    return True


def _technique_allowed(card: LessonCard, ctx: LessonContext, cfg: SongsConfig) -> bool:
    if not cfg.waste_guard or ctx.tokens is None or ctx.turn is None or ctx.period_songs < GREAT_SUCCESS_SONGS:
        return True
    nxt = _next_concert(ctx.turn, ctx.concert_turns)
    if nxt is None or nxt - ctx.turn > 1:
        return True
    last = max(ctx.concert_turns, default=0)
    cost = sum(card.cost.values()) * token_price(ctx.turn, last, ctx.tokens)
    return technique_rating(card, cfg) > cost


def lesson_pick(cards: Sequence[LessonCard], ctx: LessonContext) -> LessonCard | None:
    """The card to learn, or None: songs first, then the best technique (with the song planner's rules when on)."""
    ok = [c for c in cards if c.learnable and not hold_energy_technique(c, ctx.energy, ctx.turn, ctx.concert_turns)]
    if ctx.hold_energy:
        ok = [c for c in ok if c.kind != "energy"]
    cfg = ctx.cfg if ctx.cfg is not None and ctx.cfg.enabled else None
    if cfg is not None:
        ok = [c for c in ok if (_song_allowed(c, ctx, cfg) if c.song else _technique_allowed(c, ctx, cfg))]
    songs = [c for c in ok if c.song]
    if songs:
        return min(songs, key=song_key)
    return max(ok, key=lambda c: technique_key(c, ctx.points)) if ok else None


def _amount(effect: str) -> int:
    m = re.search(r"\+\s*(\d+)", str(effect or ""))
    return int(m.group(1)) if m else 0


def energy_pick(cards: Sequence[LessonCard], ctx: LessonContext) -> LessonCard | None:
    """KB U4: the biggest learnable energy technique (it replaces a Rest), or None."""
    energy = [c for c in cards if c.learnable and c.kind == "energy"]
    return max(energy, key=lambda c: (_amount(c.effect), -c.index)) if energy else None
