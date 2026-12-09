"""Career turn state from the game's own messages (CarrotBlender responses), beside the screen readers.

A home/command response carries `data.chara_info` (stats, caps, energy, mood, turn, skill points, bonds),
`data.home_info.command_info_array` (each training: gains, failure, partners, hints) and `data.unchecked_event_array`
(the event about to show and its choices); Grand Live adds `data.live_data_set` (performance gains). A resumed Career
wraps the same in `data.single_mode_load_common`. Field names and ids adapted from qwcan/UmaLauncher
umalauncher/helper_table.py, training_tracker.py and constants.py (COMMAND_ID_TO_KEY, TARGET_TYPE_TO_KEY,
GL_TOKEN_LIST), checked against jalbarrang/honse-tracker docs/idle-career-format.example.json (Global) and the
command ids in our own recorded requests (101/105/106/103, summer 601-605).

Unsure means stop: a message with turn state that fails any range check raises `PacketStateError`, and the reader
then forgets its last turn so nothing stale is served. The screen readers stay the source the bot acts on; this module
only reads the redacted records (`packets.jsonl`), never the network.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterator, Mapping
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from umabot.core.state import PERF, STATS, Bond, FacilityRead, Mood, Year
from umabot.device.packets.recorder import read_records

Facility = Literal["speed", "stamina", "power", "guts", "wit"]

# command_id -> facility: normal trainings and the summer-camp ones (UmaLauncher constants.COMMAND_ID_TO_KEY)
FACILITY_OF_COMMAND: dict[int, Facility] = {
    101: "speed", 105: "stamina", 102: "power", 103: "guts", 106: "wit",
    601: "speed", 602: "stamina", 603: "power", 604: "guts", 605: "wit",
}  # fmt: skip
# params_inc_dec_info_array target_type -> what it raises (UmaLauncher TARGET_TYPE_TO_KEY; 30 skill points, 10 energy)
STAT_OF_TARGET: dict[int, str] = {1: "speed", 2: "stamina", 3: "power", 4: "guts", 5: "wit"}
TARGET_SP, TARGET_ENERGY = 30, 10
# chara_info key per stat: the game calls Wit "wiz"
GAME_STAT = {"speed": "speed", "stamina": "stamina", "power": "power", "guts": "guts", "wit": "wiz"}
ENERGY_TOLERANCE = 3  # percent: the screen's energy-bar read vs the exact value
# chara_info / trained_chara aptitude fields (1-8 = G..S) by the trainee plan's aptitude key (CM23 C3). Names as
# tools/inherit_calibrate.py reads them (UmaLauncher's naming); not yet checked on a Global capture here:
# tools/cm_legacy_check.py reports whether the owner's recordings carry them.
PROPER_KEY = {
    "proper_ground_turf": "Turf", "proper_ground_dirt": "Dirt",
    "proper_distance_short": "Sprint", "proper_distance_mile": "Mile",
    "proper_distance_middle": "Medium", "proper_distance_long": "Long",
    "proper_running_style_nige": "Front", "proper_running_style_senko": "Pace",
    "proper_running_style_sashi": "Late", "proper_running_style_oikomi": "End",
}  # fmt: skip
GRADES_LOW_TO_HIGH = "GFEDCBAS"


class PacketStateError(ValueError):
    """A message carries turn state, but it is incomplete or impossible."""


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class PacketFacility(_Frozen):
    facility: Facility
    command_id: int
    level: int = Field(ge=1, le=6)
    enabled: bool
    failure: int = Field(ge=0, le=100)  # percent
    gains: dict[str, int]  # every stat plus "sp", like FacilityRead.gains
    energy: int = Field(ge=-100, le=100)  # energy change (negative: costs energy)
    partners: tuple[int, ...]  # training_partner ids: 1-6 deck slots, >100 scenario NPCs
    bonds: tuple[int, ...]  # bond (evaluation, 0-100) of each partner whose bond is known, in partner order
    hints: tuple[int, ...]  # partners showing a skill hint
    performance_gain: dict[str, int]  # Grand Live: da/pa/vo/vi/co -> points; empty elsewhere

    @model_validator(mode="after")
    def _check(self) -> PacketFacility:
        if set(self.gains) != {*STATS, "sp"} or any(not 0 <= v <= 200 for v in self.gains.values()):
            raise ValueError(f"gains out of range: {self.gains}")
        if not set(self.performance_gain) <= set(PERF) or any(v < 1 for v in self.performance_gain.values()):
            raise ValueError(f"performance_gain out of range: {self.performance_gain}")
        if any(not 0 <= b <= 100 for b in self.bonds):
            raise ValueError(f"bonds out of range: {self.bonds}")
        return self


class PacketEvent(_Frozen):
    event_id: int
    story_id: int
    chara_id: int
    support_card_id: int  # 0 when no support card's event
    choices: tuple[int, ...]  # select_index of each choice (the request answers with choice_number)


class PacketTurn(_Frozen):
    """The turn as the game knows it: exact numbers, no OCR. `t` is the record's monotonic time."""

    t: float
    turn: int = Field(ge=1, le=78)
    year: Year
    scenario_id: int
    card_id: int
    energy: int = Field(ge=0)
    max_energy: int = Field(ge=1, le=200)
    mood: Mood
    stats: dict[str, int]
    caps: dict[str, int]
    skill_pts: int = Field(ge=0, le=99999)
    fans: int = Field(ge=0)
    effects: tuple[int, ...]  # chara_effect_id_array: conditions (master.mdb names them)
    facilities: tuple[PacketFacility, ...]
    events: tuple[PacketEvent, ...]
    # CM23 C3, records only (no decision reads them): the career's two legacies (succession_trained_chara_id_1/2) and
    # its aptitude grades now (pink sparks included); None when the message lacks them or has them malformed
    legacy_ids: tuple[int, int] | None = None
    aptitudes: dict[str, str] | None = None

    @model_validator(mode="after")
    def _check(self) -> PacketTurn:
        if self.energy > self.max_energy:
            raise ValueError(f"energy {self.energy} above its max {self.max_energy}")
        if set(self.stats) != set(STATS) or set(self.caps) != set(STATS):
            raise ValueError("stats and caps need every stat")
        for s in STATS:
            if not 1 <= self.stats[s] <= self.caps[s] <= 2500:
                raise ValueError(f"{s} {self.stats[s]} / cap {self.caps[s]} is impossible")
        return self

    @property
    def energy_pct(self) -> int:
        """Energy as the screen's bar shows it: percent of the max."""
        return round(100 * self.energy / self.max_energy)

    def facility(self, name: str) -> PacketFacility | None:
        return next((f for f in self.facilities if f.facility == name), None)


