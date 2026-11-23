"""Parse the turn screen's goal line (R19) into a Goal. Anything it doesn't know raises Unsure("goal"), never a guess.

Wordings, as seen on the dev turn frames (golden-b..f, dev-a, dev-d): "Run in <race>", "Place 1st in <race>",
"Place top N in <race>" and "Earn N fans" (no thousands comma in the game's own text, tolerated anyway). The OCR reads
the digit 1 of "1st" as "T" or "l"/"I" and "in" as "In"; the race name keeps the game's short forms ("Japan C.",
"St. Lite Kinen") and only the OCR confusions below are repaired.
"""

from __future__ import annotations

import re

from umabot.core.state import Goal
from umabot.perception.readers.base import Unsure

_FIRST_WORD = r"[1TtlIi]st"  # "1st" as OCR reads it
_RUN = re.compile(r"^run\s+in\s+(?P<race>.+)$", re.IGNORECASE)
_FIRST = re.compile(rf"^place\s+{_FIRST_WORD}\s+in\s+(?P<race>.+)$", re.IGNORECASE)
_TOP = re.compile(r"^place\s+top\s*(?P<n>\d{1,2})\s+in\s+(?P<race>.+)$", re.IGNORECASE)
# "Earn N fans" is the only goal that starts "Earn". OCR drops the f (live 2026-11-15), reads it t (live 2026-11-17),
# and so on: one short word close to "fans" is it (audit 2026-11-18; "wins" or a longer line stays unsure).
# "Earn" itself: its n dropped ("Ear 12000 fans", live 2026-11-22) or "rn" read as "m" ("Eam").
_FANS = re.compile(r"^(?:earn|ear|eam)\s+(?P<n>\d[\d,]*)\s+(?P<word>[^\s]{2,6})$", re.IGNORECASE)
FANS_LIKE = 0.7  # difflib ratio against "fans": ans/fan .86, tans/fars/fan5/fams .75, wins .5

# OCR confusions seen in race names on the dev frames, each as (misread, right): golden-c baa61e72e858 "ORA Finale
# Quallfier", golden-e 30d62e6ea736 "Osaka Hal", dev-a 4e141edc0023 "Asanl Hal F.S.". Whole words only.
OCR_FIXES = {"ORA": "URA", "Quallfier": "Qualifier", "Hal": "Hai", "Asanl": "Asahi"}


def _fix_race(name: str) -> str:
    return " ".join(OCR_FIXES.get(w, w) for w in name.split())


def _fans_word(word: str) -> bool:
    import difflib

    return difflib.SequenceMatcher(None, word.lower().strip(".,:;!"), "fans").ratio() >= FANS_LIKE


def parse_goal(text: str) -> Goal:
    t = " ".join((text or "").split())
    try:
        if (m := _FANS.match(t)) and _fans_word(m["word"]):
            return Goal(kind="fans", fans=int(m["n"].replace(",", "")))
        if m := _FIRST.match(t):
            return Goal(kind="race", race=_fix_race(m["race"]), place=1)
        if m := _TOP.match(t):
            return Goal(kind="race", race=_fix_race(m["race"]), place=int(m["n"]))
        if m := _RUN.match(t):
            return Goal(kind="race", race=_fix_race(m["race"]))
    except ValueError as e:
        raise Unsure("goal", f"{text!r}: {e}") from e
    raise Unsure("goal", repr(text))


def goal_label(goal: Goal) -> str:
    """The goal as a dataset label: `race:<race>:<place|run>` or `fans:<n>`."""
    if goal.kind == "fans":
        return f"fans:{goal.fans}"
    return f"race:{goal.race}:{goal.place if goal.place is not None else 'run'}"


_TO_GO = re.compile(r"(?P<n>\d[\d,]*)\s*fans?\s+to\s+go", re.IGNORECASE)
_MET = re.compile(r"entry\s+criteria\s+met", re.IGNORECASE)


def fans_to_go(line: str | None) -> int | None:
    """A race goal's entry criteria, the goal box's second line (live 2026-11-16): 0 for "Entry criteria met!", N for
    "... N fans to go", None for anything else (not a criteria line, or unread: nothing is done on it)."""
    if not line:
        return None
    if _MET.search(line):
        return 0
    m = _TO_GO.search(line)
    return int(m["n"].replace(",", "")) if m else None
