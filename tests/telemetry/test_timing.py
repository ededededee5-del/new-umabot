"""Step timing (speed roadmap S0): where each step's seconds go, cut at every input."""

from __future__ import annotations

import contextlib
import json
import threading
from pathlib import Path
from typing import Any

from umabot.telemetry.timing import PHASES, StepTimer, TimedDevice, timed_actor, timed_perception


class FakeClock:
    def __init__(self) -> None:
        self.t = 0.0

    def __call__(self) -> float:
        return self.t

    def advance(self, s: float) -> None:
        self.t += s


class FakeDevice:
    last_click_t: float | None = None

    def __init__(self, clock: FakeClock) -> None:
        self.clock = clock
        self.clicks: list[str] = []

    def frame(self) -> str:
        self.clock.advance(0.02)
        return "frame"

    def click(self, p: object, label: str) -> None:
        self.clock.advance(0.01)
        self.clicks.append(label)

    def key(self, key: str, label: str) -> None:
        self.clock.advance(0.01)
        self.clicks.append(label)

    def drag(self, start: object, end: object, label: str) -> None:
        self.clock.advance(0.3)
        self.clicks.append(label)

    def is_foreground(self) -> bool:
        return True


def _timer(clock: FakeClock) -> tuple[StepTimer, list[dict[str, Any]]]:
    rows: list[dict[str, Any]] = []
    return StepTimer(rows.append, clock=clock, wall=lambda: 1_700_000_000.0), rows


def test_a_step_ends_at_each_input_with_its_phases() -> None:
    clock = FakeClock()
    timer, rows = _timer(clock)
    dev = TimedDevice(FakeDevice(clock), timer)
    sleep = timer.timed("wait", clock.advance)
    classify = timer.timed("classify", lambda f: clock.advance(0.05))

    dev.frame()  # 0.02 capture
    classify("frame")  # 0.05 classify
    sleep(0.1)  # 0.1 wait
    clock.advance(0.2)  # untimed: the policy deciding
    dev.click((0.5, 0.5), "train_speed")  # 0.01 input, ends the step

    assert len(rows) == 1
    r = rows[0]
    assert r["label"] == "train_speed"
    assert abs(r["s"] - 0.38) < 1e-9
    assert abs(r["capture"] - 0.02) < 1e-9
    assert abs(r["classify"] - 0.05) < 1e-9
    assert abs(r["wait"] - 0.1) < 1e-9
    assert abs(r["input"] - 0.01) < 1e-9
    assert abs(r["other"] - 0.2) < 1e-9
    assert set(PHASES) <= set(r)


def test_nested_calls_count_once_in_the_innermost_phase() -> None:
    clock = FakeClock()
    timer, rows = _timer(clock)
    dev = TimedDevice(FakeDevice(clock), timer)

    def guard_then_tap() -> None:
        clock.advance(0.04)  # template matching for carat icons
        dev.frame()  # 0.02, capture inside the guard
        dev.click((0.1, 0.1), "close")  # 0.01, input inside the guard; ends the step

    timer.timed("guard", guard_then_tap)()
    r = rows[0]
    assert abs(r["guard"] - 0.04) < 1e-9
    assert abs(r["capture"] - 0.02) < 1e-9
    assert abs(r["input"] - 0.01) < 1e-9
    assert abs(r["s"] - 0.07) < 1e-9
    assert abs(r["other"]) < 1e-9


def test_steps_sum_to_wall_time_across_inputs() -> None:
    clock = FakeClock()
    timer, rows = _timer(clock)
    dev = TimedDevice(FakeDevice(clock), timer)
    for label in ("a", "b", "c"):
        dev.frame()
        clock.advance(0.5)
        dev.key("escape", label)
    dev.drag((0, 0), (0, 1), "scroll")
    assert [r["label"] for r in rows] == ["a", "b", "c", "scroll"]
    assert abs(sum(r["s"] for r in rows) - clock.t) < 1e-9
    for r in rows:
        assert abs(sum(r[p] for p in (*PHASES, "other")) - r["s"]) < 1e-9


