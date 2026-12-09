"""CM23 C3 check: do the owner's packet recordings carry the fields legacy recording reads? Reads only, offline.

    .venv\\Scripts\\python tools/cm_legacy_check.py --runs "runs/2026112*"

For each run's `packets.jsonl`: how many career turn states it holds, and how many carry the two legacy ids
(`chara_info.succession_trained_chara_id_1/2`) and all ten aptitude grades (`chara_info.proper_*`), with the last
career's values. The field names come from UmaLauncher's naming and tools/inherit_calibrate.py; this is the check that
they hold on Global. Exit 0 when at least one turn state carries both, 1 when none does (recording would stay empty),
2 when no recording was found.
"""

from __future__ import annotations

import argparse
import glob
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from umabot.device.packets.turn import aptitudes_of, legacy_ids_of


def check_file(path: Path) -> dict[str, object]:
    states = with_ids = with_apts = 0
    last: dict[str, object] = {}
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            info = json.loads(line)["body"]["data"]["chara_info"]
        except (ValueError, KeyError, TypeError):
            continue
        if not isinstance(info, dict) or not isinstance(info.get("turn"), int):
            continue
        states += 1
        ids, apts = legacy_ids_of(info), aptitudes_of(info)
        with_ids += ids is not None
        with_apts += apts is not None
        last = {"turn": info["turn"], "card_id": info.get("card_id"), "legacy_ids": ids, "aptitudes": apts}
    return {"states": states, "with_legacy_ids": with_ids, "with_aptitudes": with_apts, "last": last}


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs", default="runs/2026112*", help="glob of run folders holding packets.jsonl")
    args = ap.parse_args(argv)
    files = [Path(d) / "packets.jsonl" for d in sorted(glob.glob(args.runs)) if (Path(d) / "packets.jsonl").is_file()]
    if not files:
        print(f"no packets.jsonl under {args.runs}")
        return 2
    ids = apts = 0
    for f in files:
        r = check_file(f)
        ids += int(r["with_legacy_ids"])  # type: ignore[call-overload]
        apts += int(r["with_aptitudes"])  # type: ignore[call-overload]
        print(
            f"{f.parent.name}: {r['states']} turn states, {r['with_legacy_ids']} with legacy ids, "
            f"{r['with_aptitudes']} with aptitudes; last {json.dumps(r['last'], ensure_ascii=False)}"
        )
    ok = ids > 0 and apts > 0
    print("OK: the recordings carry both" if ok else "MISSING: legacy recording would stay empty (fields not seen)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
