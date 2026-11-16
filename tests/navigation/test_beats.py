"""Recorded sessions as beats, and how the screen graph and dialog registry explain them (plan M3, Task 6).

Fast tests: tmp datasets and a small graph and registry built here; the recorded dev sessions are scored in
tests/navigation/test_graph_catalogue.py (marked `replay`)."""

import json
from pathlib import Path

import numpy as np
import pytest

from umabot.navigation.beats import (
    Beat,
    Gap,
    beats_from_session,
    explain,
    graph_gaps,
    read_dev_sessions,
    unknown_runs,
)
from umabot.navigation.dialogs import DialogRegistry, DialogSpec
from umabot.navigation.graph import Edge, ScreenGraph, Tap, Wait
from umabot.perception.classify.screens import Screen
from umabot.perception.dataset import Dataset, FieldValue

S = Screen


def img(seed: int) -> np.ndarray:
    return np.random.default_rng(seed).integers(0, 255, (36, 64, 3), dtype=np.uint8)


def record(
    ds: Dataset,
    labels: list[str | tuple[str, dict[str, FieldValue]]],
    session: str = "dev-a",
    split: str = "dev",
    t0: float = 100.0,
    seed: int = 0,
) -> list[str]:
    """Add one frame per label, 1 s apart, and label it (screen, or (screen, fields)); returns the frame ids."""
    ids = []
    for i, lab in enumerate(labels):
        screen, fields = (lab, {}) if isinstance(lab, str) else lab
        rec = ds.add(img(seed * 1000 + i), session=session, split=split, t=t0 + i)
        assert rec is not None
        ds.label(rec.id, screen=screen, fields=fields)
        ids.append(rec.id)
    return ids


# --- beats_from_session -----------------------------------------------------------------------------------------------


def test_beats_group_runs_and_attach_lead_in(tmp_path: Path) -> None:
    ds = Dataset(tmp_path)
    ids = record(ds, ["title", "transition", "loading", "home", "home", "continue_career"])
    beats = beats_from_session(ds, "dev-a")
    assert [b.screen for b in beats] == [S.TITLE, S.LOADING, S.HOME, S.CONTINUE_CAREER]
    assert beats[1].lead_in == (ids[1],) and beats[1].frames == (ids[2],)
    assert beats[2].frames == (ids[3], ids[4]) and beats[2].lead_in == ()
    assert (beats[2].t0, beats[2].t1) == (103.0, 104.0)
    assert beats[0].lead_in == () and beats[0].dialog is None and beats[0].turn is None


def test_beats_skip_unverified(tmp_path: Path) -> None:
    ds = Dataset(tmp_path)
    ids = record(ds, ["home", "home", "continue_career"])
    extra = ds.add(img(99), session="dev-a", split="dev", t=101.5, screen_pred="title")  # never labelled
    assert extra is not None
    ds.label(ids[1], screen="title", verified=False)  # a label someone took back
    beats = beats_from_session(ds, "dev-a")
    assert [(b.screen, b.frames) for b in beats] == [(S.HOME, (ids[0],)), (S.CONTINUE_CAREER, (ids[2],))]


def test_beat_carries_turn_and_dialog(tmp_path: Path) -> None:
    ds = Dataset(tmp_path)
    ids = record(
        ds,
        [
            ("career_turn", {"turn": 30}),
            ("career_turn", {"turn": 31}),  # the beat's last frame wins
            ("dialog", {"dialog": "rest_confirm"}),
            ("training_preview", {"facility": "speed"}),
            ("training_preview", {"facility": "wit"}),
        ],
    )
    beats = beats_from_session(ds, "dev-a")
    assert [(b.screen, b.dialog, b.turn, b.facility) for b in beats] == [
        (S.CAREER_TURN, None, 31, None),
        (S.DIALOG, "rest_confirm", None, None),
        (S.TRAINING_PREVIEW, None, None, "wit"),
    ]
    assert beats[0].frames == (ids[0], ids[1])


def test_a_different_dialog_starts_a_new_beat(tmp_path: Path) -> None:
    ds = Dataset(tmp_path)
    record(ds, [("popup", {"dialog": "bonuses_updated"}), ("popup", {"dialog": "bonus_effects"}), "popup"])
    beats = beats_from_session(ds, "dev-a")
    assert [(b.screen, b.dialog) for b in beats] == [
        (S.POPUP, "bonuses_updated"),
        (S.POPUP, "bonus_effects"),
        (S.POPUP, None),
    ]


