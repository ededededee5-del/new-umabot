"""What the bot reads off the screen, as validated, frozen domain types (prompt §8.1, ADR 0011)."""

from __future__ import annotations

from enum import IntEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

STATS = ("speed", "stamina", "power", "guts", "wit")
PERF = ("da", "pa", "vo", "vi", "co")  # Grand Concert performance types: Dance, Passion, Vocal, Visual, Composure
Year = Literal["junior", "classic", "senior"]
Bond = Literal["blue", "green", "orange", "max"]


class Mood(IntEnum):
    AWFUL = 1
    BAD = 2
    NORMAL = 3
    GOOD = 4
    GREAT = 5


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


def _keys_exactly(d: dict[str, int], keys: tuple[str, ...], what: str) -> None:
    if set(d) != set(keys):
        raise ValueError(f"{what} needs exactly {keys}, got {sorted(d)}")


class TurnState(_Frozen):
    year: Year
    turn: int = Field(ge=1, le=78)
    date_text: str
    goal_text: str
    goal_turns_left: int | None = Field(default=None, ge=0, le=72)
    # the goal box's second line, a race goal's entry criteria ("Entry criteria met!" / "... N fans to go"); None
    # when unread (readers/goal.py fans_to_go)
    goal_criteria: str | None = None
    energy: int = Field(ge=0, le=100)  # percent of the energy bar
    mood: Mood
    stats: dict[str, int]
    caps: dict[str, int]
    skill_pts: int = Field(ge=0, le=9999)
    infirmary_active: bool
    concert_in: int | None = Field(default=None, ge=0, le=72)  # Grand Concert only
    performance: dict[str, int] | None = None  # Grand Concert only

    @model_validator(mode="after")
    def _check(self) -> TurnState:
        _keys_exactly(self.stats, STATS, "stats")
        _keys_exactly(self.caps, STATS, "caps")
        for s in STATS:
            if not 1 <= self.stats[s] <= self.caps[s] <= 2500:
                raise ValueError(f"{s} {self.stats[s]} / cap {self.caps[s]} is impossible")
        if self.performance is not None:
            _keys_exactly(self.performance, PERF, "performance")
        return self


class FacilityRead(_Frozen):
    facility: Literal["speed", "stamina", "power", "guts", "wit"]
    level: int = Field(ge=1, le=5)
    gains: dict[str, int]  # every stat plus "sp"; 0 when the facility doesn't raise it
    failure: int = Field(ge=0, le=99)  # percent
    bonds: tuple[Bond, ...]  # one per support card bar, top to bottom
    bond_fill: tuple[int, ...]  # how full each of those bars is, percent (≈ the bond value)
    hints: int = Field(ge=0, le=6)  # cards on this facility showing a skill hint
    performance_gain: dict[str, int]  # Grand Concert: type -> points; empty in other scenarios

    @model_validator(mode="after")
    def _check(self) -> FacilityRead:
        _keys_exactly(self.gains, (*STATS, "sp"), "gains")
        if any(v < 0 or v > 100 for v in self.gains.values()):
            raise ValueError(f"gains out of range: {self.gains}")
        if len(self.bond_fill) != len(self.bonds) or any(f < 0 or f > 100 for f in self.bond_fill):
            raise ValueError(f"bond_fill needs one percent per bond: {self.bonds} {self.bond_fill}")
        if not set(self.performance_gain) <= set(PERF) or any(v < 1 for v in self.performance_gain.values()):
            raise ValueError(f"performance_gain keys must be {PERF} with positive points: {self.performance_gain}")
        return self


class Goal(_Frozen):
    """What the turn screen's goal line asks for (M4.1 Task 8): a race (run, place 1st or top N) or fans."""

    kind: Literal["race", "fans"]
    race: str | None = None  # the race as the game's goal line names it
    place: int | None = Field(default=None, ge=1, le=18)  # race goals: None = just run
    fans: int | None = Field(default=None, ge=1)  # fan goals: the fan count to reach

    @model_validator(mode="after")
    def _check(self) -> Goal:
        if self.kind == "race" and not self.race:
            raise ValueError("a race goal needs its race")
        if self.kind == "fans" and self.fans is None:
            raise ValueError("a fans goal needs its fans")
        return self