def year_of(turn: int) -> Year:
    """Same split as the screen reader (perception/readers/turn.py `_year_of`): the finale counts as senior."""
    return "junior" if turn <= 24 else "classic" if turn <= 48 else "senior"


def _career_data(body: Any) -> Mapping[str, Any] | None:
    data = body.get("data") if isinstance(body, Mapping) else None
    if not isinstance(data, Mapping):
        return None
    common = data.get("single_mode_load_common")
    if isinstance(common, Mapping):  # a resumed Career (UmaLauncher carrotjuicer.py handle_response)
        data = {**data, **common}
    return data if isinstance(data.get("chara_info"), Mapping) and "turn" in data["chara_info"] else None


def _int(m: Mapping[str, Any], key: str, where: str) -> int:
    v = m.get(key)
    if isinstance(v, bool) or not isinstance(v, int):
        raise PacketStateError(f"{where}.{key} is {v!r}, not a number")
    return v


def _ints(v: Any, where: str) -> tuple[int, ...]:
    if v is None:
        return ()
    if not isinstance(v, list) or any(isinstance(x, bool) or not isinstance(x, int) for x in v):
        raise PacketStateError(f"{where} is {v!r}, not a list of numbers")
    return tuple(v)


def _list(v: Any, where: str) -> list[Mapping[str, Any]]:
    if v is None:
        return []
    if not isinstance(v, list) or not all(isinstance(x, Mapping) for x in v):
        raise PacketStateError(f"{where} is not a list of maps")
    return v