def test_a_transition_splits_a_run_of_one_screen(tmp_path: Path) -> None:
    """Ruling: event text pages, facility selects and result pages are separate beats when the recording caught the
    animation between them (the input that caused it is what the replay waits for)."""
    ds = Dataset(tmp_path)
    ids = record(ds, ["event_dialogue", "transition", "event_dialogue", "event_dialogue"])
    beats = beats_from_session(ds, "dev-a")
    assert [(b.frames, b.lead_in) for b in beats] == [((ids[0],), ()), ((ids[2], ids[3]), (ids[1],))]


def test_trailing_transitions_are_dropped(tmp_path: Path) -> None:
    ds = Dataset(tmp_path)
    ids = record(ds, ["transition", "home", "transition", "transition"])
    beats = beats_from_session(ds, "dev-a")
    assert [(b.screen, b.frames, b.lead_in) for b in beats] == [(S.HOME, (ids[1],), (ids[0],))]


def test_beats_come_from_one_session_in_time_order(tmp_path: Path) -> None:
    ds = Dataset(tmp_path)
    a = record(ds, ["home", "continue_career"], session="dev-a", t0=200.0)
    record(ds, ["title", "loading"], session="dev-b", t0=100.0, seed=1)
    late = record(ds, ["loading"], session="dev-a", t0=150.0, seed=2)  # recorded earlier, added later
    beats = beats_from_session(ds, "dev-a")
    assert [b.frames for b in beats] == [(late[0],), (a[0],), (a[1],)]


def test_unknown_screen_label_is_refused(tmp_path: Path) -> None:
    ds = Dataset(tmp_path)
    record(ds, ["home", "no_such_screen"])
    with pytest.raises(ValueError, match="no_such_screen"):
        beats_from_session(ds, "dev-a")


# --- read_dev_sessions: only the named dev sessions are ever opened ---------------------------------------------------


def test_read_dev_sessions_reads_only_the_named_ones(tmp_path: Path) -> None:
    ds = Dataset(tmp_path)
    a = record(ds, ["home", "continue_career"], session="dev-a")
    record(ds, ["title"], session="dev-b", seed=1)
    record(ds, ["title"], session="golden-z", split="golden", seed=2)
    (tmp_path / "golden-z" / "labels.jsonl").write_text("not json\n", encoding="utf-8")  # never read
    recs = read_dev_sessions(tmp_path, ["dev-a"])
    assert {r.id for r in recs.frames()} == set(a)
    assert [b.screen for b in beats_from_session(recs, "dev-a")] == [S.HOME, S.CONTINUE_CAREER]
    assert beats_from_session(recs, "dev-b") == []


def test_read_dev_sessions_keeps_the_last_label_per_frame(tmp_path: Path) -> None:
    ds = Dataset(tmp_path)
    ids = record(ds, ["home", "title"])
    ds.label(ids[1], screen="loading")
    recs = read_dev_sessions(tmp_path, ["dev-a"])
    assert [b.screen for b in beats_from_session(recs, "dev-a")] == [S.HOME, S.LOADING]


@pytest.mark.parametrize("session", ["golden-z", "nowhere"])
def test_read_dev_sessions_refuses_golden_and_unknown_sessions(tmp_path: Path, session: str) -> None:
    ds = Dataset(tmp_path)
    record(ds, ["title"], session="golden-z", split="golden")
    record(ds, ["title"], session="dev-a", seed=1)
    with pytest.raises(ValueError, match=session):
        read_dev_sessions(tmp_path, ["dev-a", session])


def test_read_dev_sessions_never_opens_a_golden_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ds = Dataset(tmp_path)
    record(ds, ["title"], session="dev-a")
    record(ds, ["title"], session="golden-z", split="golden", seed=1)
    opened: list[Path] = []
    real = Path.read_text

    def spy(self: Path, encoding: str | None = None) -> str:
        opened.append(self)
        return real(self, encoding=encoding)

    monkeypatch.setattr(Path, "read_text", spy)
    read_dev_sessions(tmp_path, ["dev-a"])
    assert opened and all("golden-z" not in p.parts for p in opened)


# --- graph_gaps, explain, unknown_runs --------------------------------------------------------------------------------


def edge(eid: str, src: Screen, dst: tuple[Screen, ...], **kw: object) -> Edge:
    action = kw.pop("action", Tap(template=f"{eid}_button"))
    return Edge(id=eid, src=src, action=action, dst=dst, timeout_s=10.0, **kw)  # type: ignore[arg-type]


