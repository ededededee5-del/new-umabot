"""Shadow mode (plan M4 Task 6): the career policy decides on what it sees and nothing is ever sent.

Two ways in:

- `shadow_session` runs the policy over a recorded session, one look per beat, on the verified labels, so the
  decision log can be read against what the real bot then did (or against the playbook). Golden sessions are held out
  by the caller (`read_dev_sessions`, `dev_images`).
- `ShadowLoop` watches the live window. It waits for a still, known screen, asks the policy, logs the step it *would*
  take, and then waits for the picture to move before looking again. It holds a `Device` but only ever calls
  `frame()`: no click, no key.

Shadow never stops on a refusal. A policy that pauses (`PauseRequested`) or is unsure (`Unsure`) is a finding, logged
as `refused`, not a failure of the run. The decision rows go through the policy's own `DecisionLog` (`shadow = 1`).

A watch run keeps looking while the owner plays, so the same refusal comes back on every new picture (live 2026-11-18:
84 frames, 118 MB, in four minutes, most of them "no flow for opening"). The loop keeps the first frame saved for each
reason and deletes the repeats, and writes a line that repeats the one before it (numbers aside) only as a count.
"""

from __future__ import annotations

import contextlib
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from umabot.core.config import NavConfig
from umabot.core.geometry import Rect, Viewport
from umabot.core.state import TurnState
from umabot.device.port import Device, Frame, GameUnavailable
from umabot.navigation.beats import Beat, Records, beats_from_session
from umabot.navigation.dialogs import DialogRegistry, DialogSpec
from umabot.navigation.navigator import Observation, PauseRequested, Perception
from umabot.navigation.watch import Stillness, masked_diff, thumb
from umabot.perception.classify.screens import Screen, ScreenGuess
from umabot.perception.readers.base import Unsure
from umabot.policy.career import CareerPolicy
from umabot.policy.readers import CareerReaders
from umabot.supervisor.bot import BotContext, Step, _describe

_NUMBERS = re.compile(r"\d+")
NOT_LOOKED_AT = frozenset({Screen.TRANSITION, Screen.UNKNOWN})  # a recorded beat the real bot never acts on


@dataclass(frozen=True)
class ShadowStep:
    frame: str  # the frame id the policy looked at
    screen: str
    dialog: str | None
    turn: int | None
    step: str  # what the policy would do, as the bot logs it ("do open_training"); "" when refused
    decision_seq: int | None  # `seq` of the last decision row this look wrote (per turn), None when none was written
    refused: str | None  # why the policy would not or could not decide (a pause or an unsure read)


def _viewport(img: np.ndarray) -> Viewport:
    h, w = img.shape[:2]
    full = Rect(left=0, top=0, width=w, height=h)
    return Viewport(client=full, game=full)


def _same(line: str) -> str:
    """A line or reason with its numbers blanked: "unreadable 3 times" and "unreadable 4 times" are the same finding."""
    return _NUMBERS.sub("#", line)


def _look(
    policy: CareerPolicy,
    career_id: str,
    obs: Observation,
    state: TurnState | None,
    turn: int | None,
) -> tuple[str, int | None, str | None, Path | None]:
    """One `policy.next`: (step, decision seq, refused, the frame the refusal saved). The step is what it would do;
    nothing is executed."""
    rows_before = len(policy.db.decisions(career_id))
    step: Step | None = None
    refused: str | None = None
    frame: Path | None = None
    try:
        step = policy.next(obs, BotContext(career_id, turn, None, None, state=state))
    except PauseRequested as e:
        refused, frame = e.reason, e.frame
    except Unsure as e:
        refused = str(e)
    rows = policy.db.decisions(career_id)
    seq = rows[-1].seq if len(rows) > rows_before else None
    return ("" if step is None else _describe(step)), seq, refused, frame


def shadow_session(
    ds: Records,
    session: str,
    image: Callable[[str], np.ndarray],
    policy: CareerPolicy,
    readers: CareerReaders,
    registry: DialogRegistry,
    career_id: str,
) -> list[ShadowStep]:
    """The policy's decision on the last frame of every beat of `session` (transition and unknown beats skipped).
    The screen and dialog are the verified labels; the state is the real turn reader on `career_turn`."""
    out: list[ShadowStep] = []
    for beat in beats_from_session(ds, session):
        if beat.screen in NOT_LOOKED_AT:
            continue
        out.append(_beat_step(beat, image, policy, readers, registry, career_id))
    return out