class ConcertTurn(_Frozen):
    """The concert screen read as a turn (M4.1 Task 8, R10a): it shows the concert's title and no stats, so only
    the turn comes from it. `concert_in` is 0 and there is no Infirmary button."""

    year: Year
    turn: int = Field(ge=1, le=78)
    concert_in: int = Field(default=0, ge=0, le=0)
    infirmary_active: bool = False


# --- the race list (M4.1 Task 11) -------------------------------------------------------------------------------------
Grade = Literal["G1", "G2", "G3", "OP", "Pre-OP", "Debut", "Maiden", "EX"]  # EX: the URA Finale's races (dev-d frames)
Surface = Literal["turf", "dirt"]
DistanceClass = Literal["sprint", "mile", "medium", "long"]
# The game's own classes by metres (dev frames: 1400 Sprint, 1600 and 1800 Mile, 2000 to 2400 Med, 2500 and 3600 Long).
DISTANCE_CLASS_MAX: dict[DistanceClass, int] = {"sprint": 1400, "mile": 1800, "medium": 2400, "long": 3600}
DISTANCE_MIN, DISTANCE_MAX = 1000, 3600
FANS_MAX = 2_000_000


def distance_class(metres: int) -> DistanceClass:
    if not DISTANCE_MIN <= metres <= DISTANCE_MAX:
        raise ValueError(f"distance {metres} m outside {DISTANCE_MIN}..{DISTANCE_MAX}")
    for name, top in DISTANCE_CLASS_MAX.items():
        if metres <= top:
            return name
    raise AssertionError("unreachable")


class RaceRow(_Frozen):
    """One race on the list: grade badge, course line and the fans it pays. `y` is the row's icon top (reference px)."""

    grade: Grade
    surface: Surface
    distance_m: int
    distance: DistanceClass
    fans_reward: int = Field(ge=0, le=FANS_MAX)
    selected: bool
    y: int
    goal: bool = False  # the red "Goal" ribbon over the thumbnail: this is the race the current goal asks for

    @model_validator(mode="after")
    def _check(self) -> RaceRow:
        if distance_class(self.distance_m) != self.distance:
            raise ValueError(f"distance {self.distance_m} m is not {self.distance}")
        return self


class RaceListRead(_Frozen):
    fans: int = Field(ge=0, le=FANS_MAX)  # the trainee's fans (left panel)
    selected_name: str  # the banner title; "" when the name was not read (it is slow: see read_race_list)
    rows: tuple[RaceRow, ...]  # the rows the player can pick, top to bottom; greyed goal-only rows are left out
    locked_rows: int = 0  # greyed rows "You can only compete in the goal race"

    @model_validator(mode="after")
    def _check(self) -> RaceListRead:
        n = sum(r.selected for r in self.rows)
        if n != 1:
            raise ValueError(f"exactly one row must be selected, {n} are")
        return self

    @property
    def selected_row(self) -> RaceRow:
        return next(r for r in self.rows if r.selected)


class Effect(_Frozen):
    """One effect line of an event choice, as the side panel lists it (M4.1 Task 10)."""

    kind: Literal["stat", "energy", "sp", "mood", "perf", "hint", "bond", "other"]
    key: str  # a stat or performance key, "energy", "sp", "mood", "hint", the bonded card's name, or "random"
    amount: int
    chance: float = Field(1.0, gt=0.0, le=1.0)  # under a "Branch N" header: 1 / the number of branches (M5 Task 1)


class EventChoice(_Frozen):
    index: int = Field(ge=1, le=5)  # 1 = the top choice
    label: str
    effects: tuple[Effect, ...]
    parsed: bool  # every line was understood; a "random" line or an unknown one makes it False


class EventRead(_Frozen):
    title: str
    choices: tuple[EventChoice, ...]


class SkipQuick(_Frozen):
    """The Skip and Quick toggles under an event's text: True = on."""

    skip: bool
    quick: bool
    skip_x2: bool = False  # Skip at x2 (both arrows white): whole events are skipped, not paged through


class CareerRank(_Frozen):
    """The Career Rank screen at the end of a career (M4.1 Task 12, E4): the badge's rank and the rating beside it."""

    rank: str
    rating: int = Field(ge=0, le=100000)


