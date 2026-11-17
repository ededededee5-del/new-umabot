"""tools/import_events.py: the old UmaBot's events database, trimmed to what the event chooser reads."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))

from import_events import trim, ug_corrections, ug_records  # noqa: E402

OLD = {
    "meta": {"file": "events", "server": "global (Steam)", "built": "2026-10-31", "count": 2},
    "records": [
        {
            "title": "Extra Training",
            "title_en": "Extra Training",
            "owner": "Common",
            "owner_type": "common",
            "story_id": "1",
            "source": "https://example/a.json",
            "fetched": "2026-10-31",
            "verified": True,
            "note": None,
            "single_outcome": False,
            "title_en_source": "x",
            "choices": [
                {
                    "choice_index": 1,
                    "text_ja": None,
                    "text_en": "Let's do some extra training!",
                    "text_en_source": "y",
                    "outcome_text_en_game8": ["5 Energy"],
                    "outcomes": [
                        {"code": "en", "kind": "energy", "value": "-5"},
                        {"code": "di", "kind": "random_divider"},
                        {"code": "sk", "kind": "skill_hint", "skill": "Corner Adept", "value": "+1"},
                    ],
                },
                {"choice_index": 2, "text_en": None, "outcomes": [{"code": "en", "kind": "energy", "value": "+5"}]},
            ],
        },
        {"title": "", "title_en": "", "owner": "X", "owner_type": "uma", "story_id": "2", "choices": []},
    ],
}


def test_trim_keeps_what_the_chooser_reads_and_the_provenance() -> None:
    doc = trim(OLD, source="uma_ref/own/umabot@68f5fb9:data/events.json")
    assert doc["meta"]["imported_from"] == "uma_ref/own/umabot@68f5fb9:data/events.json"
    assert doc["meta"]["original"]["built"] == "2026-10-31"
    assert doc["meta"]["count"] == 1  # the untitled record is dropped
    (rec,) = doc["records"]
    assert rec == {
        "title": "Extra Training",
        "owner": "Common",
        "owner_type": "common",
        "story_id": "1",
        "source": "https://example/a.json",
        "choices": [
            {"index": 1, "text": "Let's do some extra training!", "outcomes": [["energy", "-5"], ["branch"], ["skill_hint", "+1"]]},
            {"index": 2, "text": None, "outcomes": [["energy", "+5"]]},
        ],
    }  # fmt: skip


def _ug_row(n: int, k: int, **fields: str) -> dict[str, str | None]:
    """One uma.guide outcome row: every field present, null unless given (as the chunk lists them)."""
    names = ("skill_name", "skill_id", "hint_lv", "speed", "stamina", "power", "guts", "wit", "energy", "skill_point",
             "mood", "bond", "random")  # fmt: skip
    row: dict[str, str | None] = {f"{f}_Option_{n}_Outcome_{k}": None for f in names}
    row[f"scenario_link_Option_{n}_Outcome_{k}"] = "FALSE"
    row.update({f"{f}_Option_{n}_Outcome_{k}": v for f, v in fields.items()})
    return row


UG = {
    "story_id": "809005005",
    "event_name": "Trusty Teamwork?!",
    "Option_1": {
        "Option_1_Outcome_1": _ug_row(1, 1, energy="+30", mood="+1", bond="+5"),
        "Option_1_Outcome_2": _ug_row(1, 2, energy="+10", mood="-1", bond="+5"),
    },
    "Option_2": {"Option_2_Outcome_1": _ug_row(2, 1), "Option_2_Outcome_2": _ug_row(2, 2)},
}


def _doc(outcomes: list[list[str]]) -> dict[str, Any]:
    rec = {"title": "Trusty Teamwork?!", "owner": "Sasami Anshinzawa", "owner_type": "support_friend",
           "story_id": "809005005", "source": "x", "choices": [{"index": 1, "text": None, "outcomes": outcomes}]}  # fmt: skip
    return {"meta": {}, "records": [rec]}


def test_uma_guide_chunk_is_parsed_not_run() -> None:
    chunk = "const _=JSON.parse(`" + json.dumps([UG]).replace("\\", "\\\\") + "`);export{_ as default};"
    assert ug_records(chunk) == [UG]


def test_a_random_choice_gets_its_floor_in_front() -> None:
    old = [["energy", "+30"], ["mood", "+1"], ["branch"], ["bond", "+5"], ["branch"], ["energy", "+10"], ["mood", "-1"], ["bond", "+5"]]  # fmt: skip
    doc = _doc([list(o) for o in old])
    assert ug_corrections(doc, [UG]) == [("809005005", 1)]
    (c,) = doc["records"][0]["choices"]
    assert c["outcomes"] == [["energy", "+10"], ["mood", "-1"], ["bond", "+5"], ["branch"], *old]
    assert ug_corrections(doc, [UG]) == []  # a second run changes nothing


def test_a_gain_our_record_does_not_list_is_not_taken() -> None:
    doc = _doc([["energy", "+30"], ["mood", "+1"], ["branch"], ["energy", "+20"], ["mood", "-1"]])
    ug_corrections(doc, [UG])
    (c,) = doc["records"][0]["choices"]
    assert c["outcomes"][:3] == [["mood", "-1"], ["branch"], ["energy", "+30"]]  # uma.guide's +10 energy isn't ours


def test_a_choice_without_our_branch_marker_is_left_alone() -> None:
    doc = _doc([["energy", "+30"], ["mood", "+1"]])
    assert ug_corrections(doc, [UG]) == []