GRAPH = ScreenGraph(
    [
        edge("open_training", S.CAREER_TURN, (S.TRAINING_PREVIEW,)),
        edge("back_training", S.TRAINING_PREVIEW, (S.CAREER_TURN,)),
        edge("open_races", S.CAREER_TURN, (S.RACE_LIST,)),
        edge("back_races", S.RACE_LIST, (S.CAREER_TURN,)),
        edge("enter_race", S.RACE_LIST, (S.DIALOG,), opens="race_entry"),
        edge("rest", S.CAREER_TURN, (S.DIALOG,), opens="rest_confirm"),
        edge("race_start", S.RACE_LIST, (S.LOADING,), action=Wait()),
        edge("boot_wait", S.LOADING, (S.CAREER_TURN, S.PADDOCK), action=Wait()),
        edge("tap_placing", S.RACE_PLACING, (S.RESULT, S.DIALOG), opens="goal_failed"),  # the dialog only on a loss
    ],
    frozenset(),
)
REG = DialogRegistry(
    [
        DialogSpec(id="carat", kind="carat", screens=(S.CARAT_DIALOG,), action="pause", verified=True),
        DialogSpec(
            id="rest_confirm",
            kind="commit",
            screens=(S.DIALOG,),
            title=("Rest",),
            action="back",
            button="ok_button",
            then=(S.EVENT_DIALOGUE, S.CAREER_TURN),
            verified=True,
        ),
        DialogSpec(
            id="race_entry",
            kind="commit",
            screens=(S.DIALOG,),
            text=("Enter race?",),
            action="back",
            button="race_button",
            then=(S.LOADING,),
            verified=True,
        ),
        DialogSpec(
            id="race_prediction",
            kind="info",
            screens=(S.POPUP,),
            title=("Predictions",),
            action="tap",
            button="close_button",
            then=(S.RACE_LIST,),
            verified=True,
        ),
    ],
    log=lambda s: None,
)


def beat(screen: Screen, frame: str, dialog: str | None = None) -> Beat:
    return Beat(
        screen=screen,
        frames=(frame,),
        lead_in=(),
        t0=0.0,
        t1=0.0,
        dialog=dialog,
        turn=None,
        facility=None,
    )


@pytest.mark.parametrize(
    ("a", "b", "why"),
    [
        (beat(S.CAREER_TURN, "f1"), beat(S.TRAINING_PREVIEW, "f2"), "edge open_training"),
        (beat(S.RACE_LIST, "f1"), beat(S.LOADING, "f2"), "edge race_start"),  # the game moves on by itself
        (beat(S.CAREER_TURN, "f1"), beat(S.DIALOG, "f2", "rest_confirm"), "edge rest"),
        (beat(S.RACE_PLACING, "f1"), beat(S.RESULT, "f2"), "edge tap_placing"),  # `opens` is for the dialog only
        (beat(S.DIALOG, "f1", "rest_confirm"), beat(S.EVENT_DIALOGUE, "f2"), "then rest_confirm"),
        (beat(S.DIALOG, "f1", "race_entry"), beat(S.RACE_LIST, "f2"), "cancel race_entry"),  # back to the list
        (beat(S.RACE_LIST, "f1"), beat(S.POPUP, "f2", "race_prediction"), "interrupt race_prediction"),
        (beat(S.CAREER_TURN, "f1"), beat(S.UNKNOWN, "f2"), "unidentified"),
        (beat(S.UNKNOWN, "f1"), beat(S.HOME, "f2"), "unidentified"),
        (beat(S.DIALOG, "f1"), beat(S.HOME, "f2"), "unidentified"),  # an unregistered dialog
        (beat(S.POPUP, "f1", "race_prediction"), beat(S.UNKNOWN, "f2"), "unidentified"),
    ],
)
def test_explain_names_the_reason(a: Beat, b: Beat, why: str) -> None:
    assert explain(GRAPH, REG, a, b, hidden={}) == why


