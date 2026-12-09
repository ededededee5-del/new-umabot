"""Write a dated catalog of master.mdb and what changed since the last one: the patch-day diff (ADR 0010, M5 Task 7;
D2 of the 2026-12 master prompt).

master.mdb is copied to a temp file first and the copy is opened read-only (CLAUDE.md). The snapshot goes to
data/catalog/<YYYY-MM-DD>-<sha256[:8] of master.mdb>/:
- catalog.json: names by id of trainees, cards, skills, races and events (umabot/data/catalog.py);
- tables.json: every table's columns and row count;
- meta.json: when it was written, the full sha256 and the source path (the order of catalogs comes from here).
When an older snapshot exists, diff.md beside it is the patch-day report: added, removed and renamed names; new and
gone tables, columns and row counts; and the new items the bot's data files don't cover yet, each kind with the safe
default the bot falls back to (umabot/data/patch.py). The same game data twice writes nothing new.
Usage: python tools/export_catalog.py [path-to-master.mdb]
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from umabot.data.catalog import Snapshot, Tables, diff, diff_tables, snapshot, tables
from umabot.data.patch import SAFE_DEFAULT, known, uncovered

DEFAULT_MDB = Path(
    r"C:\Program Files (x86)\Steam\steamapps\common\UmamusumePrettyDerby\UmamusumePrettyDerby_Data"
    r"\Persistent\master\master.mdb"
)
ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "catalog"


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def latest(folders: list[Path]) -> Path | None:
    """The catalog written last. By the write time meta.json records, else catalog.json's mtime, never the folder
    name: two data versions on one day would order by hash (M5 review minor), and a git checkout gives every file the
    same mtime (D3)."""

    def written(p: Path) -> float:
        meta = p / "meta.json"
        if meta.exists():
            try:
                return float(json.loads(meta.read_text(encoding="utf-8"))["written"])
            except (ValueError, KeyError, TypeError):
                pass
        cat = p / "catalog.json"
        return cat.stat().st_mtime if cat.exists() else 0.0

    return max(folders, key=lambda p: (written(p), p.name), default=None)


# Kinds whose every uncovered item is listed in the all-items section (the others are only counted: events run to
# thousands, most of them never seen in a Career).
LIST_ALL = ("trainees", "cards")


def report(prev: str, old: Snapshot, new: Snapshot, old_tables: Tables | None, new_tables: Tables, root: Path) -> str:
    """diff.md: what an update changed and what the bot doesn't know yet. A name that was empty before is "named",
    not renamed: master.mdb ships a scenario's rows ahead of its release with empty names (Grandmasters, 2026-11-15)."""
    lines = [f"# Changes since {prev}", ""]
    changes = diff(old, new)
    fresh: dict[str, set[str]] = {}
    for table, parts in changes.items():
        named = [r for r in parts["renamed"] if old[table][r.split(" ", 1)[0]] == ""]
        sections = {
            "added": parts["added"],
            "named": [f"{r.split(' ', 1)[0]} {new[table][r.split(' ', 1)[0]]}" for r in named],
            "removed": parts["removed"],
            "renamed": [r for r in parts["renamed"] if r not in named],
        }
        for kind, rows in sections.items():
            if rows:
                lines += [f"## {table}: {kind} ({len(rows)})", "", *(f"- {r}" for r in rows), ""]
        fresh[table] = {r.split(" ", 1)[0] for r in sections["added"] + sections["named"]}
    if not changes:
        lines += ["No name changes (the data file changed elsewhere).", ""]
    lines += ["## Tables", ""]
    if old_tables is None:
        lines += [f"The previous catalog has no tables.json; {len(new_tables)} tables recorded now.", ""]
    else:
        shapes = diff_tables(old_tables, new_tables)
        for part, rows in shapes.items():
            lines += [f"### {part} ({len(rows)})", "", *(f"- {r}" for r in rows), ""]
        if not shapes:
            lines += ["No table shape changes.", ""]
    bot = known(root)
    gaps = uncovered(new, bot, only=fresh)
    lines += ["## Not covered by the bot's data", "", "New or newly named items the bot's data files lack.", ""]
    for kind, rows in gaps.items():
        lines += [f"### {kind} ({len(rows)}): {SAFE_DEFAULT[kind]}", "", *(f"- {r}" for r in rows), ""]
    if not gaps:
        lines += ["Every new item is in the bot's data files.", ""]
    everything = uncovered(new, bot)
    lines += ["## All items the bot's data lacks", "", "Includes unreleased rows the client already carries.", ""]
    for kind in SAFE_DEFAULT:
        rows = everything.get(kind, [])
        lines.append(f"- {kind}: {len(rows)} of {len(new.get(kind, {}))}")
        if kind in LIST_ALL:
            lines += [f"  - {r}" for r in rows]
    return "\n".join(lines).rstrip() + "\n"


def main(mdb: Path = DEFAULT_MDB, out: Path = OUT, root: Path = ROOT) -> Path:
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "master.mdb"
        shutil.copyfile(mdb, copy)
        full_sha = _sha(copy)
        sha = full_sha[:8]
        existing = sorted(p for p in out.glob("*-*") if p.is_dir()) if out.exists() else []
        same = [p for p in existing if p.name.endswith(sha)]
        if same:
            print(f"unchanged: {same[-1].name}")
            return same[-1]
        snap = snapshot(copy)
        shapes = tables(copy)
    folder = out / f"{dt.date.today().isoformat()}-{sha}"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "catalog.json").write_text(
        json.dumps(snap, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n"
    )
    (folder / "tables.json").write_text(json.dumps(shapes, indent=1) + "\n", encoding="utf-8", newline="\n")
    meta = {"written": time.time(), "sha256": full_sha, "source": str(mdb)}
    (folder / "meta.json").write_text(json.dumps(meta, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"{folder.name}: " + ", ".join(f"{t} {len(v)}" for t, v in snap.items()) + f", {len(shapes)} tables")
    prev = latest(existing)
    if prev is not None:
        old = json.loads((prev / "catalog.json").read_text(encoding="utf-8"))
        old_tables = (
            json.loads((prev / "tables.json").read_text(encoding="utf-8")) if (prev / "tables.json").exists() else None
        )
        (folder / "diff.md").write_text(
            report(prev.name, old, snap, old_tables, shapes, root), encoding="utf-8", newline="\n"
        )
        print(f"diff.md written against {prev.name}")
    return folder


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_MDB)
