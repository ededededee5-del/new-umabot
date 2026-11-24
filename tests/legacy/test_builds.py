from pathlib import Path

import pytest

from umabot.legacy.builds import Build, BuildFile, Target, choose, derive_sparks, targets
from umabot.legacy.order import list_position
from umabot.legacy.store import Legacy

T = "2026-01-01 00:00:0"


def leg(key: str, card: int, dirt: int = 0, n: int = 0, score: int = 0) -> Legacy:
    return Legacy(key, key.startswith("own:"), card, score, {"dirt": dirt} if dirt else {}, ({}, {}), created=f"{T}{n}")


URARA = leg("own:1", 105201, dirt=3, n=1)  # chara 1052
OWN_B = leg("own:2", 100101, dirt=2, n=2)
OWN_C = leg("own:3", 100201, dirt=0, n=3)
GUEST = leg("guest:9:1", 106801, dirt=3, n=4)
WEAK_GUEST = leg("guest:8:1", 100601, dirt=1, n=5)
LEGS = [URARA, OWN_B, OWN_C, GUEST, WEAK_GUEST]


def test_build_validates_sparks() -> None:
    for bad in (("dirt", "dirt"), ("dirt", "x"), ("dirt", "mile", "long", "end"), ()):
        with pytest.raises(ValueError):
            Build(bad)
    assert Build(("dirt", "mile")).sparks == ("dirt", "mile")


def test_derive_sparks_order() -> None:
    assert derive_sparks("pace", "mile", "dirt") == ("pace", "mile", "dirt")
    assert derive_sparks(None, "long", None) == ("long",)
    assert derive_sparks(None, None, None) == ()


def test_build_rejects_unknown_purpose_or_style() -> None:
    with pytest.raises(ValueError):
        Build(("mile",), purpose="fun")
    with pytest.raises(ValueError):
        Build(("mile",), style="fast")


def test_new_fields_round_trip(tmp_path: Path) -> None:
    f = BuildFile(tmp_path / "builds.json")
    f.put("X", Build(("pace", "mile"), purpose="sparks", style="pace", distance="mile", gif_url="https://a/b.gif"))
    b = f.get("X")
    assert b is not None
    assert (b.purpose, b.style, b.distance, b.surface, b.gif_url) == ("sparks", "pace", "mile", None, "https://a/b.gif")


def test_old_spark_only_build_loads(tmp_path: Path) -> None:
    p = tmp_path / "builds.json"
    p.write_text('{"X": {"sparks": ["dirt"], "pin_own": null, "pin_guest": null, "updated": "2026-11-22T21:00:00"}}')
    b = BuildFile(p).get("X")
    assert b is not None
    assert b.sparks == ("dirt",) and b.purpose == "rank" and b.style is None


def test_build_file_round_trip(tmp_path: Path) -> None:
    f = BuildFile(tmp_path / "builds.json")
    b = Build(("dirt",), pin_own="own:2", pin_guest=None, updated="2026-11-22T21:00:00")
    f.put("[El☆Número 1] El Condor Pasa", b)
    assert BuildFile(tmp_path / "builds.json").get("[El☆Número 1] El Condor Pasa") == b
    assert BuildFile(tmp_path / "builds.json").all() == {"[El☆Número 1] El Condor Pasa": b}


def test_build_file_broken_is_empty(tmp_path: Path) -> None:
    p = tmp_path / "builds.json"
    for text in ("{not json", '{"x": {"sparks": ["nope"]}}', "[1, 2]"):
        p.write_text(text, encoding="utf-8")
        assert BuildFile(p).all() == {} and BuildFile(p).get("x") is None


def test_build_file_clear(tmp_path: Path) -> None:
    f = BuildFile(tmp_path / "builds.json")
    f.put("A", Build(("dirt",)))
    f.put("B", Build(("late",)))
    f.clear("A")
    assert BuildFile(tmp_path / "builds.json").all() == {"B": Build(("late",))}