@pytest.mark.parametrize(
    ("a", "b"),
    [
        (beat(S.TRAINING_PREVIEW, "f1"), beat(S.RACE_LIST, "f2")),  # no edge
        (beat(S.DIALOG, "f1", "rest_confirm"), beat(S.RACE_LIST, "f2")),  # not in then, rest isn't opened there
        (beat(S.CAREER_TURN, "f1"), beat(S.PADDOCK, "f2")),  # two steps away, nothing hidden listed
        (beat(S.DIALOG, "f1", "no_such_dialog"), beat(S.CAREER_TURN, "f2")),  # a label the registry doesn't know
    ],
)
def test_unexplained_pairs_are_gaps(a: Beat, b: Beat) -> None:
    assert explain(GRAPH, REG, a, b, hidden={}) is None
    assert graph_gaps(GRAPH, REG, [a, b], hidden={}) == [Gap(src=a.screen, dst=b.screen, dialog=a.dialog, frame="f2")]


def test_a_listed_hidden_screen_explains_a_skipped_step() -> None:
    a, b = beat(S.TRAINING_PREVIEW, "f1"), beat(S.RACE_LIST, "f2")
    assert explain(GRAPH, REG, a, b, hidden={"f2": "career_turn"}) == "hidden career_turn"
    assert graph_gaps(GRAPH, REG, [a, b], hidden={"f2": "career_turn"}) == []


def test_a_listed_hidden_dialog_explains_a_skipped_dialog() -> None:
    a, b = beat(S.CAREER_TURN, "f1"), beat(S.EVENT_DIALOGUE, "f2")
    assert explain(GRAPH, REG, a, b, hidden={"f2": "rest_confirm"}) == "hidden rest_confirm"
    assert explain(GRAPH, REG, beat(S.RACE_LIST, "f1"), b, hidden={"f2": "rest_confirm"}) is None  # not opened there


@pytest.mark.parametrize(
    ("a", "b", "middle"),
    [
        (beat(S.TRAINING_PREVIEW, "f1"), beat(S.RACE_LIST, "f2"), "race_list"),  # no step: that's b itself
        (beat(S.TRAINING_PREVIEW, "f1"), beat(S.PADDOCK, "f2"), "career_turn"),  # two steps hidden, not one
        (beat(S.CAREER_TURN, "f1"), beat(S.PADDOCK, "f2"), "rest_confirm"),  # not in rest_confirm's then
        (beat(S.TRAINING_PREVIEW, "f1"), beat(S.RACE_LIST, "f2"), "nonsense"),
    ],
)
def test_a_hidden_step_must_fit_the_graph(a: Beat, b: Beat, middle: str) -> None:
    assert explain(GRAPH, REG, a, b, hidden={"f2": middle}) is None


def test_graph_gaps_checks_every_consecutive_pair() -> None:
    beats = [
        beat(S.CAREER_TURN, "f1"),
        beat(S.TRAINING_PREVIEW, "f2"),
        beat(S.RACE_LIST, "f3"),  # gap
        beat(S.LOADING, "f4"),
        beat(S.PADDOCK, "f5"),
        beat(S.HOME, "f6"),  # gap
    ]
    assert graph_gaps(GRAPH, REG, beats, hidden={}) == [
        Gap(src=S.TRAINING_PREVIEW, dst=S.RACE_LIST, dialog=None, frame="f3"),
        Gap(src=S.PADDOCK, dst=S.HOME, dialog=None, frame="f6"),
    ]
    assert graph_gaps(GRAPH, REG, [], hidden={}) == [] and graph_gaps(GRAPH, REG, beats[:1], hidden={}) == []


def test_unknown_runs_are_the_beats_nothing_can_name() -> None:
    beats = [
        beat(S.CAREER_TURN, "f1"),
        beat(S.UNKNOWN, "f2"),
        beat(S.UNKNOWN, "f3", "race_prediction"),  # named by the registry: not an unknown run
        beat(S.DIALOG, "f4"),  # an unregistered dialog
        beat(S.POPUP, "f5", "race_prediction"),
    ]
    assert [b.frames for b in unknown_runs(beats)] == [("f2",), ("f4",)]


def test_hidden_steps_are_listed_with_their_reason() -> None:
    from umabot.navigation.beats import HIDDEN_STEPS

    assert all(isinstance(k, str) and len(k) == 12 for k in HIDDEN_STEPS)
    assert all(isinstance(v, str) and v for v in HIDDEN_STEPS.values())


def test_jsonl_written_by_dataset_is_what_read_dev_sessions_reads(tmp_path: Path) -> None:
    ds = Dataset(tmp_path)
    record(ds, ["home"])
    lines = (tmp_path / "dev-a" / "labels.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2 and json.loads(lines[-1])["verified"] is True  # added, then labelled (appended)
