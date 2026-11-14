"""Rating model: stat score, skill-free rank lookup (GK03, playbook 3.2).

The tables are the owner's game-knowledge CSVs, loaded in place (plan ruling 12).
"""

from __future__ import annotations

import csv
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from umabot.core.config import ROOT
from umabot.core.state import STATS

GK_DATA = ROOT / "docs" / "reference" / "game-knowledge" / "data"
MAX_STAT = 2500


@dataclass(frozen=True)
class RatingTables:
    stat_scores: tuple[int, ...]  # index = stat value 0..2500, value = rating score
    thresholds: tuple[tuple[int, str], ...]  # (min_rating, rank), ascending

    @classmethod
    def load(cls, data_dir: Path = GK_DATA) -> RatingTables:
        with (data_dir / "stat_score_table.csv").open(encoding="utf-8", newline="") as f:
            rows = {int(r["stat"]): int(r["rating_score"]) for r in csv.DictReader(f)}
        scores = tuple(rows[i] for i in range(MAX_STAT + 1))
        with (data_dir / "rank_thresholds.csv").open(encoding="utf-8", newline="") as f:
            th = sorted((int(r["min_rating"]), r["rank"]) for r in csv.DictReader(f))
        return cls(scores, tuple(th))

    def sst(self, stat: int) -> int:
        """Rating score of one stat value."""
        if not 0 <= stat <= MAX_STAT:
            raise ValueError(f"stat {stat} outside 0..{MAX_STAT}")
        return self.stat_scores[stat]

    def stat_score(self, stats: Mapping[str, int]) -> int:
        """Summed rating score of the five stats."""
        if set(stats) != set(STATS):
            raise ValueError(f"stats must be exactly {STATS}, got {sorted(stats)}")
        return sum(self.sst(stats[s]) for s in STATS)

    def rank(self, rating: int) -> str:
        """The rank with the highest threshold at or below `rating`."""
        best = self.thresholds[0][1]
        for minimum, name in self.thresholds:
            if minimum > rating:
                break
            best = name
        return best
