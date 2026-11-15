"""Import the owner's old UmaBot events database into data/events.json, trimmed to what the event chooser reads.

The source is the old bot's `data/events.json` (3,481 Global training events: uma, outfit, support card, scenario and
common events with their choices and outcomes; titles from GameTora's EN dictionary, choice text from umamusu.wiki
and game8). Export it with git, never by running anything from uma_ref:

    git -C C:/Users/edede/uma_ref/own/umabot show 68f5fb9:data/events.json > old_events.json
    python tools/import_events.py old_events.json

Each record keeps its title, owner, owner type, story id and source URL; each choice its 1-based index, English text
and outcomes as `[kind, value]`. A random or conditional branch marker (the old bot's BRANCH codes) becomes
`["branch"]`: the chooser counts only the outcomes before it, as the old bot did (uma_bot/game/data.py
`outcome_effects`). Records without a title are dropped.
Usage: python tools/import_events.py OLD_EVENTS_JSON [--source TEXT]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

OUT = Path(__file__).resolve().parent.parent / "data" / "events.json"
DEFAULT_SOURCE = "C:/Users/edede/uma_ref/own/umabot @ 68f5fb9, data/events.json"
# From the old bot (uma_bot/game/data.py BRANCH): outcome codes that split into random or conditional branches
BRANCH = frozenset({"ct", "di", "nl", "di_s", "rs", "rc", "sr"})


def _outcome(o: dict[str, Any]) -> list[str]:
    if o.get("code") in BRANCH:
        return ["branch"]
    kind = str(o.get("kind") or o.get("code") or "")
    value = o.get("value")
    return [kind] if value is None else [kind, str(value)]


def trim(old: dict[str, Any], source: str = DEFAULT_SOURCE) -> dict[str, Any]:
    records = []
    for e in old["records"]:
        title = (e.get("title_en") or e.get("title") or "").strip()
        if not title:
            continue
        records.append(
            {
                "title": title,
                "owner": e.get("owner"),
                "owner_type": e.get("owner_type"),
                "story_id": e.get("story_id"),
                "source": e.get("source"),
                "choices": [
                    {
                        "index": int(c["choice_index"]),
                        "text": c.get("text_en"),
                        "outcomes": [_outcome(o) for o in c.get("outcomes") or []],
                    }
                    for c in e.get("choices") or []
                ],
            }
        )
    meta = {
        "description": "Global training events and their choices' outcomes, for the event chooser's database layer",
        "imported_from": source,
        "importer": "tools/import_events.py",
        "original": old.get("meta", {}),
        "count": len(records),
    }
    return {"meta": meta, "records": records}


def dumps(doc: dict[str, Any]) -> str:
    """Compact JSON with one record per line, so a re-import diffs by event."""
    one = {"ensure_ascii": False, "separators": (",", ":")}
    recs = ",\n".join(json.dumps(r, **one) for r in doc["records"])  # type: ignore[arg-type]
    return f'{{"meta":{json.dumps(doc["meta"], **one)},\n"records":[\n{recs}\n]}}\n'  # type: ignore[arg-type]


def main(argv: list[str]) -> None:
    src = Path(argv[0])
    source = argv[argv.index("--source") + 1] if "--source" in argv else DEFAULT_SOURCE
    doc = trim(json.loads(src.read_text(encoding="utf-8")), source)
    OUT.write_text(dumps(doc), encoding="utf-8")
    print(f"{doc['meta']['count']} events -> {OUT} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main(sys.argv[1:])
