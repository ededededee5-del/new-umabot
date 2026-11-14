"""Oracle perception for replays (plan M3 Task 9): the verified labels stand in for perception, the way the real
classifier would report them; a cache for real-perception replays; and dev-only frame loading (golden held out)."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from tests.device import replay_script as rs
from tests.device.replay_script import game, settle
from umabot.core.geometry import Rect, Viewport
from umabot.core.state import TurnState
from umabot.device.port import Frame
from umabot.device.replay import FrameLabel, ReplayGame
from umabot.navigation.navigator import Perception
from umabot.navigation.oracle import CachedPerception, dev_images, labels_from_dataset, oracle_perception
from umabot.perception.classify.screens import Screen, ScreenGuess
from umabot.perception.dataset import Dataset, FieldValue
from umabot.perception.readers.base import Unsure

S = Screen
VP = Viewport(client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080))


def test_oracle_maps_transition_to_unknown() -> None:
    g = game(start="load2")
    p = oracle_perception(g, rs.registry(rs._tmp()))
    g.clock.sleep(8.05)  # load2 moves on: turn1's lead-in (a transition frame) shows first
    f = g.frame()
    assert g.label_of(f.image).screen is S.TRANSITION
    assert p.classify(f) == ScreenGuess(S.UNKNOWN, 0.0)
    settle(g)
    assert p.classify(g.frame()) == ScreenGuess(S.CAREER_TURN, 1.0)


def test_oracle_unknown_is_unknown_with_no_confidence() -> None:
    g = game(start="odd")
    settle(g)
    assert oracle_perception(g, rs.registry(rs._tmp())).classify(g.frame()) == ScreenGuess(S.UNKNOWN, 0.0)


def test_oracle_reads_turn_facility_and_dialog_from_the_labels() -> None:
    reg = rs.registry(rs._tmp())
    g = game(start="turn1")
    p = oracle_perception(g, reg)
    settle(g)
    f = g.frame()
    assert p.turn(f) == 10 and p.identify(f, p.classify(f)) is None
    with pytest.raises(Unsure):
        p.selected(f)
    g = game(start="train1")
    p = oracle_perception(g, reg)
    settle(g)
    f = g.frame()
    assert p.selected(f) == "power"
    with pytest.raises(Unsure):
        p.turn(f)
    g = game(start="rest")
    p = oracle_perception(g, reg)
    settle(g)
    f = g.frame()
    guess = p.classify(f)
    assert guess == ScreenGuess(S.DIALOG, 1.0)
    spec = p.identify(f, guess)
    assert spec is not None and spec.id == "rest_confirm"


def test_oracle_names_no_dialog_the_registry_lacks() -> None:
    bs = rs.beats()
    labels = rs.labels()
    rest = bs[rs.IDX["rest"]]
    for fid in rest.frames:
        labels[fid] = FrameLabel(S.DIALOG, "mystery_dialog")
    reg = rs.registry(rs._tmp())
    g = ReplayGame(bs[rs.IDX["rest"] :], rs.image, labels, rs.graph(rs._tmp()), reg, rs.LIB, rs.SimClock())
    p = oracle_perception(g, reg)
    f = g.frame()
    assert p.classify(f) == ScreenGuess(S.DIALOG, 1.0) and p.identify(f, p.classify(f)) is None


def test_oracle_hands_on_a_turn_state_reader_when_given_one() -> None:
    """M4 shadow/replay runs: the policy needs the whole TurnState, which the labels can't give."""
    from tests.policy.states import turn_state

    g = game(start="turn1")
    reg = rs.registry(rs._tmp())
    assert oracle_perception(g, reg).turn_state is None
    p = oracle_perception(g, reg, turn_state=lambda f: turn_state(turn=10))
    settle(g)
    assert p.turn_state is not None and p.turn_state(g.frame()).turn == 10
    calls: list[int] = []

    def reader(f: Frame) -> TurnState:
        calls.append(1)
        return turn_state(turn=10)

    cached = CachedPerception(oracle_perception(g, reg, turn_state=reader))
    assert cached.turn_state is not None
    cached.turn_state(g.frame())
    cached.turn_state(g.frame())
    assert len(calls) == 1
    assert CachedPerception(oracle_perception(g, reg)).turn_state is None


# --- labels from the dataset -----------------------------------------------------------------------------------------


def _img(seed: int) -> np.ndarray:
    return np.random.default_rng(seed).integers(0, 255, (36, 64, 3), dtype=np.uint8)


def _record(ds: Dataset, labels: list[tuple[str, dict[str, FieldValue]] | None], session: str = "dev-a") -> list[str]:
    ids = []
    for i, lab in enumerate(labels):
        rec = ds.add(_img(i), session=session, split="dev", t=100.0 + i)
        assert rec is not None
        if lab is not None:
            ds.label(rec.id, screen=lab[0], fields=lab[1])
        ids.append(rec.id)
    return ids


