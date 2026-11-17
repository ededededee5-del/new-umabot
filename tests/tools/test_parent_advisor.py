"""tools/parent_advisor.py: legacy picks from uma.moe search results, offline (fixtures and a pre-filled cache)."""

from __future__ import annotations

import hashlib
import json
import sys
import urllib.parse
import urllib.request
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))

import parent_advisor as pa  # noqa: E402

FIXTURE = Path(__file__).parent / "fixtures" / "parent_advisor" / "search_stamina.json"
ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def aff() -> pa.Affinity:
    return pa.Affinity.load()


@pytest.fixture(scope="module")
def owned_needs() -> dict[str, pa.Need]:
    owned = json.loads((ROOT / "data" / "owned_trainees.json").read_text(encoding="utf-8"))["trainees"]
    races = json.loads((ROOT / "data" / "races.json").read_text(encoding="utf-8"))["races"]
    return {n.card: n for n in pa.needs(owned, races)}


def response() -> dict[str, Any]:
    return dict(json.loads(FIXTURE.read_text(encoding="utf-8")))


def test_spark_codes_follow_uma_moe() -> None:
    assert pa.codes(pa.BLUE["speed"], 7) == ["107", "108", "109"]
    assert pa.spark(3402) == (pa.PINK["Long"], 2)
    assert pa.spark(209) == (pa.BLUE["stamina"], 9)
    assert pa.chara_of(100302) == 1003 and pa.chara_of(1003) == 1003


def test_affinity_from_gametora_tables(aff: pa.Affinity) -> None:
    assert aff.among(1011, 1014) == 38  # Grass Wonder, El Condor Pasa: GameTora's compatibility tool shows 38
    assert aff.among(1003, 1003) == 0  # a character repeated scores nothing
    assert aff.among(1003, 1017, 1030) <= min(aff.among(1003, 1017), aff.among(1003, 1030))
    tiny = pa.Affinity(((3, frozenset({1, 2, 3})), (2, frozenset({1, 2})), (5, frozenset({2, 4}))))
    assert tiny.among(1, 2) == 5 and tiny.among(1, 2, 3) == 3
    assert tiny.legacy(1, 2, (3, 4), race_bonus=2) == 5 + 3 + 0 + 2


def test_affinity_file_names_its_source() -> None:
    data = json.loads((ROOT / "data" / "affinity.json").read_text(encoding="utf-8"))
    assert "GameTora" in data["source"] and len(data["relations"]) > 500
    assert all(len(m) >= 2 and p > 0 for p, m in data["relations"])


def test_build_affinity_keeps_shared_relations_only() -> None:
    rel = [{"relation_type": 1, "relation_point": 2}, {"relation_type": 2, "relation_point": 1}]
    mem = [{"relation_type": 1, "chara_id": 1001}, {"relation_type": 1, "chara_id": 1002},
           {"relation_type": 2, "chara_id": 1001}]
    assert pa.build_affinity(rel, mem, "test")["relations"] == [(2, [1001, 1002])]


def test_needs_group_by_plan_distance(owned_needs: dict[str, pa.Need]) -> None:
    kita = owned_needs["[Gilded Shrine to Glory] Kitasan Black"]
    teio = owned_needs["[Beyond the Horizon] Tokai Teio"]
    assert (kita.group, kita.blue) == ("Long", ("stamina", "speed"))
    assert teio.group == "Medium" and teio.blue[0] == "speed"
    assert "Long" in teio.pink  # Long B, and Kikuka Sho (3000 m) and Tenno Sho (Spring) are career goals
    assert {n.group for n in owned_needs.values()} == set(pa.GROUPS)


def test_goal_race_and_distance_class() -> None:
    assert pa.goal_race("Classic Late Oct: Kikuka Sho (top 3)") == "Kikuka Sho"
    assert pa.goal_race("Classic Late May: Tokyo Yushun (Japanese Derby) (top 5)") == "Tokyo Yushun (Japanese Derby)"
    assert [pa.distance_class(m) for m in (1200, 1400, 1600, 1800, 2000, 2400, 2500, 3200)] == [
        "Sprint", "Sprint", "Mile", "Mile", "Medium", "Medium", "Long", "Long"]  # fmt: skip


def test_legacy_parses_a_search_record() -> None:
    items = response()["items"]
    assert isinstance(items, list)
    legs = [pa.Legacy.from_record(r) for r in items]
    assert legs[3] is None  # a support-card-only record
    first = legs[0]
    assert first is not None
    assert (first.parent, first.grand) == (1045, (1017, 1030))  # card ids -> characters
    assert first.stars[pa.BLUE["stamina"]] == 9 and first.stars[pa.PINK["Long"]] == 2
    assert first.race_bonus == 2  # main shares one G1 with each grandparent
    assert "Stamina 9★" in first.sparks()


