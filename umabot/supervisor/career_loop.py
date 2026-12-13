"""Back-to-back careers (`umabot loop`): play one career after another with `umabot run`, resuming after routine
stops and stopping for anything a person should look at (M10; the driver script of 2026-11-15, as a bot command).

Each round runs `umabot run --live --trainee CARD` with `--new-career` (Home, no career) or `--resume` (a career in
progress) and reads what it printed:
- "career over: rank ..." counts a finished career; a clean exit (0) means the next round starts a new one;
- the game's restart budget spent: wait RESTART_BUDGET_WAIT_S, resume;
- TP short ("no career started"): wait LOW_TP_WAIT_S, try a new career again;
- nothing to resume ("no career in progress"): a new career;
- the game lost focus, the failsafe, the plugin connection: wait FOCUS_WAIT_S, resume;
- a carat dialog right after "career over" (the event's Rewards Collected lists carats; the owner closes it by hand):
  notify, wait until no carat shows, resume (the end screens);
- a misread, a carat mid-career, a refused start or another safety stop (NEVER_RESUME): stop and notify. Never
  guessed past;
- any other stop (a screen the career policy had no step for, say after a game restart): resume once; the same stop
  again before a career finishes stops (audit 2026-11-18 §3).
A child that never started (a Windows start failure such as 0xC0000142, DLL init failed: an NTSTATUS exit code and
no output at all; 2026-11-24) is started again the same way once, after `settle` (E2: end a game exe left without a
window, wait for memory room; supervisor/settle.py); a second in a row stops (proposed, awaiting an owner ruling).
An owner stop (exit 4: the owner moved the mouse or took focus) stops the loop, unless safety.owner_idle_resume_min
is set: then the loop waits until the PC has had no keyboard or mouse input for that long and resumes (owner,
2026-11-20). The stop key (exit 5) always stops.
No new career starts once the day's play time reaches the cap (`played_hours` against `cap_hours`, config
safety.daily_cap_hours); a career in progress is still finished (audit 2026-11-18 §5).
With any `dailies:` switch on, a finished career is followed once a game day by `umabot dailies --live` (M7): not when
the run DB records that day as done, and not twice the same day in one loop even if it failed (notified; careers go
on).
The loop never edits a config: live play needs `safety.dry_run: false` in the config it is given, as `umabot run` does.
"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from umabot.telemetry.rundb import RunDb

RESTART_BUDGET_WAIT_S = 1200.0
LOW_TP_WAIT_S = 3600.0
FOCUS_WAIT_S = 30.0
POPUP_POLL_S = 30.0
GAME_WAIT_S = 60.0
IDLE_POLL_S = 60.0  # how often an owner stop checks whether the PC has gone idle
OWNER_EXIT = 4  # ExitCode.OWNER (umabot/supervisor/codes.py)
STOP_EXIT = 5  # ExitCode.STOPPED: the stop key, never resumed
NEW_CAREER_WAIT_S = 30.0  # a breath between careers (the game's end screens settle)
NTSTATUS_ERROR = 0xC0000000  # exit codes from here up are Windows failure statuses (0xC0000142: DLL init failed)

# stops a resume must not paper over: misreads (the owner decides whether to retry those), carats, and safety stops
NEVER_RESUME = (
    "unreadable",
    "could not be read",
    "not understood",
    "unsure",
    "read '",
    "mismatch",
    "learn confirm",
    "carat",
    "confirm_commits",
    "another trainee",
    "stop key",
    "owner",
)
_NUMBERS = re.compile(r"\d+")
_PAUSE = re.compile(r"bot: exit PAUSED \(\d+\): (?P<why>.*)$", re.MULTILINE)
_OVER = re.compile(r"career over: rank ", re.MULTILINE)


@dataclass(frozen=True)
class RunResult:
    code: int  # umabot run's exit code: 0 done, 3 paused, 1 refused or crashed, ...
    text: str  # what it printed (the bot's lines)


def never_started(res: RunResult) -> bool:
    """The child died before the bot ran a line: a Windows failure status (NTSTATUS, e.g. 0xC0000142 when a DLL
    failed to initialise) and nothing printed. A bot that ran prints at least its run line, so any output is a real
    exit, handled as usual."""
    return res.code >= NTSTATUS_ERROR and not res.text.strip()


@dataclass(frozen=True)
class LoopResult:
    finished: int
    stopped: str | None  # why the loop stopped early (None: it played its careers)


class CareerLoop:
    def __init__(
        self,
        run: Callable[[bool], RunResult],  # one `umabot run`; True = a new career
        *,
        sleep: Callable[[float], None] = time.sleep,
        carat_popup: Callable[[], bool] = lambda: False,  # a carat icon is on screen now
        game_ready: Callable[[], bool] = lambda: True,  # the game (and its input) is up; False = wait and try again
        notify: Callable[[str], None] = lambda s: None,
        log: Callable[[str], None] = print,
        careers: int = 1_000_000,
        new: bool = True,
        max_rounds: int = 10_000,
        played_hours: Callable[[], float] = lambda: 0.0,  # the bot's play time today, in hours
        cap_hours: float | None = None,  # no new career once played_hours() reaches this
        owner_idle_s: float = 0.0,  # after an owner stop, resume once the PC is idle this long; 0 = stop instead
        idle_seconds: Callable[[], float] = lambda: 0.0,  # seconds since the last keyboard or mouse input
        summary: Callable[[], str | None] = lambda: None,  # the last finished career's summary line (R0)
        # M7 dailies: `umabot dailies --live` (its exit code), run once a game day after a finished career; None = off
        dailies: Callable[[], int] | None = None,
        dailies_done: Callable[[str], bool] = lambda day: False,  # the run DB's day record
        game_day: Callable[[], str] = lambda: "",  # the game day now (supervisor/dailies_day.py)
        settle: Callable[[], str] = lambda: "",  # E2: before retrying a child that never started (PcSettle.settle)
        report: Callable[[str], None] = lambda s: None,  # E10: each finished career's summary line, to the phone
    ) -> None:
        self.report = report
        self.settle = settle
        self.summary = summary
        self.dailies = dailies
        self.dailies_done = dailies_done
        self.game_day = game_day
        self._dailies_tried: set[str] = set()  # game days the dailies ran this loop, failed or not
        self.owner_idle_s = owner_idle_s
        self.idle_seconds = idle_seconds
        self.played_hours = played_hours
        self.cap_hours = cap_hours
        self.run_one = run
        self.sleep = sleep
        self.carat_popup = carat_popup
        self.game_ready = game_ready
        self.notify = notify
        self.log = log
        self.careers = careers
        self.new = new
        self.max_rounds = max_rounds

    def run(self) -> LoopResult:
        finished = 0
        new = self.new
        resumed: set[str] = set()  # unknown stops resumed after since the last finished career (numbers blanked)
        start_failed = False  # the last child never started (no output, a Windows failure status)
        for _ in range(self.max_rounds):
            if finished >= self.careers:
                return LoopResult(finished, None)
            if new and self.cap_hours is not None:
                played = self.played_hours()
                if played >= self.cap_hours:
                    return self._stop(finished, f"daily play cap reached: {played:.1f} h of {self.cap_hours:g} h today")
            if not self.game_ready():
                self.log(f"loop: the game isn't up: waiting {GAME_WAIT_S:g} s")
                self.sleep(GAME_WAIT_S)
                continue
            self.log(f"loop: {'a new career' if new else 'resuming'} (finished {finished})")
            res = self.run_one(new)
            if never_started(res):
                if start_failed:
                    return self._stop(finished, f"umabot run failed to start twice in a row (exit {res.code:#x})")
                start_failed = True
                self.log(f"loop: umabot run never started (exit {res.code:#x}, no output): settling the PC first")
                settled = self.settle()
                self.log(f"loop: {settled or 'settle skipped'}; starting it again once")
                continue  # the same start (new or resume) again
            start_failed = False
            over = len(_OVER.findall(res.text))
            finished += over
            m = _PAUSE.search(res.text)
            why = m.group("why").strip() if m else ""
            if over:
                resumed.clear()
                self._log_summary()
            if res.code == 0:
                new = True
                code = self._run_dailies() if over else None
                if code == STOP_EXIT:
                    return self._stop(finished, "the stop key during the dailies")
                if code == OWNER_EXIT:
                    if self.owner_idle_s <= 0:
                        return self._stop(finished, "you used the PC during the dailies")
                    self._wait_idle()
                if finished < self.careers:
                    self.sleep(NEW_CAREER_WAIT_S)
                continue
            if res.code == OWNER_EXIT and self.owner_idle_s > 0:
                self._wait_idle()
                new = False
                continue
            if res.code != 3:
                return self._stop(finished, f"umabot run exited {res.code}: {exit_line(res.text, '')}")
            if over and why == "carat":
                self.notify("Close the Rewards Collected popup (it lists carats): the loop goes on once it's gone")
                while self.carat_popup():
                    self.sleep(POPUP_POLL_S)
                new = False
                continue
            if "restart budget" in why:
                self._wait(RESTART_BUDGET_WAIT_S, "the game's restart budget is spent")
                new = False
            elif "no career started" in why:
                self._wait(LOW_TP_WAIT_S, "TP short and no Toughness 30 worked")
                new = True
            elif "no career in progress" in why and not new:
                new = True
            elif any(k in why for k in ("could not be brought to the front", "failsafe", "lost the plugin")):
                self._wait(FOCUS_WAIT_S, "focus, failsafe or plugin")
                new = False
            elif why and not any(k in why.lower() for k in NEVER_RESUME) and _NUMBERS.sub("#", why) not in resumed:
                self.log(f"loop: resuming once after an unknown stop: {why}")
                resumed.add(_NUMBERS.sub("#", why))
                new = False
            else:
                return self._stop(finished, why or _tail(res.text))
        return self._stop(finished, f"{self.max_rounds} rounds")

    def _run_dailies(self) -> int | None:
        """The day's dailies after a finished career, once a game day: not when the run DB says they finished today,
        and not twice the same day in this loop even if they failed (a failure would come back after every career).
        Returns their exit code, None when they didn't run. A failure is logged and notified and the careers go on
        (plan Task 9); the stop key and the owner's input are the caller's, as for a career (review M1)."""
        if self.dailies is None:
            return None
        day = self.game_day()
        if day in self._dailies_tried or self.dailies_done(day):
            return None
        self._dailies_tried.add(day)
        self.log(f"loop: dailies for game day {day}")
        code = self.dailies()
        if code == 0:
            self.log(f"loop: dailies for {day} done")
        elif code not in (OWNER_EXIT, STOP_EXIT):
            self.log(f"loop: dailies exited {code}; careers go on, the dailies wait for the next game day")
            self.notify(f"The dailies stopped (exit {code}); careers go on. The run's log has why.")
        return code

    def _log_summary(self) -> None:
        """The finished career's summary line (roadmap R0). Only a report: a failure is logged, never fatal."""
        try:
            line = self.summary()
        except Exception as e:
            self.log(f"loop: career summary failed: {e!r}")
            return
        if line:
            self.log(f"loop: {line}")
            self.report(line)

    def _wait_idle(self) -> None:
        """After an owner stop: poll until the PC has had no input for owner_idle_s (a person using it keeps it from
        going idle), never sleeping past the moment it would be."""
        span = f"{self.owner_idle_s / 60:g} min"
        self.notify(f"You used the PC, so the bot stopped. It resumes once the PC has been idle for {span}.")
        self.log(f"loop: owner stop: waiting until the PC has been idle {span}")
        while (idle := self.idle_seconds()) < self.owner_idle_s:
            self.sleep(min(IDLE_POLL_S, self.owner_idle_s - idle))
        self.log(f"loop: the PC has been idle {idle / 60:.0f} min: resuming")

    def _wait(self, seconds: float, why: str) -> None:
        """Sleep, saying so first (soak 2026-11-18: a silent 20-minute wait looked like a hang)."""
        span = f"{seconds / 60:g} min" if seconds >= 60 else f"{seconds:g} s"
        self.log(f"loop: {why}: waiting {span}")
        self.sleep(seconds)

    def _stop(self, finished: int, why: str) -> LoopResult:
        self.notify(f"The career loop stopped: {why}")
        self.log(f"loop: stopped after {finished} careers: {why}")
        return LoopResult(finished, why)