def _bonds(info: Mapping[str, Any]) -> dict[int, int]:
    out: dict[int, int] = {}
    for e in _list(info.get("evaluation_info_array"), "chara_info.evaluation_info_array"):
        pid = e.get("training_partner_id", e.get("target_id"))  # JP/UmaLauncher name; honse-tracker shows target_id
        if isinstance(pid, int) and isinstance(e.get("evaluation"), int):
            out[pid] = e["evaluation"]
    return out


def _performance(data: Mapping[str, Any]) -> dict[int, dict[str, int]]:
    live = data.get("live_data_set")
    if not isinstance(live, Mapping):
        return {}
    out: dict[int, dict[str, int]] = {}
    for c in _list(live.get("command_info_array"), "live_data_set.command_info_array"):
        gains: dict[str, int] = {}
        for p in _list(c.get("performance_inc_dec_info_array"), "performance_inc_dec_info_array"):
            kind = _int(p, "performance_type", "performance_inc_dec_info_array")
            if not 1 <= kind <= len(PERF):
                raise PacketStateError(f"unknown performance_type {kind}")
            value = _int(p, "value", "performance_inc_dec_info_array")
            if value:
                gains[PERF[kind - 1]] = gains.get(PERF[kind - 1], 0) + value
        out[_int(c, "command_id", "live_data_set.command_info_array")] = gains
    return out


def aptitudes_of(m: Mapping[str, Any]) -> dict[str, str] | None:
    """{"Turf": "A", ...} from the ten `proper_*` fields, or None unless all ten are 1-8 (never a partial read)."""
    out: dict[str, str] = {}
    for field, key in PROPER_KEY.items():
        v = m.get(field)
        if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= len(GRADES_LOW_TO_HIGH):
            return None
        out[key] = GRADES_LOW_TO_HIGH[v - 1]
    return out


def legacy_ids_of(m: Mapping[str, Any]) -> tuple[int, int] | None:
    """The two legacies' trained_chara ids, or None unless both are positive numbers (0: an empty slot)."""
    ids = (m.get("succession_trained_chara_id_1"), m.get("succession_trained_chara_id_2"))
    if any(isinstance(v, bool) or not isinstance(v, int) or v <= 0 for v in ids):
        return None
    return (int(ids[0]), int(ids[1]))  # type: ignore[arg-type]


def _facilities(data: Mapping[str, Any], bonds: dict[int, int]) -> tuple[PacketFacility, ...]:
    home = data.get("home_info")
    if not isinstance(home, Mapping):
        return ()
    perf = _performance(data)
    out: list[PacketFacility] = []
    for c in _list(home.get("command_info_array"), "home_info.command_info_array"):
        cid = _int(c, "command_id", "command_info_array")
        facility = FACILITY_OF_COMMAND.get(cid)
        if facility is None:
            continue  # rest, outing, infirmary, race, scenario commands
        gains: dict[str, int] = {k: 0 for k in (*STATS, "sp")}
        energy = 0
        for p in _list(c.get("params_inc_dec_info_array"), f"command {cid} params_inc_dec_info_array"):
            target, value = _int(p, "target_type", f"command {cid}"), _int(p, "value", f"command {cid}")
            if target in STAT_OF_TARGET:
                gains[STAT_OF_TARGET[target]] += value
            elif target == TARGET_SP:
                gains["sp"] += value
            elif target == TARGET_ENERGY:
                energy += value
        partners = _ints(c.get("training_partner_array"), f"command {cid} training_partner_array")
        out.append(
            PacketFacility(
                facility=facility, command_id=cid, level=_int(c, "level", f"command {cid}"),
                enabled=bool(c.get("is_enable", 1)), failure=_int(c, "failure_rate", f"command {cid}"),
                gains=gains, energy=energy, partners=partners,
                bonds=tuple(bonds[p] for p in partners if p in bonds),
                hints=_ints(c.get("tips_event_partner_array"), f"command {cid} tips_event_partner_array"),
                performance_gain=perf.get(cid, {}),
            )
        )  # fmt: skip
    return tuple(out)