def _beat_step(
    beat: Beat,
    image: Callable[[str], np.ndarray],
    policy: CareerPolicy,
    readers: CareerReaders,
    registry: DialogRegistry,
    career_id: str,
) -> ShadowStep:
    fid = beat.frames[-1]
    img = image(fid)
    frame = Frame(img, beat.t1, _viewport(img))
    dialog: DialogSpec | None = registry.get(beat.dialog) if beat.dialog is not None else None
    obs = Observation(frame, ScreenGuess(beat.screen, 1.0), dialog)
    state: TurnState | None = None
    turn = beat.turn
    if beat.screen is Screen.CAREER_TURN and dialog is None:
        try:
            state = readers.turn_state(frame)
            turn = state.turn
        except Unsure as e:
            return ShadowStep(fid, beat.screen.value, None, turn, "", None, str(e))
    step, seq, refused, _ = _look(policy, career_id, obs, state, turn)
    return ShadowStep(fid, beat.screen.value, beat.dialog, turn, step, seq, refused)


class ShadowLoop:
    def __init__(
        self,
        device: Device,
        perception: Perception,
        policy: CareerPolicy,
        career_id: str,
        cfg: NavConfig,
        clock: Callable[[], float],
        sleep: Callable[[float], None],
        stopped: Callable[[], bool],
        log: Callable[[str], None],
    ) -> None:
        self.device = device
        self.perception = perception
        self.policy = policy
        self.career_id = career_id
        self.cfg = cfg
        self.clock = clock
        self.sleep = sleep
        self.stopped = stopped
        self.log = log
        self._last_line: str | None = None  # the last line written, numbers blanked
        self._repeats = 0  # lines like it held back since
        self._framed: set[str] = set()  # refusal reasons (numbers blanked) that already have a saved frame

    def _say(self, line: str) -> None:
        """Log a line, or count it when it repeats the line before (numbers aside); the count is written before the
        next different line, or when the run ends."""
        key = _same(line)
        if key == self._last_line:
            self._repeats += 1
            return
        self._flush()
        self._last_line = key
        self.log(line)

    def _flush(self) -> None:
        if self._repeats:
            n = self._repeats
            self.log(f"shadow: (the line above came {n} more time{'s' if n != 1 else ''})")
        self._repeats = 0

    def _keep_first_frame(self, reason: str, frame: Path | None) -> None:
        """A refusal's frame is kept the first time its reason comes up; a repeat's frame is deleted."""
        if frame is None:
            return
        key = _same(reason)
        if key not in self._framed:
            self._framed.add(key)
            return
        with contextlib.suppress(OSError):
            frame.unlink()

    def run(self, max_s: float | None = None) -> int:
        """Watch and decide until `stopped()` or `max_s` seconds; returns the number of decisions logged."""
        before = len(self.policy.db.decisions(self.career_id))
        try:
            self._watch(max_s)
        finally:
            self._flush()
        return len(self.policy.db.decisions(self.career_id)) - before

    def _watch(self, max_s: float | None) -> None:
        t0 = self.clock()
        still = Stillness(self.cfg.still_diff, self.cfg.still_s)
        decided: np.ndarray | None = None  # the thumbnail the last decision was made on
        turn: int | None = None
        while not self.stopped() and (max_s is None or self.clock() - t0 < max_s):
            try:
                f = self.device.frame()
            except GameUnavailable as e:
                self._say(f"shadow: no frame ({e})")
                self.sleep(self.cfg.poll_s)
                continue
            guess = self.perception.classify(f)
            known = guess.screen not in NOT_LOOKED_AT and guess.confidence >= self.cfg.min_confidence
            th = thumb(f.image)
            settled = still.update(f, guess.screen, th)
            if not known or not settled:
                self.sleep(self.cfg.poll_s)
                continue
            if decided is not None and masked_diff(th, decided, still.ambient) <= self.cfg.still_diff:
                self.sleep(self.cfg.poll_s)  # the same picture the last decision was made on
                continue
            decided = th
            turn = self._decide(f, guess, turn)

    def _decide(self, f: Frame, guess: ScreenGuess, turn: int | None) -> int | None:
        dialog = self.perception.identify(f, guess)
        state: TurnState | None = None
        if guess.screen is Screen.CAREER_TURN and dialog is None and self.perception.turn_state is not None:
            try:
                state = self.perception.turn_state(f)
                turn = state.turn
            except Unsure as e:
                self._say(f"shadow: refused on {guess.screen.value}: {e}")
                return turn
        step, _, refused, frame = _look(self.policy, self.career_id, Observation(f, guess, dialog), state, turn)
        where = guess.screen.value if dialog is None else f"{guess.screen.value}/{dialog.id}"
        if refused:
            self._keep_first_frame(refused, frame)
        self._say(f"shadow: refused on {where}: {refused}" if refused else f"shadow: {step} on {where}")
        return turn