def exit_line(stdout: str, stderr: str) -> str:
    """What a finished `umabot run` said last: its own "bot: exit ..." line, else the tail of its output (a crash's
    traceback). Never the OCR library's start-up lines on stderr (soak 2026-11-18)."""
    exits = [ln.strip() for ln in stdout.splitlines() if ln.startswith("bot: exit ")]
    return exits[-1] if exits else _tail(stdout + "\n" + stderr)


def _tail(text: str, n: int = 2) -> str:
    lines = [ln for ln in text.strip().splitlines() if ln.strip()]
    return " | ".join(lines[-n:])[:300]


class Rotation:
    """The trainees new careers play in turn (umabot loop --trainee A --trainee B ...): the one after the last played,
    round and round; the first when nothing was played or the last one isn't in the list."""

    def __init__(self, trainees: Sequence[str]) -> None:
        if not trainees:
            raise ValueError("a rotation needs at least one trainee")
        self.trainees = list(trainees)

    def next(self, last: str | None) -> str:
        if last not in self.trainees:
            return self.trainees[0]
        return self.trainees[(self.trainees.index(last) + 1) % len(self.trainees)]


def in_progress_trainee(db: RunDb) -> str | None:
    """The trainee of the career in progress in the run DB (a resume must play it), or None."""
    cid = db.current_career()
    raw = db.load_memory(cid) if cid is not None else None
    if raw is None:
        return None
    try:
        trainee = json.loads(raw).get("trainee")
    except ValueError:
        return None
    return str(trainee) if trainee else None