def _events(data: Mapping[str, Any]) -> tuple[PacketEvent, ...]:
    out: list[PacketEvent] = []
    for e in _list(data.get("unchecked_event_array"), "unchecked_event_array"):
        contents = e.get("event_contents_info")
        contents = contents if isinstance(contents, Mapping) else {}
        choices = _list(contents.get("choice_array"), "event_contents_info.choice_array")
        out.append(
            PacketEvent(
                event_id=_int(e, "event_id", "unchecked_event_array"),
                story_id=_int(e, "story_id", "unchecked_event_array"),
                chara_id=_int(e, "chara_id", "unchecked_event_array"),
                support_card_id=contents.get("support_card_id") or 0,
                choices=tuple(_int(c, "select_index", "choice_array") for c in choices),
            )
        )
    return tuple(out)


def parse_turn(body: Any, t: float = 0.0) -> PacketTurn | None:
    """The turn state in one response body (raw or redacted), or None when it carries none.
    Raises PacketStateError when it carries turn state that is incomplete or impossible."""
    data = _career_data(body)
    if data is None:
        return None
    info = data["chara_info"]
    try:
        turn = _int(info, "turn", "chara_info")
        return PacketTurn(
            t=t, turn=turn, year=year_of(turn) if 1 <= turn <= 78 else "senior",
            scenario_id=_int(info, "scenario_id", "chara_info"), card_id=_int(info, "card_id", "chara_info"),
            energy=_int(info, "vital", "chara_info"), max_energy=_int(info, "max_vital", "chara_info"),
            mood=Mood(_int(info, "motivation", "chara_info")),
            stats={s: _int(info, g, "chara_info") for s, g in GAME_STAT.items()},
            caps={s: _int(info, f"max_{g}", "chara_info") for s, g in GAME_STAT.items()},
            skill_pts=_int(info, "skill_point", "chara_info"), fans=_int(info, "fans", "chara_info"),
            effects=_ints(info.get("chara_effect_id_array"), "chara_info.chara_effect_id_array"),
            facilities=_facilities(data, _bonds(info)), events=_events(data),
            legacy_ids=legacy_ids_of(info), aptitudes=aptitudes_of(info),
        )  # fmt: skip
    except PacketStateError:
        raise
    except (ValidationError, ValueError) as e:  # Mood(7) raises a plain ValueError
        raise PacketStateError(str(e)) from e


def cross_check(pt: PacketTurn, screen: Any) -> list[str]:
    """Where the packet turn and the screen's TurnState disagree (empty: they agree). For logging alongside the
    screen readers; it decides nothing."""
    out: list[str] = []
    if pt.turn != screen.turn:
        out.append(f"turn: packet {pt.turn}, screen {screen.turn}")
    if abs(pt.energy_pct - screen.energy) > ENERGY_TOLERANCE:
        out.append(f"energy: packet {pt.energy_pct}%, screen {screen.energy}%")
    if pt.mood != screen.mood:
        out.append(f"mood: packet {pt.mood.name}, screen {Mood(screen.mood).name}")
    out += [f"{s}: packet {pt.stats[s]}, screen {screen.stats[s]}" for s in STATS if pt.stats[s] != screen.stats.get(s)]
    if pt.skill_pts != screen.skill_pts:
        out.append(f"skill points: packet {pt.skill_pts}, screen {screen.skill_pts}")
    return out


def describe(pt: PacketTurn) -> str:
    """One line: turn, energy, mood, stats, skill points, each training's gains and failure, pending events."""
    stats = " ".join(f"{s[:3]} {pt.stats[s]}" for s in STATS)
    line = f"turn {pt.turn} energy {pt.energy}/{pt.max_energy} mood {pt.mood.name.lower()} {stats} sp {pt.skill_pts}"
    for f in pt.facilities:
        gain = "+".join(f"{v}{k[:3]}" for k, v in f.gains.items() if v)
        line += f" | {f.facility} {gain or '-'} fail {f.failure}%{'' if f.enabled else ' (off)'}"
    for e in pt.events:
        line += f" | event {e.event_id} story {e.story_id} choices {list(e.choices)}"
    return line