def test_choose_skips_trainee_chara() -> None:
    c = choose(LEGS, Build(("dirt",)), trainee_chara=1052)
    assert c.first == OWN_B and c.second == GUEST
    assert URARA not in c.ranked
    assert choose(LEGS, Build(("dirt",)), trainee_chara=9999).first == URARA


def test_choose_pins() -> None:
    c = choose(LEGS, Build(("dirt",), pin_guest="guest:8:1"), trainee_chara=9999)
    assert c.second == WEAK_GUEST
    c = choose(LEGS, Build(("dirt",), pin_own="own:77", pin_guest="guest:gone"), trainee_chara=9999)
    assert c.first == URARA and c.second == GUEST
    # a pin to an excluded legacy (the trainee's own character) falls back too
    assert choose(LEGS, Build(("dirt",), pin_own="own:1"), trainee_chara=1052).first == OWN_B


def test_choose_no_guest_with_stars_takes_second_own() -> None:
    c = choose([URARA, OWN_B, leg("guest:7:1", 100601, n=6)], Build(("dirt",)), trainee_chara=9999)
    assert c.first == URARA and c.second == OWN_B


def test_choose_too_few_raises() -> None:
    with pytest.raises(ValueError):
        choose([URARA], Build(("dirt",)), trainee_chara=1052)


def test_targets_positions_count_excluded() -> None:
    c = choose(LEGS, Build(("dirt",)), trainee_chara=1052)
    t1, t2 = targets(c, LEGS)
    assert t1 == Target(1, OWN_B, "veteran", list_position(LEGS, "own:2")) and t1.position == 2
    assert t2 == Target(2, GUEST, "guests", list_position(LEGS, "guest:9:1")) and t2.position == 1


def test_choose_two_different_characters() -> None:
    # Legacy Select marks the other slot's character "Duplicate" (laptop frame, 2026-11-22): never pick it twice
    same_as_first = leg("guest:6:1", 100101, dirt=3, n=7, score=99)  # Special Week, like OWN_B
    c = choose([OWN_B, OWN_C, same_as_first], Build(("dirt",)), trainee_chara=9999)
    assert c.first == OWN_B and c.second == OWN_C
    c = choose([OWN_B, OWN_C, same_as_first, GUEST], Build(("dirt",)), trainee_chara=9999)
    assert c.second == GUEST


def test_plan_build_bundles_targets_and_rows() -> None:
    from umabot.legacy.builds import plan_build

    p = plan_build(LEGS, Build(("dirt",)), trainee_chara=1052)
    assert p.targets == targets(choose(LEGS, Build(("dirt",)), 1052), LEGS)
    assert p.row_legacies("veteran", 0) == [None, URARA, OWN_B, OWN_C, None]  # cell 0 is Remove
    assert p.row_legacies("guests", 0) == [None, GUEST, WEAK_GUEST, None, None]


def test_build_plan_for_reads_the_files(tmp_path: Path) -> None:
    import json as _json

    from umabot.legacy.builds import build_plan_for
    from umabot.legacy.store import LegacyStore

    store = tmp_path / "legacies.local.json"
    LegacyStore(store).update([URARA, OWN_B, OWN_C])
    LegacyStore(store).update([GUEST, WEAK_GUEST])
    owned = tmp_path / "owned.json"
    owned.write_text(_json.dumps({"trainees": [{"card": "[x] El Condor Pasa", "card_id": 101401}]}), encoding="utf-8")
    builds = tmp_path / "builds.json"
    assert build_plan_for("[x] El Condor Pasa", builds, store, owned) is None  # no build: today's path
    BuildFile(builds).put("[x] El Condor Pasa", Build(("dirt",)))
    plan = build_plan_for("[x] El Condor Pasa", builds, store, owned)
    assert plan is not None and [t.legacy.key for t in plan.targets] == ["own:1", "guest:9:1"]
    with pytest.raises(ValueError):  # a build for a trainee the owned list doesn't know
        BuildFile(builds).put("[y] Nobody", Build(("dirt",)))
        build_plan_for("[y] Nobody", builds, store, owned)
