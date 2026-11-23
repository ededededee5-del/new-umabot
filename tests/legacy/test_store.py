import json
from pathlib import Path

from umabot.legacy.store import Legacy, LegacyStore, legacies_from_record

FX = Path(__file__).resolve().parents[1] / "fixtures" / "packets"


def rec(name: str) -> dict:
    return json.loads((FX / name).read_text(encoding="utf-8"))


def test_login_record_gives_92_own_legacies() -> None:
    legs = legacies_from_record(rec("login_trained_chara.json"))
    assert len(legs) == 92 and all(leg.own and leg.key.startswith("own:") for leg in legs)
    assert any(leg.pinks.get("dirt") == 2 for leg in legs)  # the Haru Urara veteran with Dirt 2 stars
    assert all(len(leg.parents) == 2 for leg in legs)


def test_guest_record_gives_seven_guests() -> None:
    legs = legacies_from_record(rec("guest_legacies.json"))
    assert len(legs) == 7 and all(not leg.own and leg.key.startswith("guest:") for leg in legs)
    assert all(len(leg.parents) == 2 and leg.key.count(":") == 2 for leg in legs)


def test_store_round_trips(tmp_path: Path) -> None:
    path = tmp_path / "legacies.local.json"
    store = LegacyStore(path)
    store.update(legacies_from_record(rec("login_trained_chara.json")))
    store.update(legacies_from_record(rec("guest_legacies.json")))
    again = LegacyStore(path).all()
    assert again == store.all() and len(again) == 99
    assert all(isinstance(leg, Legacy) for leg in again)


def test_a_new_own_list_replaces_the_old_and_keeps_the_guests(tmp_path: Path) -> None:
    store = LegacyStore(tmp_path / "s.json")
    store.update(legacies_from_record(rec("login_trained_chara.json")))
    store.update(legacies_from_record(rec("guest_legacies.json")))
    one = legacies_from_record(rec("login_trained_chara.json"))[:1]
    store.update(one)
    assert [leg for leg in store.all() if leg.own] == one and sum(not leg.own for leg in store.all()) == 7


def test_a_bad_record_keeps_the_store(tmp_path: Path) -> None:
    store = LegacyStore(tmp_path / "s.json")
    store.update(legacies_from_record(rec("guest_legacies.json")))
    for bad in (
        {"kind": "response", "body": None},
        {"kind": "response", "body": {"data": {"trained_chara": [1, "x"]}}},
        {},
    ):
        store.update(legacies_from_record(bad))
    assert len(store.all()) == 7


def test_the_packet_hook_feeds_the_store_and_the_old_callback(tmp_path: Path) -> None:
    from umabot.cli.main import _with_legacy_store

    seen: list[dict] = []
    hook = _with_legacy_store(seen.append, tmp_path / "s.json", lambda s: None)
    hook(rec("guest_legacies.json"))
    hook({"kind": "response", "body": {"data": {"chara_info": {}}}})
    assert len(seen) == 2 and len(LegacyStore(tmp_path / "s.json").all()) == 7


def test_a_schema_off_store_file_loads_empty(tmp_path: Path) -> None:
    """Final review: a store file of the wrong shape must not stop the bot (only OSError/ValueError were caught)."""
    path = tmp_path / "s.json"
    for text in ("[1, 2]", '{"legacies": [{"key": "own:1"}]}', '{"legacies": 5}'):
        path.write_text(text, encoding="utf-8")
        assert LegacyStore(path).all() == []


def test_the_store_writes_whole_files(tmp_path: Path) -> None:
    """The write goes to a temporary file and replaces the store, so a kill mid-write leaves the old file."""
    path = tmp_path / "s.json"
    store = LegacyStore(path)
    store.update(legacies_from_record(rec("guest_legacies.json")))
    assert not list(tmp_path.glob("*.tmp")) and len(LegacyStore(path).all()) == 7


def test_the_packet_hook_survives_a_broken_store_file(tmp_path: Path) -> None:
    from umabot.cli.main import _with_legacy_store

    path = tmp_path / "s.json"
    path.write_text('{"legacies": [{"key": 1}]}', encoding="utf-8")
    hook = _with_legacy_store(None, path, lambda s: None)
    hook(rec("guest_legacies.json"))
    assert len(LegacyStore(path).all()) == 7


def test_record_keeps_created_and_blue() -> None:
    r = rec("login_trained_chara.json")
    for x in r["body"]["data"]["trained_chara"]:  # the fixture is trimmed of create_time; live records carry it
        if x["trained_chara_id"] == 2:
            x["create_time"] = "2026-03-13 03:01:20"
    leg = next(leg for leg in legacies_from_record(r) if leg.key == "own:2")
    assert leg.created == "2026-03-13 03:01:20"
    assert leg.blue == ("stamina", 1)
    assert leg.chara_id == 1007


def test_old_store_file_loads(tmp_path: Path) -> None:
    path = tmp_path / "old.json"
    path.write_text(json.dumps({"legacies": [
        {"key": "own:1", "own": True, "card_id": 100901, "rank_score": 5, "pinks": {"pace": 1},
         "parents": [{}, {}]}]}), encoding="utf-8")
    (leg,) = LegacyStore(path).all()
    assert leg.created == "" and leg.blue is None and leg.pinks == {"pace": 1}


def test_store_round_trips_created_and_blue(tmp_path: Path) -> None:
    path = tmp_path / "s.json"
    leg = Legacy("own:9", True, 100101, 1, {"dirt": 3}, ({}, {}), created="2026-01-01 00:00:00",
                 blue=("speed", 2))
    LegacyStore(path).update([leg])
    assert LegacyStore(path).all() == [leg]
