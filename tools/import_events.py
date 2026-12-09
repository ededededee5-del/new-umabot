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

`--uma-guide CHUNK` then checks the support card events against uma.guide's event-rewards chunk (saved from
https://uma.guide/assets/chunks/event-rewards-data.<hash>.js) and corrects random choices whose certain outcomes were
only their best case (`ug_corrections`); `meta.corrections` records the source, date and the choices changed.

Usage: python tools/import_events.py OLD_EVENTS_JSON [--source TEXT]
       python tools/import_events.py --uma-guide CHUNK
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


# --- Cross-check with uma.guide (support card events) ---------------------------------------------------------------
# uma.guide's event-rewards chunk (https://uma.guide/assets/chunks/event-rewards-data.<hash>.js) lists each support
# card event's options with every possible outcome as its own row. Where an option has two or more different rows
# (random or conditional) and our record splits that choice with a branch marker too, the outcomes before our first
# marker are only one of the rows (the old database put the best case first), not what the choice always gives. The
# correction puts in front what every uma.guide row gives at least (per effect, the smallest amount, a row without it
# counting 0, and a loss our record lists for that effect counting too), then a branch marker, then our outcomes
# unchanged. A gain is taken only when our record lists the same kind and amount (a value that differs is JP data or
# a typo: not taken). Re-running changes nothing: a corrected choice already starts with its floor.
UG_KIND = {"speed": "speed", "stamina": "stamina", "power": "power", "guts": "guts", "wit": "wit", "energy": "energy",
           "skill_point": "skill_pts", "mood": "mood", "bond": "bond"}  # fmt: skip
UG_FIELDS = ("hint_lv", *UG_KIND)


def ug_records(chunk: str) -> list[dict[str, Any]]:
    """The records in an uma.guide chunk `const _=JSON.parse(`[...]`)`: the template literal is unescaped and parsed as
    JSON, never evaluated."""
    start = chunk.index("JSON.parse(`") + len("JSON.parse(`")
    buf, i = [], start
    while chunk[i] != "`":
        if chunk[i] == "\\" and chunk[i + 1] in "`\\$":
            buf.append(chunk[i + 1])
            i += 2
            continue
        buf.append(chunk[i])
        i += 1
    return json.loads("".join(buf))  # type: ignore[no-any-return]


def ug_options(rec: dict[str, Any]) -> list[list[dict[str, str]]]:
    """Each option's outcome rows that give something, as {field: value}; options without any are dropped."""
    out = []
    for ok in sorted((k for k in rec if k.startswith("Option_")), key=lambda k: int(k.split("_")[1])):
        rows = []
        for rk in sorted(rec[ok], key=lambda k: int(k.rsplit("_", 1)[1])):
            row = {f: rec[ok][rk].get(f"{f}_{rk}") for f in UG_FIELDS}
            row = {f: str(v) for f, v in row.items() if v not in (None, "", "FALSE")}
            if any(v not in (None, "", "FALSE") for v in rec[ok][rk].values()):
                rows.append(row)
        if rows:
            out.append(rows)
    return out


def _n(v: str) -> int | None:
    try:
        return int(v.replace("+", "").split(",")[0])
    except ValueError:
        return None


def _floor(rows: list[dict[str, str]], ours: list[list[str]]) -> list[list[str]] | None:
    """What every row gives at least, in our outcome format; None if a row's amount can't be read."""
    have = {tuple(o) for o in ours}
    out = []
    for f, kind in UG_KIND.items():
        vals = [_n(r.get(f, "0")) for r in rows]
        if None in vals:
            return None
        ours_neg = [n for o in ours if o[0] == kind and len(o) > 1 and (n := _n(o[1])) is not None and n < 0]
        low = min([v for v in vals if v is not None] + ours_neg)  # a loss either source lists counts
        if low and (low < 0 or (kind, f"{low:+d}") in have):
            out.append([kind, f"{low:+d}"])
    if all("hint_lv" in r for r in rows) and any(o[0] == "skill_hint" for o in ours):
        out.append(["skill_hint", "+1"])
    return out


def _certain(outcomes: list[list[str]]) -> list[list[str]]:
    return outcomes[: outcomes.index(["branch"])] if ["branch"] in outcomes else outcomes


def _value(outcomes: list[list[str]]) -> dict[str, int]:
    """Comparable amounts of the outcomes the chooser counts (all-stats as five stats; hint as 1)."""
    v: dict[str, int] = {}
    for o in outcomes:
        n = _n(o[1]) if len(o) > 1 else None
        if n is None:
            continue
        keys = ("speed", "stamina", "power", "guts", "wit") if o[0] == "all_stats" else (o[0],)
        for k in keys:
            v[k] = v.get(k, 0) + (1 if k == "skill_hint" else n)
    return v


def ug_corrections(doc: dict[str, Any], ug: list[dict[str, Any]]) -> list[tuple[str, int]]:
    """Apply the uma.guide floor to `doc` in place; returns the (story_id, choice index) corrected."""
    by_sid: dict[str, list[dict[str, Any]]] = {}
    for r in doc["records"]:
        by_sid.setdefault(str(r["story_id"]), []).append(r)
    done: list[tuple[str, int]] = []
    seen: set[str] = set()
    for u in ug:
        sid = str(u.get("story_id"))
        if sid in seen or sid not in by_sid:
            continue
        seen.add(sid)
        opts = ug_options(u)
        for rec in by_sid[sid]:
            if len(rec["choices"]) != len(opts):
                continue
            for c, rows in zip(rec["choices"], opts, strict=True):
                if ["branch"] not in c["outcomes"] or len({json.dumps(r, sort_keys=True) for r in rows}) < 2:
                    continue
                floor = _floor(rows, c["outcomes"])
                if floor is None or _value(floor) == _value(_certain(c["outcomes"])):
                    continue
                c["outcomes"] = [*floor, ["branch"], *c["outcomes"]]
                done.append((sid, int(c["index"])))
    return done


def main(argv: list[str]) -> None:
    if argv and argv[0] == "--uma-guide":
        from datetime import date

        doc = json.loads(OUT.read_text(encoding="utf-8"))
        done = ug_corrections(doc, ug_records(Path(argv[1]).read_text(encoding="utf-8")))
        if not done:
            print("0 choices corrected")
            return
        doc["meta"].setdefault("corrections", []).append(
            {
                "step": "python tools/import_events.py --uma-guide CHUNK",
                "source": f"https://uma.guide/assets/chunks/{Path(argv[1]).name.split('chunks_')[-1]}",
                "date": date.today().isoformat(),
                "what": "random choices: the certain outcomes are what every outcome gives at least",
                "choices": [f"{s}#{i}" for s, i in done],
            }
        )
        OUT.write_text(dumps(doc), encoding="utf-8", newline="\n")
        print(f"{len(done)} choices corrected")
        return
    src = Path(argv[0])
    source = argv[argv.index("--source") + 1] if "--source" in argv else DEFAULT_SOURCE
    doc = trim(json.loads(src.read_text(encoding="utf-8")), source)
    OUT.write_text(dumps(doc), encoding="utf-8", newline="\n")
    print(f"{doc['meta']['count']} events -> {OUT} ({OUT.stat().st_size} bytes)")


if __name__ == "__main__":
    main(sys.argv[1:])