def _bond_colour(value: int) -> Bond:
    """The gauge colour the screen shows (sim/adapter.py bond_colour: blue < 60, green < 80, orange < 100)."""
    return "max" if value >= 100 else "orange" if value >= 80 else "green" if value >= 60 else "blue"


def packet_facility_reads(pt: PacketTurn) -> dict[str, FacilityRead]:
    """The turn's facilities as the training screen's reader returns them (speed, owner 2026-11-17): the bot reads
    one facility on screen, and when the packet agrees with it the other four come from here instead of four taps.
    Disabled facilities are left out; the level is capped at the screen's 5."""
    out: dict[str, FacilityRead] = {}
    for f in pt.facilities:
        if not f.enabled:
            continue
        out[f.facility] = FacilityRead(
            facility=f.facility,
            level=min(f.level, 5),
            gains={k: min(v, 100) for k, v in f.gains.items()},
            failure=min(f.failure, 99),
            bonds=tuple(_bond_colour(b) for b in f.bonds),
            bond_fill=f.bonds,
            hints=min(len(f.hints), 6),
            performance_gain=dict(f.performance_gain),
        )
    return out


def seed_from_previous(reader: PacketTurnReader, runs_dir: Path, current: Path) -> Path | None:
    """Feed `reader` the newest earlier run's `packets.jsonl` that recorded anything (newest by its last write); the
    recording used, or None. A resumed run in the middle of a turn records nothing until the game's next server call
    (live 2026-11-22, Maruzensky turn 77); its policy still uses the packet only for the turn on screen, and only once
    the screen agrees with it (TrainScanFlow)."""
    files = [
        f
        for f in Path(runs_dir).glob("*/packets.jsonl")
        if f.parent.resolve() != Path(current).resolve() and f.stat().st_size > 0
    ]
    if not files:
        return None
    last = max(files, key=lambda f: f.stat().st_mtime)
    for rec in read_records(last):
        reader.feed(rec)
    return last


def turn_logger(log: Callable[[str], None]) -> Callable[[dict[str, Any]], None]:
    """A PacketCapture `on_record` that logs each turn state it reads (`packets.read_state`); it decides nothing."""
    reader = PacketTurnReader(log=lambda s: log(f"packets: {s}"))

    def on_record(rec: dict[str, Any]) -> None:
        pt = reader.feed(rec)
        if pt is not None:
            log(f"packets: {describe(pt)}")

    return on_record


class PacketTurnReader:
    """Feed it recorder records (PacketCapture `on_record`, or a recording); `latest` is the newest turn state, or
    None after a message whose turn state was bad (never a stale one). `fresh()` adds an age limit."""

    def __init__(self, log: Callable[[str], None] | None = None) -> None:
        self.log = log or logging.getLogger("umabot.packets").warning
        self.latest: PacketTurn | None = None
        self.errors = 0

    def feed(self, rec: Mapping[str, Any]) -> PacketTurn | None:
        """The turn state this record carries (also kept as `latest`), or None."""
        if rec.get("kind") != "response":
            return None
        t = rec.get("t")
        try:
            pt = parse_turn(rec.get("body"), float(t) if isinstance(t, (int, float)) else 0.0)
        except PacketStateError as e:
            self.errors += 1
            self.latest = None
            self.log(f"packet #{rec.get('i')}: turn state unreadable, ignored ({e})")
            return None
        if pt is not None:
            self.latest = pt
        return pt

    def fresh(self, now: float, max_age: float) -> PacketTurn | None:
        pt = self.latest
        return pt if pt is not None and now - pt.t <= max_age else None

    @classmethod
    def read_file(cls, path: Path, log: Callable[[str], None] | None = None) -> Iterator[PacketTurn]:
        """Every turn state in a `packets.jsonl` recording, in order."""
        reader = cls(log)
        for rec in read_records(path):
            pt = reader.feed(rec)
            if pt is not None:
                yield pt