def test_affinity_scales_the_score(aff: pa.Affinity, owned_needs: dict[str, pa.Need]) -> None:
    rice = owned_needs["[Rosy Dreams] Rice Shower"]
    legs = [leg for r in response()["items"] if (leg := pa.Legacy.from_record(r))]
    picks = {p.legacy.trainer_name: p for p in (pa.score(rice, leg, aff) for leg in legs)}
    for p in picks.values():
        assert p.score == round(p.raw * (1 + p.affinity / 100), 2)
    # Same 9 Stamina stars; the Super Creek line (affinity with Rice Shower) beats the higher-ranked low-affinity one.
    assert picks["StaminaNine"].affinity > picks["LowAffinity"].affinity
    assert picks["StaminaNine"].score > picks["LowAffinity"].score


def test_a_trainee_never_inherits_from_herself(aff: pa.Affinity, owned_needs: dict[str, pa.Need]) -> None:
    creek = owned_needs["[Murmuring Stream] Super Creek"]
    own = pa.Legacy("1", "x", 0, creek.chara, (), 1, {pa.BLUE["stamina"]: 9}, 0)
    assert pa.score(creek, own, aff).score == 0
    assert pa.rank(creek, [own], aff, 3) == []


def test_follow_cover_picks_fewest_trainers() -> None:
    def pick(acc: str) -> pa.Pick:
        return pa.Pick(pa.Legacy(acc, acc, 0, 1, (), 1, {}, 0), 0, 1.0, 1.0)

    per = {"a": [pick("x"), pick("y")], "b": [pick("y")], "c": [pick("z"), pick("y")], "d": []}
    assert pa.follow_cover(per) == ["y"]


def test_group_queries_cover_blue_and_missing_pink(owned_needs: dict[str, pa.Need]) -> None:
    medium = [n for n in owned_needs.values() if n.group == "Medium"]
    qs = pa.group_queries(medium)
    assert {q["blue_sparks"] for q in qs} >= {"107,108,109", "207,208,209"}
    assert any(q.get("pink_sparks", "").startswith("3404") for q in qs)  # Long 4-9 stars
    assert all(q["search_type"] == "inheritance" and q["max_follower_num"] == "999" for q in qs)


class FakeClient:
    def __init__(self) -> None:
        self.calls: list[dict[str, str]] = []

    def search(self, params: Mapping[str, str]) -> dict[str, Any]:
        self.calls.append(dict(params))
        return response()


def test_advise_end_to_end(aff: pa.Affinity, owned_needs: dict[str, pa.Need]) -> None:
    client = FakeClient()
    out = pa.advise(client, aff, list(owned_needs.values()), top=2)
    assert set(out) == set(pa.GROUPS)
    long = out["Long"]
    assert long["pool_size"] == 3
    assert all(len(p) <= 2 for p in long["picks"].values())
    assert set(long["follow"]) <= {"100000000001", "100000000002", "100000000003"}
    assert long["picks"]["[Rosy Dreams] Rice Shower"][0]["trainer_id"] == "100000000001"


def test_client_reads_the_cache_and_never_fetches_offline(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    def no_network(*_a: object, **_k: object) -> None:
        raise AssertionError("network used")

    monkeypatch.setattr(urllib.request, "urlopen", no_network)
    client = pa.Client(tmp_path, offline=True)
    params = pa.group_queries([pa.Need("c", 1, 1, "Long", ("stamina", "speed"), ())])[0]
    with pytest.raises(LookupError):
        client.search(params)
    # Fill the cache the way a live fetch writes it, then read it back offline.
    query = urllib.parse.urlencode(sorted(params.items()))
    name = f"search-{hashlib.sha256(query.encode()).hexdigest()[:16]}.json"
    (tmp_path / name).write_text(json.dumps({"query": query, "response": response()}), encoding="utf-8")
    assert client.search(params)["total"] == "4"


def test_client_fetch_has_a_timeout_sends_only_the_query_and_caches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sent: list[tuple[urllib.request.Request, object]] = []

    class Resp:
        def __enter__(self) -> Resp:
            return self

        def __exit__(self, *_a: object) -> None:
            return None

        def read(self) -> bytes:
            return json.dumps(response()).encode("utf-8")

    def fake_urlopen(req: urllib.request.Request, timeout: object = None) -> Resp:
        sent.append((req, timeout))
        return Resp()

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    monkeypatch.setenv("UMA_MOE_API_KEY", "uma_k_test")
    client = pa.Client(tmp_path)
    params = pa.group_queries([pa.Need("c", 1, 1, "Long", ("stamina", "speed"), ())])[0]
    assert client.search(params)["total"] == "4"
    assert client.search(params)["total"] == "4"  # second call served from the cache
    assert len(sent) == 1
    req, timeout = sent[0]
    assert isinstance(timeout, (int, float)) and 0 < timeout <= 60
    url = urllib.parse.urlsplit(req.full_url)
    assert f"{url.scheme}://{url.netloc}{url.path}" == pa.SEARCH_URL
    assert dict(urllib.parse.parse_qsl(url.query)) == params  # nothing but the spark query goes out
    headers = {k.lower(): v for k, v in req.header_items()}
    assert set(headers) == {"user-agent", "accept", "x-api-key"}
    assert "umabot" not in headers["user-agent"].lower()
    cached = list(tmp_path.glob("search-*.json"))
    assert len(cached) == 1 and "uma_k_test" not in cached[0].read_text(encoding="utf-8")  # the key is never cached
