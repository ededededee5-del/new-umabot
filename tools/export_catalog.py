"""Write a dated catalog of master.mdb names and what changed since the last one (ADR 0010, M5 Task 7).

master.mdb is copied to a temp file first and the copy is opened read-only (CLAUDE.md). The snapshot goes to
data/catalog/<YYYY-MM-DD>-<sha256[:8] of master.mdb>/catalog.json; when an older snapshot exists, diff.md beside it
lists the added, removed and renamed trainees, cards, skills, races and events. The same game data twice writes nothing
new.
Usage: python tools/export_catalog.py [path-to-master.mdb]
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from umabot.data.catalog import diff, snapshot

DEFAULT_MDB = Path(
    r"C:\Program Files (x86)\Steam\steamapps\common\UmamusumePrettyDerby\UmamusumePrettyDerby_Data"
    r"\Persistent\master\master.mdb"
)
OUT = Path(__file__).resolve().parent.parent / "data" / "catalog"


def _sha(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def latest(folders: list[Path]) -> Path | None:
    """The catalog written last. By its catalog.json's write time, not the folder name: two data versions on one day
    would order by hash (M5 review minor)."""

    def written(p: Path) -> float:
        cat = p / "catalog.json"
        return cat.stat().st_mtime if cat.exists() else 0.0

    return max(folders, key=lambda p: (written(p), p.name), default=None)


def main(mdb: Path = DEFAULT_MDB, out: Path = OUT) -> Path:
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / "master.mdb"
        shutil.copyfile(mdb, copy)
        sha = _sha(copy)[:8]
        existing = sorted(p for p in out.glob("*-*") if p.is_dir()) if out.exists() else []
        same = [p for p in existing if p.name.endswith(sha)]
        if same:
            print(f"unchanged: {same[-1].name}")
            return same[-1]
        snap = snapshot(copy)
    folder = out / f"{dt.date.today().isoformat()}-{sha}"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "catalog.json").write_text(json.dumps(snap, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{folder.name}: " + ", ".join(f"{t} {len(v)}" for t, v in snap.items()))
    prev = latest(existing)
    if prev is not None:
        old = json.loads((prev / "catalog.json").read_text(encoding="utf-8"))
        changes = diff(old, snap)
        lines = [f"# Changes since {prev.name}", ""]
        for table, parts in changes.items():
            for kind, rows in parts.items():
                if rows:
                    lines += [f"## {table}: {kind} ({len(rows)})", "", *(f"- {r}" for r in rows), ""]
        if not changes:
            lines.append("No name changes (the data file changed elsewhere).")
        (folder / "diff.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"diff.md: {sum(len(r) for p in changes.values() for r in p.values())} changes since {prev.name}")
    return folder


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_MDB)