class FinalResult(_Frozen):
    """What the career ended with: the rank screen, the last turn's stats, and the part of the rating they don't
    explain (skills, fans and everything else the stat score leaves out: C-01 data)."""

    rank: str
    rating: int = Field(ge=0, le=100000)
    stats: dict[str, int]  # the last turn screen's five stats
    stat_score: int  # RatingTables.stat_score(stats)
    residual: int  # rating - stat_score


# --- Grand Concert lessons (R2) ---------------------------------------------------------------------------------------
LessonKind = Literal["stat", "hint", "energy", "song"]  # master.mdb's square_type (scenarios/grand_concert/facts.py)


class LessonCard(_Frozen):
    """One card on the Lessons screen, matched to master.mdb's lesson table by its title and its cost row."""

    index: int = Field(ge=1, le=3)  # 1 = the top card
    name: str  # the lesson's name as master.mdb has it (not the OCR text)
    kind: LessonKind
    effect: str  # a technique's effect line(s) as read; a song's mastery bonus from master.mdb
    cost: dict[str, int]  # every PERF type, 0 where the card costs none
    learnable: bool  # the game's "Learnable!" tag (it agrees with cost <= points, or the read is refused)

    @model_validator(mode="after")
    def _check(self) -> LessonCard:
        _keys_exactly(self.cost, PERF, "cost")
        if any(v < 0 for v in self.cost.values()) or not any(self.cost.values()):
            raise ValueError(f"a lesson costs something and nothing below 0: {self.cost}")
        return self

    @property
    def song(self) -> bool:
        return self.kind == "song"


class LessonsRead(_Frozen):
    """The Lessons screen: the five performance point totals and the three cards, top to bottom."""

    points: dict[str, int]
    cards: tuple[LessonCard, ...]

    @model_validator(mode="after")
    def _check(self) -> LessonsRead:
        _keys_exactly(self.points, PERF, "points")
        if [c.index for c in self.cards] != [1, 2, 3]:
            raise ValueError(f"the Lessons screen has cards 1, 2 and 3, got {[c.index for c in self.cards]}")
        return self


class LessonConfirmRead(_Frozen):
    """The Learn confirm: the lesson's title as read (OCR text) and its "Points Left Over" row."""

    name: str
    points_left: dict[str, int]

    @model_validator(mode="after")
    def _check(self) -> LessonConfirmRead:
        _keys_exactly(self.points_left, PERF, "points_left")
        return self


# --- the skill list (E6, M4.3) ----------------------------------------------------------------------------------------
SkillRowState = Literal["buy", "ticked", "owned"]  # a bright '+'; ticked this visit (lit '-' and Obtained); learned


class SkillRow(_Frozen):
    """One fully visible row of the skill list. `name` is the catalogue's name (the read resolved to one Global skill),
    `read` what the OCR saw. A `buy` row carries its shown cost, its hint level and the index of its '+' among the
    `skill_plus` matches top to bottom (the graph's skill_plus_<n> edge); ticked and owned rows carry neither."""

    name: str
    read: str
    state: SkillRowState
    y: int = Field(ge=0, le=1080)  # the name line's top, reference px
    cost: int | None = Field(default=None, ge=1, le=999)
    hint: int | None = Field(default=None, ge=0, le=5)  # "Hint Lvl N" (0: no tag; None: a tag not read)
    plus: int | None = Field(default=None, ge=1, le=5)

    @model_validator(mode="after")
    def _check(self) -> SkillRow:
        if (self.state == "buy") != (self.cost is not None and self.plus is not None):
            raise ValueError(f"{self.name}: a buy row has a cost and a '+', other rows neither")
        return self


class SkillListRead(_Frozen):
    """The skill list: the skill points left, the rows in view (top to bottom), where the list is scrolled, whether
    Confirm is lit (a row is ticked), and the rows seen but not used, with why (a cut name, an unknown skill...)."""

    points: int = Field(ge=0, le=9999)
    rows: tuple[SkillRow, ...]
    top: bool  # the scrollbar's thumb is at the top of its track
    bottom: bool  # ... at the bottom
    confirm_lit: bool
    skipped: tuple[str, ...] = ()


class SkillConfirmRead(_Frozen):
    """The "Learn the above skills?" confirm: the skill names it lists as read (OCR text), top to bottom."""

    names: tuple[str, ...]
