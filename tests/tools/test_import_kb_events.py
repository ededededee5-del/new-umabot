"""tools/import_kb_events.py: KB-A D14 event lines into data/events.json records (plan Task 4, spec D-3)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location("import_kb_events", ROOT / "tools" / "import_kb_events.py")
assert _spec is not None and _spec.loader is not None
kb = importlib.util.module_from_spec(_spec)
sys.modules["import_kb_events"] = kb
_spec.loader.exec_module(kb)

SCOOP = (
    "- **Exhilarating! What a Scoop!** — Top: Stamina +10; Etsuko Otonashi bond +5 || "
    "Bottom: Guts +10; Etsuko Otonashi bond +5"
)


def test_parses_two_choice_line() -> None:
    r = kb.parse_d14_line(SCOOP, owner="", owner_type="scenario")
    assert r is not None
    assert r["title"] == "Exhilarating! What a Scoop!"
    assert r["source"] == "KB-A D14"
    assert [c["index"] for c in r["choices"]] == [1, 2]
    assert r["choices"][0]["outcomes"] == [["stamina", "+10"], ["bond", "+5"]]
    assert r["choices"][1]["outcomes"] == [["guts", "+10"], ["bond", "+5"]]


def test_single_choice_line_with_hint_mood_and_sp() -> None:
    line = "- **What I'm Looking For...** — : Energy +10; Motivation +1; Skill Pts +15; Prepared to Pass hint +1"
    r = kb.parse_d14_line(line, owner="", owner_type="support")
    assert r is not None
    assert r["choices"] == [
        {
            "index": 1,
            "text": None,
            "outcomes": [["energy", "+10"], ["mood", "+1"], ["skill_pts", "+15"], ["skill_hint", "+1"]],
        }
    ]


def test_conditional_line_is_skipped() -> None:
    line = (
        "- **A Three-Legged Race** — : ※ Classic Class, Early November; ※ At least 50000 fans; ; ; Wisdom +20; "
        "Skill points +20; Iron Will hint +1"
    )
    assert kb.parse_d14_line(line, owner="", owner_type="scenario") is None


def test_flattened_random_branches_are_skipped() -> None:
    line = "- **Don't Need to Be Seen** — : Energy +5; Stamina +5; Energy +20; Stamina +15; Slick Surge hint +1"
    assert kb.parse_d14_line(line, owner="", owner_type="support") is None


def test_unknown_outcome_text_is_skipped() -> None:
    line = "- **Odd** — : Speed +10; Something strange happens"
    assert kb.parse_d14_line(line, owner="", owner_type="support") is None


def test_cjk_line_is_skipped() -> None:
    line = "- **ハレノヒ** — : Speed +10"
    assert kb.parse_d14_line(line, owner="", owner_type="scenario") is None


def test_existing_titles_win() -> None:
    old = {"title": "Exhilarating! What a Scoop!", "owner": "", "choices": [{"index": 1, "outcomes": []}]}
    doc = {"meta": {}, "records": [old]}
    new = kb.parse_d14_line(SCOOP, owner="", owner_type="scenario")
    added = kb.merge(doc, [new])
    assert added == 0
    assert doc["records"] == [old]


def test_a_title_that_only_matches_a_skipped_event_is_not_added() -> None:
    # review 2026-11-17: "Sloppy Captain" (random, skipped) and "Sloppy Captain?" normalise alike, so the imported
    # record would answer for the random event too
    doc: dict[str, object] = {"meta": {}, "records": []}
    new = kb.parse_d14_line("- **Sloppy Captain?** — : Speed +5", owner="", owner_type="support")
    assert kb.merge(doc, [new], skipped={kb.norm("Sloppy Captain")}) == 0
    assert doc["records"] == []
