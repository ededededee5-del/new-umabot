import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import inherit_calibrate as ic  # noqa: E402


def chara(turn: int, dirt: int, mile: int = 5) -> dict:
    return {
        "kind": "response",
        "body": {
            "data": {
                "chara_info": {
                    "turn": turn,
                    "card_id": 100601,
                    "succession_trained_chara_id_1": 198,
                    "succession_trained_chara_id_2": 261,
                    "proper_ground_dirt": dirt,
                    "proper_distance_mile": mile,
                }
            }
        },
    }


def test_observed_finds_an_aptitude_up(tmp_path: Path) -> None:
    run = tmp_path / "20261122-000000-aaaa"
    run.mkdir()
    lines = [chara(1, 6), chara(30, 6), chara(31, 7), chara(32, 7)]
    (run / "packets.jsonl").write_text("".join(json.dumps(x) + "\n" for x in lines), encoding="utf-8")
    obs = ic.observed([run])
    assert len(obs) == 1
    assert obs[0].legacy_ids == (198, 261) and obs[0].card_id == 100601
    assert obs[0].ups == [(31, "dirt")]


def test_expected_procs_follow_the_model() -> None:
    from umabot.legacy.store import Legacy

    leg = Legacy("own:1", True, 1, 1, {"dirt": 3}, ({"dirt": 3}, {}))
    # three inheritances (start, 31, 55); own 3 stars 0.05, parent 3 stars 0.025; affinity 0
    assert abs(ic.expected_procs([leg], affinity=0) - 3 * (0.05 + 0.025)) < 1e-9


def test_a_career_seen_in_several_runs_counts_once(tmp_path: Path) -> None:
    for name, lines in (("20261122-000000-aaaa", [chara(1, 6), chara(30, 6)]), ("20261122-010000-bbbb", [chara(30, 6), chara(31, 7)])):
        run = tmp_path / name
        run.mkdir()
        (run / "packets.jsonl").write_text("".join(json.dumps(x) + "\n" for x in lines), encoding="utf-8")
    obs = ic.observed(sorted(tmp_path.iterdir()))
    assert len(obs) == 1 and obs[0].ups == [(31, "dirt")]