def career_in_progress(db: RunDb) -> bool:
    """An open career that got under way: its trainee is saved or a turn was read. A row a start opened and paused
    before turn 1 (live 2026-11-22: Final Confirmation's price wasn't one the bot accepts) has neither, and isn't one:
    the game has no career for it, so the loop starts the next new career instead of refusing to guess."""
    cid = db.current_career()
    if cid is None:
        return False
    return db.load_memory(cid) is not None or db.last(cid) is not None


def last_trainee(db: RunDb) -> str | None:
    """The trainee of the most recently started career in the run DB with a memory (finished or not), or None: where
    a rotation picks up after a loop restart (cloud review 2026-11-17)."""
    rows = db._db.execute("SELECT career_id FROM careers ORDER BY started DESC, rowid DESC LIMIT 20").fetchall()
    for (cid,) in rows:
        raw = db.load_memory(str(cid))
        if raw is None:
            continue
        try:
            trainee = json.loads(raw).get("trainee")
        except ValueError:
            continue
        if trainee:
            return str(trainee)
    return None


def resume_card(rotation: Rotation, in_progress: str | None) -> str | None:
    """The card a resume plays: the career in progress's trainee; with that unknown, the rotation's only card, or None
    (a rotation of several must not guess which one the game has in progress)."""
    if in_progress is not None:
        return in_progress
    return rotation.trainees[0] if len(rotation.trainees) == 1 else None


def choose_start(
    rotation: Rotation, last: str | None, *, new: bool, in_progress: str | None, open_career: bool
) -> tuple[str | None, bool]:
    """(card, new career?) for the loop's next run. A new career takes the rotation's next card. A resume plays the
    open career's trainee; with none known it may guess only when the rotation has one card (`resume_card`). A resume
    with no career open in the run DB has nothing to resume: it starts the next new career (live 2026-11-20: the app's
    Go Live always passes --resume, and with a rotation of two the loop refused to start at all). A career the owner
    started by hand isn't in the run DB: the new-career start then finds it on Home and pauses (policy/start.py)."""
    if new:
        return rotation.next(last), True
    card = resume_card(rotation, in_progress)
    if card is None and not open_career:
        return rotation.next(last), True
    return card, False


def keep_output(folder: Path, text: str, n: int) -> Path:
    """Write one `umabot run`'s whole output (stdout and stderr) to <folder>/run-NN.out. The device's own lines (plugin
    taps, mouse fallbacks, focus) go to stdout only, and the loop's log keeps just the exit line (live 2026-11-20)."""
    path = Path(folder) / f"run-{n:02d}.out"
    path.write_text(text, encoding="utf-8", errors="replace")
    return path
