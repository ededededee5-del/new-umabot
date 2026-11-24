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
    owned.write_text(json.dumps({"trainees": [{"card_id": 104001, "card": CONDOR, "style": "Pace",
                                               "distance": "Mile", "surface": "Dirt"}]}), encoding="utf-8")
    decks = tmp_path / "decks.json"
    decks.write_text(json.dumps({"decks": {CONDOR: "Speed"},
                                 "presets": {"Speed": {"cards": [30001, 30002], "friend": 30003}}}), encoding="utf-8")
    names = tmp_path / "supports.json"
    names.write_text(json.dumps({"cards": [{"card_id": 30001, "card": "[A] One"}, {"card_id": 30002, "card": "[B] Two"},
                                           {"card_id": 30003, "card": "[C] Three"}]}), encoding="utf-8")
    return BuildsPage(store, tmp_path / "builds.json", roster, owned, now=lambda: store.stat().st_mtime + 3600,
                      pictures=FakePictures(), supports=FakeSupports(), gifs=FakeGifs(), decks=decks,
                      support_names=names)


class FakePictures:
    def url_for(self, card_id):
        return f"user/pictures/{card_id}.png"


class FakeSupports:
    def url_for(self, support_id):
        return f"user/supports/s{support_id}.png"


class FakeGifs:
    ok = True

    def url_for(self, url):
        return "user/gifs/x.gif"

    def ensure(self, url):
        return self.ok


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
    assert page.save(CONDOR, "rank", None, "mile", "dirt", None, "own:2", None)["ok"] is True
    got = page.page(CONDOR)
    assert got["build"]["sparks"] == ["mile", "dirt"] and got["build"]["pin_own"] == "own:2"
    assert {r["key"] for r in got["rows"] if r["chosen"]} == {"own:2", "guest:9:1"}
    assert page.clear(CONDOR) == {"ok": True}
    assert page.page(CONDOR)["build"] is None and page.page(CONDOR)["rows"] == []


def test_save_rejects_bad_sparks(page) -> None:
    out = page.save(CONDOR, "bogus", None, None, "dirt", None, None, None)
    assert out["ok"] is False and "purpose" in out["error"]
    assert page.save("not a trainee", "rank", None, None, "dirt", None, None, None)["ok"] is False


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


def test_page_prefills_from_owned_trainee(page) -> None:
    got = page.page(CONDOR)
    assert got["build"] is None
    assert got["choice"] == {"purpose": "rank", "style": "pace", "distance": "mile", "surface": "dirt",
                             "gif_url": None, "prefilled": True}


def test_save_derives_sparks(page) -> None:
    assert page.save(CONDOR, "rank", "pace", "mile", None, None, None, None)["ok"] is True
    assert page.builds.get(CONDOR).sparks == ("pace", "mile")


def test_save_needs_one_of_style_distance_surface(page) -> None:
    out = page.save(CONDOR, "rank", None, None, None, None, None, None)
    assert out["ok"] is False and out["error"]
    assert page.builds.get(CONDOR) is None


def test_sparks_build_not_playable_but_picks(page) -> None:
    page.save(CONDOR, "sparks", None, None, "dirt", None, None, None)
    got = page.page(CONDOR)
    assert got["playable"] is False and got["choice"]["purpose"] == "sparks"
    assert got["rows"] and any(r["chosen"] for r in got["rows"])


def test_page_shows_old_build(page) -> None:
    from umabot.legacy.builds import Build

    page.builds.put(CONDOR, Build(("dirt", "late")))
    got = page.page(CONDOR)
    assert got["choice"]["style"] == "late" and got["choice"]["distance"] is None  # sparks map into their slots
    assert got["choice"]["surface"] == "dirt"
    assert got["build"]["sparks"] == ["dirt", "late"] and got["playable"] is True
    assert got["choice"].get("prefilled") is not True


def test_page_without_preset(page, tmp_path: Path) -> None:
    owned = tmp_path / "owned.json"
    owned.write_text(json.dumps({"trainees": [{"card_id": 104001, "card": CONDOR},
                                              {"card_id": 100302, "card": "[T] Teio"}]}), encoding="utf-8")
    assert page.page("[T] Teio")["preset"] is None
    got = page.page(CONDOR)
    assert [c["id"] for c in got["preset"]["cards"]] == [30001, 30002]
    assert got["preset"]["name"] == "Speed" and got["preset"]["friend"]["name"] == "[C] Three"
    assert got["preset"]["cards"][0]["picture"] == "user/supports/s30001.png"
    assert got["photo"] == "user/pictures/104001.png"


