import json
from pathlib import Path

import pytest

from umabot.app.builds import BuildsPage
from umabot.legacy.store import Legacy, LegacyStore

CONDOR = "[El☆Número 1] El Condor Pasa"


@pytest.fixture
def page(tmp_path: Path):
    store = tmp_path / "legacies.local.json"
    LegacyStore(store).update([
        Legacy("own:1", True, 100101, 900, {"dirt": 3}, ({"dirt": 3}, {}), created="2026-01-01 00:00:01"),
        Legacy("own:2", True, 100201, 800, {"turf": 1}, ({}, {"dirt": 1}), created="2026-01-01 00:00:02"),
        Legacy("own:3", True, 104001, 700, {"dirt": 2}, ({}, {}), created="2026-01-01 00:00:03"),  # Condor herself
    ])
    LegacyStore(store).update([
        Legacy("guest:9:1", False, 106801, 600, {"dirt": 3}, ({"dirt": 3}, {"dirt": 3}), created="2026-02-01 00:00:00"),
    ])
    roster = tmp_path / "roster.json"
    roster.write_text(json.dumps([
        {"card_id": 100101, "name": "[Special Dreamer] Special Week", "character": "Special Week"},
        {"card_id": 100201, "name": "[Silent Innocence] Silence Suzuka", "character": "Silence Suzuka"},
        {"card_id": 106801, "name": "[x] Kitasan Black", "character": "Kitasan Black"},
    ]), encoding="utf-8")
    owned = tmp_path / "owned.json"
    owned.write_text(json.dumps({"trainees": [{"card_id": 104001, "card": CONDOR}]}), encoding="utf-8")
    return BuildsPage(store, tmp_path / "builds.json", roster, owned, now=lambda: store.stat().st_mtime + 3600)


def test_candidates_rows_and_chosen(page) -> None:
    out = page.candidates(CONDOR, ["dirt"])
    assert out["error"] is None
    keys = [r["key"] for r in out["rows"]]
    assert keys == ["guest:9:1", "own:1", "own:2"]  # Condor's own veteran (chara 1040) is left out
    chosen = {r["key"] for r in out["rows"] if r["chosen"]}
    assert chosen == {"own:1", "guest:9:1"}
    row = out["rows"][1]
    assert row["name"] == "Special Week" and row["own"] is True and row["rank_score"] == 900


def test_candidates_star_strings(page) -> None:
    rows = {r["key"]: r for r in page.candidates(CONDOR, ["dirt", "turf"])["rows"]}
    assert rows["own:1"]["stars"] == {"dirt": "3+3+0", "turf": "0+0+0"}
    assert rows["own:2"]["stars"] == {"dirt": "0+0+1", "turf": "1+0+0"}


def test_unknown_card_name(page, tmp_path: Path) -> None:
    LegacyStore(tmp_path / "legacies.local.json").update(
        [Legacy("guest:5:1", False, 199901, 1, {"dirt": 1}, ({}, {}), created="2026-03-01 00:00:00")])
    rows = {r["key"]: r for r in page.candidates(CONDOR, ["dirt"])["rows"]}
    assert rows["guest:5:1"]["name"] == "card 199901"


def test_save_and_clear_build(page) -> None:
    assert page.save(CONDOR, ["dirt", "mile"], "own:2", None) == {"ok": True}
    got = page.page(CONDOR)
    assert got["build"]["sparks"] == ["dirt", "mile"] and got["build"]["pin_own"] == "own:2"
    assert {r["key"] for r in got["rows"] if r["chosen"]} == {"own:2", "guest:9:1"}
    assert page.clear(CONDOR) == {"ok": True}
    assert page.page(CONDOR)["build"] is None and page.page(CONDOR)["rows"] == []


def test_save_rejects_bad_sparks(page) -> None:
    out = page.save(CONDOR, ["dirt", "dirt"], None, None)
    assert out["ok"] is False and "spark" in out["error"]
    assert page.save("not a trainee", ["dirt"], None, None)["ok"] is False


def test_empty_store_error(tmp_path: Path, page) -> None:
    empty = BuildsPage(tmp_path / "none.json", tmp_path / "b.json", tmp_path / "r.json", tmp_path / "o.json")
    out = empty.candidates(CONDOR, ["dirt"])
    assert out["rows"] == [] and out["error"]


def test_hide_names(page) -> None:
    rows = page.candidates(CONDOR, ["dirt"], hide=True)["rows"]
    assert {r["name"] for r in rows} == {"Legacy hidden"}


def test_store_age_hours(page) -> None:
    assert page.page(CONDOR)["store_age_h"] == pytest.approx(1.0)
    assert page.page(CONDOR)["sparks"][:2] == ["turf", "dirt"]
