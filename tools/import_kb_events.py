"""Add the event titles the owner's knowledge base A (Part D14) lists and data/events.json lacks (plan Task 4, D-3).

D14 is a community dataset: all Global trainee outfits, about 1,088 support-card events, and common/scenario events,
one bullet per event, e.g. `- **Title** — Top: Speed +10; Bond +5 || Bottom: Guts +10`. Choices are separated by
` || `, and their effects by `; `. A choice is read only when every effect is a plain, certain gain this database
already uses. Anything else skips the whole event, so nothing is guessed:
- a condition (`※`), an empty effect, or any effect text not understood;
- a kind listed twice in one choice (D14 runs a random event's outcomes together, e.g. "Energy +5; Stamina +5;
  Energy +20; Stamina +15");
- CJK text (JP-only events).
A title events.json already has keeps its existing record. New records cite `source: "KB-A D14"`.

Usage: python tools/import_kb_events.py KB_A_PATH [--write]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections.abc import Collection, Sequence
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
EVENTS = ROOT / "data" / "events.json"
for _p in (ROOT, ROOT / "tools"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from import_events import dumps  # noqa: E402  (same writer: one record per line)

from umabot.policy.events.database import norm  # noqa: E402  (the lookup's own title form)

SOURCE = "KB-A D14"
LINE = re.compile(r"^- \*\*(?P<title>.+?)\*\* — (?P<body>.*)$")
CHOICE_LABELS = ("Top", "Middle", "Bottom", "")
CJK = re.compile(r"[぀-ヿ㐀-鿿가-힯]")
NUM = r"([+-]\d+)"
EFFECTS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(rf"^Speed {NUM}$"), "speed"),
    (re.compile(rf"^Stamina {NUM}$"), "stamina"),
    (re.compile(rf"^Power {NUM}$"), "power"),
    (re.compile(rf"^Guts {NUM}$"), "guts"),
    (re.compile(rf"^(?:Wit|Wisdom) {NUM}$"), "wit"),
    (re.compile(rf"^All stats {NUM}$", re.I), "all_stats"),
    (re.compile(rf"^Energy {NUM}$"), "energy"),
    (re.compile(rf"^Max(?:imum)? Energy {NUM}$", re.I), "max_energy"),
    (re.compile(rf"^(?:Motivation|Mood) {NUM}$"), "mood"),
    (re.compile(rf"^Skill (?:Pts|points) {NUM}$", re.I), "skill_pts"),
    (re.compile(rf"^(?:.+ )?[Bb]ond {NUM}$"), "bond"),
    (re.compile(rf"^.+ hint {NUM}$"), "skill_hint"),
)
TRAINEE_HEADER = re.compile(r"^#### (?P<name>.+?) \[(?P<outfit>.+)\] \(card \d+\)$")


def _effect(text: str) -> list[str] | None:
    for pat, kind in EFFECTS:
        m = pat.match(text)
        if m:
            return [kind, m.group(1)]
    return None


def _choice(text: str) -> list[list[str]] | None:
    label, sep, effects = text.partition(":")
    if not sep or label.strip() not in CHOICE_LABELS:
        return None
    out: list[list[str]] = []
    for part in (p.strip() for p in effects.split(";")):
        e = _effect(part)
        if e is None or any(o[0] == e[0] for o in out):
            return None  # not understood, or a kind twice: D14 ran two random outcomes together
        out.append(e)
    return out or None


def parse_d14_line(line: str, owner: str, owner_type: str) -> dict[str, Any] | None:
    """One D14 bullet as an events.json record, or None when any part of it isn't certain."""
    m = LINE.match(line.strip())
    if m is None or "※" in line or CJK.search(line):
        return None
    choices = []
    for i, text in enumerate(m.group("body").split(" || "), start=1):
        outcomes = _choice(text)
        if outcomes is None:
            return None
        choices.append({"index": i, "text": None, "outcomes": outcomes})
    return {
        "title": m.group("title").strip(),
        "owner": owner,
        "owner_type": owner_type,
        "story_id": None,
        "source": SOURCE,
        "choices": choices,
    }


def parse_d14(text: str) -> tuple[list[dict[str, Any]], set[str]]:
    """Every certain record in D14 (scenario/common, support and trainee sections), and the titles skipped (in the
    lookup's norm() form: a certain record whose title matches one of them is refused by merge)."""
    lines = text.splitlines()
    start = next(i for i, ln in enumerate(lines) if ln.startswith("## D14."))
    owner, owner_type = "", "scenario"
    out: list[dict[str, Any]] = []
    skipped: set[str] = set()
    for ln in lines[start + 1 :]:
        if ln.startswith("## "):
            break
        if ln.startswith("### Scenario"):
            owner, owner_type = "", "scenario"
        elif ln.startswith("### Support"):
            owner, owner_type = "", "support"
        elif h := TRAINEE_HEADER.match(ln):
            owner, owner_type = f"[{h.group('outfit')}] {h.group('name')}", "uma_outfit"
        elif ln.startswith("- **"):
            r = parse_d14_line(ln, owner, owner_type)
            if r is None:
                m = LINE.match(ln.strip())
                skipped.add(norm(m.group("title")) if m else ln)
            else:
                out.append(r)
    return out, skipped


def merge(doc: dict[str, Any], new: Sequence[dict[str, Any] | None], skipped: Collection[str] = ()) -> int:
    """Append each record whose title events.json doesn't have yet; returns how many were added. A title that matches
    a skipped D14 event (`skipped`, norm() form) is refused too: the lookup can't tell the two apart (review
    2026-11-17: "Sloppy Captain" random, "Sloppy Captain?" certain)."""
    have = {norm(r["title"]) for r in doc["records"]}  # compared as the lookup compares them
    added = 0
    for r in new:
        if r is None or norm(r["title"]) in have or norm(r["title"]) in skipped:
            continue
        doc["records"].append(r)
        have.add(norm(r["title"]))
        added += 1
    return added


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kb", type=Path, help="UMAMUSUME_BOT_KNOWLEDGE_BASE.md")
    ap.add_argument("--write", action="store_true", help="write data/events.json (default: report only)")
    args = ap.parse_args(argv)
    records, skipped = parse_d14(args.kb.read_text(encoding="utf-8"))
    doc = json.loads(EVENTS.read_text(encoding="utf-8"))
    before = len(doc["records"])
    added = merge(doc, records, skipped)
    print(f"D14: {len(records)} certain records, {len(skipped)} titles skipped; {added} new titles added to {before}")
    if args.write and added:
        doc["meta"]["kb_import"] = {
            "source": "docs/reference/knowledge-base-2026-11-17/UMAMUSUME_BOT_KNOWLEDGE_BASE.md, Part D14",
            "importer": "tools/import_kb_events.py",
            "date": "2026-11-17",
            "added": added,
        }
        doc["meta"]["count"] = len(doc["records"])
        EVENTS.write_text(dumps(doc), encoding="utf-8", newline="\n")
        print("written")
    return 0


if __name__ == "__main__":
    sys.exit(main())
