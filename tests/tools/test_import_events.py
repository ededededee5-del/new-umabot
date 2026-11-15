"""tools/import_events.py: the old UmaBot's events database, trimmed to what the event chooser reads."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))

from import_events import trim  # noqa: E402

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