def test_labels_from_dataset(tmp_path: Path) -> None:
    ds = Dataset(tmp_path)
    ids = _record(
        ds,
        [
            ("career_turn", {"turn": 30}),
            ("transition", {}),
            ("dialog", {"dialog": "rest_confirm"}),
            ("training_preview", {"facility": "wit", "turn": 31}),
            None,  # never labelled
        ],
    )
    ds.label(ids[0], screen="career_turn", verified=False)  # a label someone took back
    out = labels_from_dataset(ds, "dev-a")
    assert out == {
        ids[1]: FrameLabel(S.TRANSITION),
        ids[2]: FrameLabel(S.DIALOG, "rest_confirm"),
        ids[3]: FrameLabel(S.TRAINING_PREVIEW, None, 31, "wit"),
    }


def test_labels_from_dataset_refuses_an_unknown_screen(tmp_path: Path) -> None:
    ds = Dataset(tmp_path)
    _record(ds, [("not_a_screen", {})])
    with pytest.raises(ValueError, match="not_a_screen"):
        labels_from_dataset(ds, "dev-a")


# --- dev frames only -------------------------------------------------------------------------------------------------


def _dataset(tmp_path: Path) -> tuple[list[str], list[str]]:
    ds = Dataset(tmp_path)
    dev = [r.id for r in (ds.add(_img(i), "dev-a", "dev", float(i)) for i in range(3)) if r is not None]
    gold = [r.id for r in (ds.add(_img(10 + i), "golden-f", "golden", float(i)) for i in range(2)) if r is not None]
    return dev, gold


def test_dev_images_loads_and_caches(tmp_path: Path) -> None:
    dev, _ = _dataset(tmp_path)
    load = dev_images(tmp_path, ["dev-a"])
    a = load(dev[0])
    assert np.array_equal(a, _img(0)) and load(dev[0]) is a
    with pytest.raises(KeyError):
        load("000000000000")


def test_dev_images_never_reads_a_golden_session(tmp_path: Path) -> None:
    _, gold = _dataset(tmp_path)
    with pytest.raises(ValueError, match="golden-f"):
        dev_images(tmp_path, ["golden-f"])
    load = dev_images(tmp_path, ["dev-a"])
    with pytest.raises(KeyError):
        load(gold[0])  # a golden frame id is unknown to a dev loader


def test_dev_images_cache_has_a_ceiling(tmp_path: Path) -> None:
    dev, _ = _dataset(tmp_path)
    one = _img(0).nbytes / 2**20
    load = dev_images(tmp_path, ["dev-a"], max_mb=one * 2.5)
    a = load(dev[0])
    load(dev[1])
    load(dev[2])  # three frames don't fit: the oldest goes
    assert load(dev[2]) is load(dev[2]) and load(dev[0]) is not a


def test_dev_images_reads_sessions_json(tmp_path: Path) -> None:
    (tmp_path / "sessions.json").write_text(json.dumps({"dev-a": "dev"}), encoding="utf-8")
    with pytest.raises(ValueError, match="dev-z"):
        dev_images(tmp_path, ["dev-z"])


# --- cached perception -----------------------------------------------------------------------------------------------


class Counting:
    def __init__(self) -> None:
        self.calls: dict[str, int] = {"classify": 0, "identify": 0, "selected": 0, "turn": 0}

    def perception(self) -> Perception:
        def classify(f: Frame) -> ScreenGuess:
            self.calls["classify"] += 1
            return ScreenGuess(S.CAREER_TURN, 0.9)

        def identify(f: Frame, g: ScreenGuess) -> None:
            self.calls["identify"] += 1
            return None

        def selected(f: Frame) -> str:
            self.calls["selected"] += 1
            raise Unsure("selected", "no facility")

        def turn(f: Frame) -> int:
            self.calls["turn"] += 1
            return int(f.image[0, 0, 0])

        return Perception(classify=classify, identify=identify, selected=selected, turn=turn)


def frame(level: int) -> Frame:
    return Frame(np.full((36, 64, 3), level, np.uint8), 0.0, VP)


def test_cached_perception_calls_inner_once() -> None:
    c = Counting()
    p = CachedPerception(c.perception())
    f = frame(7)
    copy = Frame(f.image.copy(), 1.0, VP)  # the same pixels in another array: cached by pixel id
    assert p.classify(f) == p.classify(copy) == ScreenGuess(S.CAREER_TURN, 0.9)
    assert p.turn(f) == p.turn(copy) == 7
    g = p.classify(f)
    assert p.identify(f, g) is None and p.identify(copy, g) is None
    for _ in range(2):
        with pytest.raises(Unsure):
            p.selected(f)
    assert c.calls == {"classify": 1, "identify": 1, "selected": 1, "turn": 1}
    p.classify(frame(8))
    assert c.calls["classify"] == 2


def test_cached_identify_depends_on_the_guess() -> None:
    c = Counting()
    p = CachedPerception(c.perception())
    f = frame(3)
    p.identify(f, ScreenGuess(S.DIALOG, 1.0))
    p.identify(f, ScreenGuess(S.POPUP, 1.0))
    assert c.calls["identify"] == 2


def test_cached_perception_has_a_size() -> None:
    c = Counting()
    p = CachedPerception(c.perception(), size=2)
    for level in (1, 2, 3, 1):
        p.classify(frame(level))
    assert c.calls["classify"] == 4  # level 1 was pushed out by 2 and 3
