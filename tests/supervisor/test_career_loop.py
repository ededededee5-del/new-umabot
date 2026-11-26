"""`umabot loop`: back-to-back careers (the 2026-11-15 driver script, as a bot command)."""

from __future__ import annotations

from collections.abc import Sequence

from umabot.supervisor.career_loop import (
    IDLE_POLL_S,
    LOW_TP_WAIT_S,
    POPUP_POLL_S,
    RESTART_BUDGET_WAIT_S,
    CareerLoop,
    Rotation,
    RunResult,
    choose_start,
    exit_line,
)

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
        self.logs: list[str] = []

    def run(self, new: bool) -> RunResult:
        self.calls.append(new)
        return self.results.pop(0)

    def loop(self, careers: int = 99, new: bool = True) -> CareerLoop:
        return CareerLoop(
            self.run,
            sleep=self.slept.append,
            carat_popup=lambda: self.popup.pop(0) if len(self.popup) > 1 else self.popup[0],
            notify=self.notes.append,
            log=self.logs.append,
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


# --- the daily play cap (safety.daily_cap_hours; audit 2026-11-18 §5: it was never enforced) --------------------------


def capped(r: Rig, played: float, cap: float = 10.0, new: bool = True, careers: int = 99) -> CareerLoop:
    loop = r.loop(careers=careers, new=new)
    loop.played_hours = lambda: played
    loop.cap_hours = cap
    return loop


def test_no_new_career_once_the_days_play_reaches_the_cap() -> None:
    r = Rig([OK])
    out = capped(r, played=10.0).run()
    assert r.calls == [] and out.stopped is not None and "daily play cap" in out.stopped and r.notes


def test_under_the_cap_careers_start() -> None:
    r = Rig([OK])
    out = capped(r, played=9.5, careers=1).run()
    assert r.calls == [True] and out.finished == 1


def test_a_career_in_progress_is_finished_past_the_cap() -> None:  # a half-played career is never left behind
    r = Rig([paused("restart budget: 3 game restarts in the last 3600 s"), OK, OK])
    loop = capped(r, played=11.0, new=False)
    out = loop.run()
    assert r.calls == [False, False] and out.finished == 1 and "daily play cap" in (out.stopped or "")


# --- a stop the loop doesn't know is resumed once (audit 2026-11-18 §3) -----------------------------------------------


def test_an_unknown_navigation_stop_is_resumed_once() -> None:
    r = Rig([paused("no flow for opening"), OK])
    out = r.loop(careers=1).run()
    assert r.calls == [True, False] and out.finished == 1 and out.stopped is None


def test_the_same_unknown_stop_twice_in_a_row_stops() -> None:
    r = Rig([paused("career start: nothing to do on sparks"), paused("career start: nothing to do on sparks")])
    out = r.loop().run()
    assert r.calls == [True, False] and out.stopped is not None and "sparks" in out.stopped and r.notes


def test_misreads_and_safety_stops_are_never_resumed() -> None:
    for why in (
        "turn 53: the training screen was unreadable 3 times",
        "the Lessons screen could not be read: card 2 cost da: read '14' with score 0.88",
        "the goal line 'Earn 5000 ans' is not understood",
        "skills: Learn confirm cancelled: it lists ['Focus'], not the ticked ['Moxie']",
        "carat",
        "confirm_commits: about to train on turn 9",
        "turn mismatch: the screen says 40, the DB 41",
        "stop key pressed",
    ):
        r = Rig([paused(why), OK])
        out = r.loop().run()
        assert r.calls == [True] and out.stopped is not None, why


def test_an_unknown_stop_is_resumed_once_per_career_even_between_other_stops() -> None:
    start_failed = paused("no_effect:trainee_grid_up ended in recovery again before the career started")
    nothing = paused("recovery failed: no_career: edge open_career: no career in progress (start one first)")
    r = Rig([start_failed, nothing, start_failed, nothing, start_failed])
    out = r.loop().run()
    assert r.calls == [True, False, True] and out.stopped is not None and "trainee_grid_up" in out.stopped


def test_a_wait_says_how_long_and_why() -> None:
    # soak 2026-11-18: the loop slept 20 min after a restart-budget stop without a line saying so
    r = Rig([paused("restart budget: 3 game restarts in the last 3600 s"), OK])
    r.loop(careers=1).run()
    assert any("waiting 20 min" in s and "restart budget" in s for s in r.logs)


def test_the_exit_line_names_the_bots_own_exit_not_the_ocr_start_up_lines() -> None:
    # soak 2026-11-18: "run exited 3: [INFO] ... [RapidOCR] download_file.py:60: File exists ..." (stderr's tail)
    out = "bot: turn 41 seen\nbot: paused: x (frame f.png)\nbot: exit PAUSED (3): x\n"
    err = "[INFO] 2026-11-18 [RapidOCR] main.py:63: Using model\n"
    assert exit_line(out, err) == "bot: exit PAUSED (3): x"
    assert exit_line("", "Traceback (most recent call last):\nValueError: boom\n") == (
        "Traceback (most recent call last): | ValueError: boom"
    )


MARU, KITA = "[Hot☆Summer Night] Maruzensky", "[Gilded Shrine to Glory] Kitasan Black"


def test_a_resume_with_no_career_open_in_the_run_db_starts_the_next_new_career() -> None:
    # live 2026-11-20 (the app's Go Live, rotation of two): the app always starts the loop with --resume; nothing was
    # in progress (the last career had ended, only the app's own watch row was open) and the loop refused to guess
    assert choose_start(Rotation([MARU, KITA]), MARU, new=False, in_progress=None, open_career=False) == (KITA, True)


def test_a_resume_with_a_career_open_but_its_trainee_unknown_still_refuses() -> None:
    assert choose_start(Rotation([MARU, KITA]), MARU, new=False, in_progress=None, open_career=True) == (None, False)


def test_a_resume_plays_the_open_careers_trainee_and_a_new_career_the_next_card() -> None:
    assert choose_start(Rotation([MARU, KITA]), KITA, new=False, in_progress=MARU, open_career=True) == (MARU, False)
    assert choose_start(Rotation([MARU, KITA]), MARU, new=True, in_progress=None, open_career=False) == (KITA, True)


def test_a_stop_on_another_exit_code_names_the_bots_exit_line() -> None:
    # live 2026-11-20: "stopped after 0 careers: umabot run exited 4: [INFO] ... [RapidOCR] ..." hid "exit OWNER (4)"
    noisy = RunResult(4, "bot: turn 14 seen\nbot: exit OWNER (4)\n[INFO] 2026-11-20 [RapidOCR] main.py:63: Using model")
    r = Rig([noisy])
    out = r.loop().run()
    assert out.stopped == "umabot run exited 4: bot: exit OWNER (4)"


def test_each_runs_full_output_is_kept_beside_the_loops_log(tmp_path) -> None:  # type: ignore[no-untyped-def]
    # live 2026-11-20: an OWNER stop came from the mouse fallback, but the plugin's tap lines went to stdout only and
    # the loop kept just the exit line
    from umabot.supervisor.career_loop import keep_output

    p = keep_output(tmp_path, "tap pick_lesson_3 at 1,2 -> nothing under point\nbot: exit OWNER (4)\n", n=3)
    assert p == tmp_path / "run-03.out" and "nothing under point" in p.read_text(encoding="utf-8")


# --- an owner stop (exit 4: the owner moved the mouse or took focus), resumed once the PC is idle (owner 2026-11-20) --

OWNER_STOP = RunResult(4, "bot: the owner moved the mouse (12 px since the bot's last click)\nbot: exit OWNER (4)")


def idle_loop(r: Rig, idle: Sequence[float], after_s: float, careers: int = 1) -> CareerLoop:
    left = list(idle)
    return CareerLoop(
        r.run,
        sleep=r.slept.append,
        notify=r.notes.append,
        log=r.logs.append,
        careers=careers,
        owner_idle_s=after_s,
        idle_seconds=lambda: left.pop(0) if len(left) > 1 else left[0],
    )


def test_an_owner_stop_stops_the_loop_when_idle_resume_is_off() -> None:  # the default: a person looks
    r = Rig([OWNER_STOP])
    out = r.loop().run()
    assert r.calls == [True] and out.stopped is not None and "exited 4" in out.stopped


def test_an_owner_stop_waits_for_the_pc_to_be_idle_then_resumes() -> None:
    r = Rig([OWNER_STOP, OK])
    out = idle_loop(r, idle=[5.0, 300.0, 600.0], after_s=600.0).run()
    assert r.calls == [True, False] and out.finished == 1 and out.stopped is None
    assert r.slept == [IDLE_POLL_S, IDLE_POLL_S]  # polled while idle stayed under 10 min (5 s, then 300 s)
    assert any("idle" in n for n in r.notes)  # the owner is told the loop waits for them


def test_each_idle_poll_waits_no_longer_than_the_time_still_missing() -> None:
    r = Rig([OWNER_STOP, OK])
    idle_loop(r, idle=[590.0, 600.0], after_s=600.0).run()
    assert r.slept[0] <= 10.0 + 1e-9


def test_the_stop_key_is_never_resumed_even_with_idle_resume_on() -> None:  # exit 5: the owner meant it
    r = Rig([RunResult(5, "bot: stopped (stop key)\nbot: exit STOPPED (5)")])
    out = idle_loop(r, idle=[9999.0], after_s=600.0).run()
    assert r.calls == [True] and out.stopped is not None


def test_each_finished_career_logs_its_summary_line() -> None:
    r = Rig([OK, OK])
    lines = iter(["career a: S 15,135", None])
    loop = CareerLoop(r.run, sleep=r.slept.append, log=r.logs.append, careers=2, summary=lambda: next(lines))
    loop.run()
    assert "loop: career a: S 15,135" in r.logs
    assert sum(1 for x in r.logs if x.startswith("loop: career ")) == 1  # None: nothing to log


def test_a_summary_that_fails_never_stops_the_loop() -> None:
    def broken() -> str:
        raise OSError("db locked")

    r = Rig([OK])
    out = CareerLoop(r.run, sleep=r.slept.append, log=r.logs.append, careers=1, summary=broken).run()
    assert out.finished == 1 and any("summary failed" in x for x in r.logs)


def test_a_start_that_paused_before_turn_1_is_not_a_career_in_progress(tmp_path) -> None:  # type: ignore[no-untyped-def]
    """Live 2026-11-22: a start paused at Final Confirmation left an open row with no trainee and no turn; the loop then
    refused to resume ("doesn't say whose") instead of starting the next career."""
    import json

    from tests.policy.states import turn_state
    from umabot.supervisor.career_loop import career_in_progress
    from umabot.telemetry.rundb import RunDb

    db = RunDb(tmp_path / "db.sqlite")
    try:
        assert career_in_progress(db) is False
        cid = db.open_career("run")
        assert career_in_progress(db) is False  # opened, never reached turn 1
        db.save_memory(cid, None, json.dumps({"trainee": "x"}))
        assert career_in_progress(db) is True  # it knows whose
        cid2 = db.open_career("run")
        db.close_other_careers(cid2)
        db.seen(cid2, 1, turn_state(turn=1), "career_turn")
        assert career_in_progress(db) is True  # a turn was read
    finally:
        db.close()


# --- M7 dailies (plan Task 9): once a game day, after a finished career --------------------------------------------


class Dailies:
    """The dailies run (`umabot dailies --live`) and the run DB's day record, faked."""

    def __init__(self, codes: Sequence[int] = (0,), day: str = "2026-11-26") -> None:
        self.codes = list(codes)
        self.calls = 0
        self.day = day
        self.done: set[str] = set()

    def run(self) -> int:
        self.calls += 1
        code = self.codes.pop(0) if len(self.codes) > 1 else self.codes[0]
        if code == 0:
            self.done.add(self.day)  # `umabot dailies` marks the day on a clean exit
        return code

    def loop(self, r: Rig, careers: int) -> CareerLoop:
        return CareerLoop(
            r.run,
            sleep=r.slept.append,
            notify=r.notes.append,
            log=r.logs.append,
            careers=careers,
            dailies=self.run,
            dailies_done=lambda day: day in self.done,
            game_day=lambda: self.day,
        )


def test_loop_runs_dailies_once_a_day() -> None:
    r, d = Rig([OK, OK, OK]), Dailies()
    out = d.loop(r, careers=3).run()
    assert out.finished == 3 and d.calls == 1  # after the first finished career only
    assert any("dailies" in s for s in r.logs)


def test_a_new_game_day_runs_the_dailies_again() -> None:
    r, d = Rig([OK, OK]), Dailies()
    loop = d.loop(r, careers=2)
    original = r.run

    def run_and_roll_the_day(new: bool) -> RunResult:
        res = original(new)
        d.day = "2026-11-27" if len(r.calls) == 2 else d.day  # the second career ends after the 10:00 reset
        return res

    loop.run_one = run_and_roll_the_day
    loop.run()
    assert d.calls == 2


def test_loop_keeps_going_when_dailies_fail() -> None:
    r, d = Rig([OK, OK, OK]), Dailies(codes=(3,))
    out = d.loop(r, careers=3).run()
    assert out.finished == 3 and out.stopped is None  # the careers go on
    assert d.calls == 1  # not retried after every career the same day
    assert any("dailies" in n for n in r.notes)  # the owner hears about it


def test_no_dailies_without_a_finished_career() -> None:
    r, d = Rig([paused("restart budget: 3 game restarts in the last 3600 s"), OK]), Dailies()
    d.loop(r, careers=1).run()
    assert d.calls == 1 and r.calls == [True, False]  # after the resumed career finished, not after the pause


def test_dailies_off_never_run() -> None:
    r = Rig([OK, OK])
    out = r.loop(careers=2).run()  # no dailies callable: the loop as before
    assert out.finished == 2 and not any("dailies" in s for s in r.logs)


def test_the_stop_key_during_the_dailies_stops_the_loop() -> None:  # review M1: exit 5 always stops
    r, d = Rig([OK, OK]), Dailies(codes=(5,))
    out = d.loop(r, careers=2).run()
    assert out.stopped is not None and "stop key" in out.stopped and r.calls == [True]


def test_the_owner_during_the_dailies_stops_the_loop_when_idle_resume_is_off() -> None:  # review M1: exit 4
    r, d = Rig([OK, OK]), Dailies(codes=(4,))
    out = d.loop(r, careers=2).run()
    assert out.stopped is not None and r.calls == [True]


def test_the_owner_during_the_dailies_waits_for_idle_then_careers_go_on() -> None:
    r, d = Rig([OK, OK]), Dailies(codes=(4,))
    loop = d.loop(r, careers=2)
    loop.owner_idle_s = 600.0
    idle = iter([0.0, 700.0])
    loop.idle_seconds = lambda: next(idle)
    out = loop.run()
    assert out.finished == 2 and out.stopped is None and r.calls == [True, True]
    assert any("idle" in n for n in r.notes)


def test_a_day_the_run_db_already_records_never_runs_the_dailies() -> None:  # review S2: Review Focus 5
    r, d = Rig([OK, OK]), Dailies()
    d.done.add(d.day)  # an earlier loop (or `umabot dailies` by hand) did them today
    d.loop(r, careers=2).run()
    assert d.calls == 0


def test_a_clean_exit_without_a_finished_career_runs_no_dailies() -> None:  # review S2: the `over` condition
    r, d = Rig([RunResult(0, "bot: exit OK (0)"), OK]), Dailies()
    d.loop(r, careers=1).run()
    assert d.calls == 1 and len(r.calls) == 2  # only after the run that printed "career over"