def test_page_hides_pictures(page) -> None:
    page.save(CONDOR, "rank", "pace", None, None, "https://x.test/a.gif", None, None)
    shown = page.page(CONDOR)
    assert shown["gif"] == "user/gifs/x.gif"
    got = page.page(CONDOR, hide=True)
    assert got["photo"] is None and got["gif"] is None and got["choice"]["gif_url"] is None
    assert all(c["picture"] is None for c in got["preset"]["cards"]) and got["preset"]["friend"]["picture"] is None


def test_save_with_bad_gif_keeps_build(page) -> None:
    out = page.save(CONDOR, "rank", "pace", None, None, "http://x", None, None)
    assert out["ok"] is True and out["gif_error"]
    assert page.builds.get(CONDOR).gif_url is None
    ok = page.save(CONDOR, "rank", "pace", None, None, "https://x.test/a.gif", None, None)
    assert ok["gif_error"] is None and page.builds.get(CONDOR).gif_url == "https://x.test/a.gif"


def test_save_without_gif_keeps_stored_link(page) -> None:
    page.save(CONDOR, "rank", "pace", None, None, "https://x.test/a.gif", None, None)
    assert page.save(CONDOR, "rank", "pace", None, None, None, None, None)["ok"] is True
    assert page.builds.get(CONDOR).gif_url == "https://x.test/a.gif"


def test_save_empty_gif_clears_link(page) -> None:
    page.save(CONDOR, "rank", "pace", None, None, "https://x.test/a.gif", None, None)
    assert page.save(CONDOR, "rank", "pace", None, None, "", None, None)["ok"] is True
    assert page.builds.get(CONDOR).gif_url is None


def test_save_rejects_wrong_style_or_distance(page) -> None:
    for kw in ({"style": "mile"}, {"distance": "fast"}):
        args = {"style": None, "distance": None, "surface": None, **kw}
        out = page.save(CONDOR, "rank", args["style"], args["distance"], args["surface"], None, None, None)
        assert out["ok"] is False and out["error"]
        assert page.builds.get(CONDOR) is None


def test_old_spark_only_build_fills_slots(page) -> None:
    from umabot.legacy.builds import Build

    page.builds.put(CONDOR, Build(("dirt",)))
    got = page.page(CONDOR)
    assert got["choice"]["surface"] == "dirt" and got["choice"]["style"] is None
    assert got.get("legacy_sparks") is None


def test_old_build_two_of_one_kind_keeps_both_visible(page) -> None:
    from umabot.legacy.builds import Build

    page.builds.put(CONDOR, Build(("mile", "long")))
    got = page.page(CONDOR)
    assert got["choice"]["distance"] == "mile"
    assert got["legacy_sparks"] == ["mile", "long"]


def test_save_refuses_gif_that_cannot_be_fetched(page) -> None:
    page.save(CONDOR, "rank", "pace", None, None, "https://x.test/a.gif", None, None)
    page.gifs.ok = False
    out = page.save(CONDOR, "rank", "pace", None, None, "https://x.test/b.gif", None, None)
    assert out["ok"] is True and "10 MB" in out["gif_error"]
    assert page.builds.get(CONDOR).gif_url == "https://x.test/a.gif"


def test_hide_blanks_support_and_preset_names(page) -> None:
    got = page.page(CONDOR, hide=True)
    names = [c["name"] for c in got["preset"]["cards"]] + [got["preset"]["friend"]["name"], got["preset"]["name"]]
    assert not any(n in ("[A] One", "[B] Two", "[C] Three", "Speed") for n in names)


def test_friend_name_from_preset(page, tmp_path: Path) -> None:
    d = json.loads(page.decks.read_text(encoding="utf-8"))
    d["presets"]["Speed"]["friend"] = 30052
    d["presets"]["Speed"]["friend_name"] = "[Light] Hello"
    page.decks.write_text(json.dumps(d), encoding="utf-8")
    assert page.page(CONDOR)["preset"]["friend"]["name"] == "[Light] Hello"
