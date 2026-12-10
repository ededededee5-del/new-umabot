"""The Grandmasters block (`data.venus_data_set`) of a career response: goddess levels, the Insight Tree, the
fragment each training would bring, and the absorbed Wisdom's active turn (Phase G5).

UNVERIFIED on Global: no Grandmasters recording exists yet. Field names are the JP client's, from
UmamusumeResponseAnalyzer/UmamusumeResponseAnalyzer @ bfcc761, Gallop/SingleModeVenusDataSet.cs and its
SingleModeVenus{SpiritInfo, CharaInfo, CharaCommandInfo, ActiveSpiritEffect}.cs (generated protocol classes; read,
not copied). Ids are master.mdb's (umabot/policy/scenarios/grand_masters/data: goddesses 9040-9042, the spirit ids of
fragments.json). Not wired into the bot: nothing acts on it until a supervised career's recording (`umabot packets
listen`) confirms the schema, `spirit_num` meaning the slot (1-8 fragments, 9+ the crystals above them; ASSUMPTION)
and `is_boost` meaning a double.

Unsure means stop: an impossible block raises `VenusStateError` (unknown ids, a level outside 0-5, a slot twice).
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from functools import cache
from typing import Any

from pydantic import BaseModel, ConfigDict

from umabot.device.packets.turn import FACILITY_OF_COMMAND
from umabot.policy.scenarios.grand_masters import DATA_DIR

GODDESS_OF_CHARA = {9040: "darley", 9041: "barb", 9042: "byerley"}
FRAGMENT_SLOTS = 8
MAX_LEVEL = 5


class VenusStateError(ValueError):
    """The Grandmasters block is there but impossible."""


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class Fragment(_Frozen):
    slot: int  # 1-8
    goddess: str
    kind: str  # speed / stamina / power / guts / wit / skill_pts


class Preview(_Frozen):
    goddess: str  # the colour of the fragment this training brings
    kind: str
    double: bool  # is_boost: two fragments (ASSUMPTION until a recording)


class VenusState(_Frozen):
    levels: dict[str, int]
    fragments: tuple[Fragment, ...]
    crystals: int  # rows above the eight fragment slots
    previews: dict[str, Preview]  # facility -> its fragment
    active: str | None  # the goddess whose absorb turn this is


@cache
def _spirits() -> dict[int, tuple[str, str]]:
    raw = json.loads((DATA_DIR / "fragments.json").read_text(encoding="utf-8"))
    return {f["spirit_id"]: (f["goddess"], f["type"]) for f in raw["fragments"]}


def _spirit(sid: Any) -> tuple[str, str]:
    try:
        return _spirits()[int(sid)]
    except (KeyError, TypeError, ValueError):
        raise VenusStateError(f"unknown spirit id {sid!r}") from None


def read_venus(record: Mapping[str, Any], turn: int) -> VenusState | None:
    """The block of one response (`record['data']`), or None when it has none."""
    data = record.get("data") or {}
    block = data.get("venus_data_set") if isinstance(data, Mapping) else None
    if not block:
        return None
    try:
        levels = {g: 0 for g in GODDESS_OF_CHARA.values()}
        for c in block.get("venus_chara_info_array") or ():
            g = GODDESS_OF_CHARA.get(int(c["chara_id"]))
            lv = int(c["venus_level"])
            if g is None or not 0 <= lv <= MAX_LEVEL:
                raise VenusStateError(f"goddess row {c} is impossible")
            levels[g] = lv
        fragments: list[Fragment] = []
        crystals = 0
        seen: set[int] = set()
        for s in block.get("spirit_info_array") or ():
            slot = int(s["spirit_num"])
            if slot in seen or slot < 1:
                raise VenusStateError(f"spirit slot {slot} twice or impossible")
            seen.add(slot)
            goddess, kind = _spirit(s["spirit_id"])
            if slot <= FRAGMENT_SLOTS:
                fragments.append(Fragment(slot=slot, goddess=goddess, kind=kind))
            else:
                crystals += 1
        previews: dict[str, Preview] = {}
        for c in block.get("venus_chara_command_info_array") or ():
            facility = FACILITY_OF_COMMAND.get(int(c["command_id"]))
            if facility is None:
                raise VenusStateError(f"command {c['command_id']} is no training")
            goddess, kind = _spirit(c["spirit_id"])
            previews[facility] = Preview(goddess=goddess, kind=kind, double=bool(c.get("is_boost")))
        active = None
        for e in block.get("venus_spirit_active_effect_info_array") or ():
            g = GODDESS_OF_CHARA.get(int(e["chara_id"]))
            if g is None:
                raise VenusStateError(f"active effect of unknown chara {e['chara_id']}")
            if int(e["begin_turn"]) <= turn <= int(e["end_turn"]):
                active = g
    except (KeyError, TypeError, ValueError) as err:
        if isinstance(err, VenusStateError):
            raise
        raise VenusStateError(f"venus_data_set unreadable: {err}") from err
    return VenusState(
        levels=levels,
        fragments=tuple(sorted(fragments, key=lambda f: f.slot)),
        crystals=crystals,
        previews=previews,
        active=active,
    )