def test_the_device_passes_everything_through_unchanged() -> None:
    clock = FakeClock()
    timer, _ = _timer(clock)
    inner = FakeDevice(clock)
    dev = TimedDevice(inner, timer)
    assert dev.frame() == "frame"
    dev.click((0.5, 0.5), "x")
    assert inner.clicks == ["x"]
    inner.last_click_t = 3.0
    assert dev.last_click_t == 3.0
    assert dev.is_foreground() is True


def test_an_input_that_raises_ends_no_step() -> None:
    clock = FakeClock()
    timer, rows = _timer(clock)

    class Broken(FakeDevice):
        def click(self, p: object, label: str) -> None:
            raise OSError("window gone")

    dev = TimedDevice(Broken(clock), timer)
    with contextlib.suppress(OSError):
        dev.click((0, 0), "x")
    assert rows == []
    dev.key("escape", "y")
    assert [r["label"] for r in rows] == ["y"]


def test_other_threads_are_not_timed() -> None:
    clock = FakeClock()
    timer, rows = _timer(clock)
    dev = TimedDevice(FakeDevice(clock), timer)
    t = threading.Thread(target=dev.frame)
    t.start()
    t.join()
    dev.click((0, 0), "x")
    assert rows[0]["capture"] == 0.0  # the other thread's 0.02 s lands in "other", not this thread's phases
    assert abs(rows[0]["s"] - 0.03) < 1e-9


def test_perception_and_actor_wrappers_keep_results() -> None:
    from umabot.navigation.navigator import Perception

    clock = FakeClock()
    timer, rows = _timer(clock)
    p = Perception(
        classify=lambda f: "guess",
        identify=lambda f, g: None,
        selected=lambda f: "speed",
        turn=lambda f: 12,
        turn_state=None,
    )
    tp = timed_perception(p, timer)
    assert tp.classify("f") == "guess"
    assert tp.identify("f", "g") is None
    assert tp.selected("f") == "speed"
    assert tp.turn("f") == 12
    assert tp.turn_state is None
    assert tp.busy("f") is False

    class FakeActor:
        settle_s = 0.3

        def __init__(self, device: object) -> None:
            self.device = device

        def tap(self, p: object, label: str, carats_allowed_in: object = None) -> None:
            self.device.click(p, label)  # type: ignore[attr-defined]

        def confirm(self, p: object, label: str) -> None:
            self.device.click(p, label)  # type: ignore[attr-defined]

        def drag(self, start: object, end: object, label: str) -> None:
            self.device.drag(start, end, label)  # type: ignore[attr-defined]

        def back(self, label: str) -> None:
            self.device.key("escape", label)  # type: ignore[attr-defined]

    raw = FakeDevice(clock)
    original = FakeActor(raw)
    dev = TimedDevice(raw, timer)
    actor = timed_actor(original, dev, timer)
    assert original.device is raw  # the session's actor is left as it was
    actor.tap((0, 0), "a")
    actor.confirm((0, 0), "b")
    actor.back("c")
    assert raw.clicks == ["a", "b", "c"]
    assert [r["label"] for r in rows] == ["a", "b", "c"]
    assert actor.settle_s == 0.3


def test_jsonl_writer_appends_one_line_per_step(tmp_path: Path) -> None:
    from umabot.telemetry.timing import jsonl_writer

    write = jsonl_writer(tmp_path / "timing.jsonl")
    write({"label": "a", "s": 0.5})
    write({"label": "b", "s": 0.25})
    lines = (tmp_path / "timing.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(x)["label"] for x in lines] == ["a", "b"]


def test_the_policy_step_counts_as_decide() -> None:
    from umabot.telemetry.timing import TimedPolicy

    clock = FakeClock()
    timer, rows = _timer(clock)
    dev = TimedDevice(FakeDevice(clock), timer)

    class Pol:
        name = "career"

        def next(self, obs: object, ctx: object) -> str:
            clock.advance(0.25)
            return "do"

    pol = TimedPolicy(Pol(), timer)
    assert pol.next("obs", "ctx") == "do"
    assert pol.name == "career"
    dev.click((0, 0), "x")
    assert abs(rows[0]["decide"] - 0.25) < 1e-9
    assert abs(rows[0]["other"]) < 1e-9
