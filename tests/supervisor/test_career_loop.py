"""`umabot loop`: back-to-back careers (the 2026-11-15 driver script, as a bot command)."""

from __future__ import annotations

from collections.abc import Sequence

from umabot.supervisor.career_loop import LOW_TP_WAIT_S, POPUP_POLL_S, RESTART_BUDGET_WAIT_S, CareerLoop, RunResult

OK = RunResult(0, "career over: rank S, rating 15135\nbot: exit OK (0)")


def paused(reason: str) -> RunResult:
    return RunResult(3, f"bot: paused: {reason}\nbot: exit PAUSED (3): {reason}")


class Rig:
    def __init__(self, results: Sequence[RunResult], popup: Sequence[bool] = (False,)) -> None:
        self.results = list(results)
        self.calls: list[bool] = []  # new career?
        self.slept: list[float] = []
        self.popup = list(popup)
        self.notes: list[str] = []

    def run(self, new: bool) -> RunResult:
        self.calls.append(new)
        return self.results.pop(0)

    def loop(self, careers: int = 99, new: bool = True) -> CareerLoop:
        return CareerLoop(
            self.run,
            sleep=self.slept.append,
            carat_popup=lambda: self.popup.pop(0) if len(self.popup) > 1 else self.popup[0],
            notify=self.notes.append,
            log=lambda s: None,
            careers=careers,
            new=new,
        )


def test_finished_careers_start_new_ones_until_the_count() -> None:
    r = Rig([OK, OK])
    out = r.loop(careers=2).run()
    assert r.calls == [True, True] and out.finished == 2 and out.stopped is None


def test_a_pause_mid_career_resumes_after_a_routine_stop() -> None:
    r = Rig([paused("restart budget: 3 game restarts in the last 3600 s"), OK])
    out = r.loop(careers=1).run()
    assert r.calls == [True, False] and r.slept == [RESTART_BUDGET_WAIT_S] and out.finished == 1


def test_low_tp_waits_then_tries_a_new_career_again() -> None:
    r = Rig([paused("TP 20 < 30: no career started (carats are never used)"), OK])
    r.loop(careers=1).run()
    assert r.calls == [True, True] and r.slept == [LOW_TP_WAIT_S]


def test_nothing_to_resume_starts_a_new_career() -> None:
    r = Rig([paused("recovery failed: no_career: edge open_career: no career in progress (start one first)"), OK])
    r.loop(careers=1, new=False).run()
    assert r.calls == [False, True]


def test_the_carat_popup_after_a_career_waits_for_the_owner_then_resumes() -> None:
    carat = RunResult(
        3, "career over: rank S, rating 14603\nbot: paused: A carat dialog was on screen.\nbot: exit PAUSED (3): carat"
    )
    r = Rig([carat, OK], popup=[True, True, False])
    out = r.loop(careers=2).run()
    assert r.calls == [True, False]  # resumed: the end screens, then the career counts as finished
    assert r.slept == [POPUP_POLL_S, POPUP_POLL_S] and r.notes and "Rewards Collected" in r.notes[0]
    assert out.finished == 2  # the paused one finished (career over) and the next


def test_a_carat_pause_mid_career_stops_and_notifies() -> None:  # never waited out: the owner looks
    r = Rig([paused("A carat dialog was on screen. It was dismissed with Escape; nothing was tapped.")])
    out = r.loop().run()
    assert out.stopped is not None and "carat" in out.stopped and r.notes


def test_an_unknown_stop_stops_and_notifies() -> None:
    r = Rig([paused("turn 53: the training screen was unreadable 3 times")])
    out = r.loop().run()
    assert out.stopped is not None and "unreadable" in out.stopped and r.calls == [True] and r.notes


def test_a_refused_start_stops() -> None:  # another bot running, dry_run on, ...: exit 1
    r = Rig([RunResult(1, "another bot is running (lock ...): one live bot at a time")])
    out = r.loop().run()
    assert out.stopped is not None and "another bot" in out.stopped


# --- trainee rotation (2026-11-16: the owner's trainees in turn) ------------------------------------------------------


def test_a_new_career_takes_the_next_trainee_after_the_last_one() -> None:
    from umabot.supervisor.career_loop import Rotation

    r = Rotation(["A", "B", "C"])
    assert r.next(None) == "A"  # nothing played yet: the first
    assert r.next("A") == "B" and r.next("C") == "A"  # in turn, round and round
    assert r.next("Z") == "A"  # the last one is not in the list (a career started by hand): the first


def test_a_resume_plays_the_trainee_of_the_career_in_progress(tmp_path) -> None:  # type: ignore[no-untyped-def]
    from umabot.policy.memory import MemoryStore
    from umabot.supervisor.career_loop import in_progress_trainee
    from umabot.telemetry.rundb import RunDb

    db = RunDb(tmp_path / "umabot.sqlite")
    assert in_progress_trainee(db) is None  # no career
    cid = db.open_career()
    assert in_progress_trainee(db) is None  # a career with no memory yet
    MemoryStore(db, cid).open("[Rosy Dreams] Rice Shower", "grand_concert")
    assert in_progress_trainee(db) == "[Rosy Dreams] Rice Shower"
    db.end_career(cid)
    assert in_progress_trainee(db) is None  # finished: nothing to resume


def test_the_last_trainee_played_comes_from_the_run_db(tmp_path) -> None:  # type: ignore[no-untyped-def]
    # cloud review 2026-11-17: a loop restarted without --resume began the rotation at its first card again
    from umabot.policy.memory import MemoryStore
    from umabot.supervisor.career_loop import last_trainee
    from umabot.telemetry.rundb import RunDb

    db = RunDb(tmp_path / "umabot.sqlite")
    assert last_trainee(db) is None
    a = db.open_career()
    MemoryStore(db, a).open("[Rosy Dreams] Rice Shower", "grand_concert")
    db.end_career(a)
    b = db.open_career()
    MemoryStore(db, b).open("[Peak Blue] Daiwa Scarlet", "grand_concert")
    db.end_career(b)
    assert last_trainee(db) == "[Peak Blue] Daiwa Scarlet"


def test_a_resume_with_an_unknown_trainee_picks_none_when_the_rotation_has_several() -> None:
    from umabot.supervisor.career_loop import Rotation, resume_card

    assert resume_card(Rotation(["A", "B"]), None) is None  # unknown: the loop stops rather than guess
    assert resume_card(Rotation(["A"]), None) == "A"  # one card: it's that one
    assert resume_card(Rotation(["A", "B"]), "B") == "B"
