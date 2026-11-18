"""The Roster page: the owner's trainees as cards, with their plan's distance/style and their results so far.

Read-only: the owned list and the trainee plans are files, the results come from the history of finished, non-shadow
careers (umabot/app/history.py).
"""

from __future__ import annotations

import json
from pathlib import Path

from umabot.app.history import history
from umabot.core.config import ROOT

FIELDS = ("distance", "style", "surface")


def _trainees(path: Path) -> list[dict]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    rows = data.get("trainees") if isinstance(data, dict) else data
    return [r for r in rows or [] if isinstance(r, dict) and r.get("card")]


def roster(
    db_path: Path,
    owned: Path = ROOT / "data" / "owned_trainees.json",
    plans: Path = ROOT / "data" / "trainee_plans.json",
) -> list[dict]:
    """Owned trainees, most played first, then by best rating."""
    plan_by_card = {p["card"]: p for p in _trainees(plans)}
    played: dict[str, list[dict]] = {}
    for h in history(db_path):  # finished careers, shadow runs left out
        if h["trainee"]:
            played.setdefault(h["trainee"], []).append(h)
    out = []
    for t in _trainees(owned):
        card = t["card"]
        plan = plan_by_card.get(card, {})
        outfit, _, name = card.partition("] ")
        runs = played.get(card, [])
        rated = [h for h in runs if h["rating"] is not None]
        best = max(rated, key=lambda h: h["rating"]) if rated else None
        card_id = t.get("card_id") if isinstance(t.get("card_id"), int) else None
        out.append({
            "card": card,
            "card_id": card_id,
            "chara_id": card_id // 100 if card_id else None,
            "name": name if outfit and name else card,
            "outfit": outfit + "]" if outfit and name else "",
            **{f: t.get(f) or plan.get(f) for f in FIELDS},
            "best_rank": best["rank"] if best else None,
            "best_rating": best["rating"] if best else None,
            "careers": len(runs),
        })
    return sorted(out, key=lambda r: (-r["careers"], -(r["best_rating"] or 0)))
