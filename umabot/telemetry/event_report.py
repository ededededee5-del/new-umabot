"""Each career's unknown-event rate (M5 exit: < 2 %): the share of event_choice decisions that fell to the top-choice
default (rule EVENT-DEFAULT, layer `default`), read from the run DB without writing to it."""

from __future__ import annotations

import json
import sqlite3
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from umabot.telemetry.rundb import read_only_uri

TARGET = 0.02  # M5 exit criterion: unknown-event rate below 2 %


@dataclass(frozen=True)
class EventStats:
    career_id: str
    total: int
    default: int
    by_layer: dict[str, int]
    defaults: tuple[str, ...]  # the `why` of each default decision, in order

    @property
    def rate(self) -> float:
        return self.default / self.total if self.total else 0.0


def event_stats(db: Path, career_id: str | None = None) -> list[EventStats]:
    """One EventStats per career with event decisions (or just `career_id`), newest career first."""
    con = sqlite3.connect(read_only_uri(db), uri=True)
    try:
        rows = con.execute(
            "SELECT d.career_id, d.layer, d.inputs_json FROM decisions d LEFT JOIN careers c USING (career_id)"
            " WHERE d.screen = 'event_choice' AND (? IS NULL OR d.career_id = ?)"
            " ORDER BY c.started DESC, d.career_id, d.seq",
            (career_id, career_id),
        ).fetchall()
    finally:
        con.close()
    order: list[str] = []
    layers: dict[str, Counter[str]] = {}
    whys: dict[str, list[str]] = {}
    for cid, layer, inputs in rows:
        if cid not in layers:
            order.append(cid)
            layers[cid], whys[cid] = Counter(), []
        layers[cid][layer] += 1
        if layer == "default":
            whys[cid].append(str(json.loads(inputs or "{}").get("why", "")))
    return [
        EventStats(c, sum(layers[c].values()), layers[c]["default"], dict(layers[c]), tuple(whys[c])) for c in order
    ]
