"""Master prompt T1: every dialog the live runs failed to name, replayed from what the run log says was read.

The live run logs (runs/*/log.jsonl, 2026-11-14 to 11-26) hold 25 distinct "dialog: unidentified on <screen> (read
{...})" lines with some text in them. Their frames are gone (only the 11-26 anomaly frames survived the 11-24 wipe), so
each is replayed on one real dialog frame with a text reader that answers exactly what the log says the title band and
the prompt line read. The registry must name the ones it now knows and name nothing for the rest (the navigator then
pauses: never a guess). Lines with nothing read at all (title and prompt empty) are left out: they say nothing.

Source run for each read (first seen): the third column. No personal data: these are the game's own dialog texts.
"""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
import pytest

from umabot.core.geometry import Rect, Viewport
from umabot.device.port import Frame
from umabot.navigation.dialogs import DialogRegistry, title_band
from umabot.perception.classify.screens import Screen, ScreenGuess
from umabot.perception.match.templates import TemplateLibrary

ROOT = Path(__file__).resolve().parents[2]
LIB = TemplateLibrary(ROOT / "assets" / "templates")
REG = DialogRegistry.load(ROOT / "config" / "dialogs.yaml", LIB.names(), log=lambda s: None)
VP = Viewport(client=Rect(left=0, top=0, width=1920, height=1080), game=Rect(left=0, top=0, width=1920, height=1080))
# A real dialog with a title band, a prompt line and Cancel/OK, and no template any entry is named by.
BASE = ROOT / "tests" / "fixtures" / "dialogs" / "exit_game" / "live-20261126-045424.png"


class LoggedRead:
    """Answers the title band with the logged title and any other box (the prompt line) with the logged prompt."""

    def __init__(self, title: str, prompt: str) -> None:
        self.title = title
        self.prompt = prompt

    def read_text(self, img: np.ndarray, box: tuple[int, int, int, int] | None = None, multiline: bool = False) -> str:
        return self.title if box is not None and box == title_band(img, LIB) else self.prompt


# (screen guessed, title read, prompt read, first run, dialog the registry must name or None)
LOGGED: list[tuple[str, str, str, str, str | None]] = [
    ("unknown", "一", "", "20261115-013307", None),
    ("dialog", "", "Additiona", "20261117-023338", None),  # Data Download over the title: boxes misplaced (fixed 11-17)
    ("dialog", "H", "Additiona", "20261117-023338", None),
    ("dialog", "4", "7", "20261117-023338", None),
    ("unknown", "H", "", "20261114-150255", None),
    ("dialog", "Warning", "tital", "20261115-181021", "consecutive_races"),
    ("unknown", "Career Complete", "", "20261115-101324", None),  # the career_complete screen, not a dialog
    ("dialog", "Insufficient Fans", "", "20261116-003655", "insufficient_fans"),
    ("unknown", "4", "", "20261116-071032", None),
    ("dialog", "Confirm", "", "20261114-180332", None),  # many dialogs say Confirm: not enough to name one
    ("dialog", "", "1", "20261117-023338", None),
    ("dialog", "Cudn", "LandscapePortrait", "20261114-164505", None),
    ("dialog", "", "A", "20261117-023338", None),
    ("dialog", "Exit Game", "Are you sure you want to exit the game?", "20261126-045346", "exit_game"),
    ("unknown", "Story Unlocked", "", "20261116-015644", None),  # shows as a popup; on an unknown guess: pause
    ("dialog", "Reowaion", "menu.", "20261115-213618", None),
    ("unknown", "Coudnation", "", "20261116-071032", None),
    ("unknown", "1", "", "20261116-071032", None),
    ("popup", "Song Acquired", "You got a new song!", "20261117-014846", "song_acquired"),
    ("popup", "Unlock Requirements", "tain a trophy in that graded race.", "20261114-150255", "unlock_requirements"),
    ("unknown", "N", "", "20261116-071032", None),
    ("unknown", "Data Update", "", "20261117-023338", "data_update"),
    ("dialog", "Insufficient Fans", "Compet in nenan anme ans.", "20261115-181021", "insufficient_fans"),
    ("unknown", "Codain", "", "20261116-071032", None),
    ("popup", "", "ad", "20261120-142416", None),
]


def test_the_table_holds_every_distinct_logged_read() -> None:
    assert len(LOGGED) == 25
    assert len({(s, t, p) for s, t, p, _, _ in LOGGED}) == 25


@pytest.mark.parametrize(
    ("screen", "title", "prompt", "run", "expected"),
    LOGGED,
    ids=[
        f"{run}-{title or '_'}-{prompt or '_'}".encode("ascii", "replace").decode()
        for _, title, prompt, run, _ in LOGGED
    ],
)
def test_a_logged_live_read_is_named_or_paused(
    screen: str, title: str, prompt: str, run: str, expected: str | None
) -> None:
    image = cv2.imread(str(BASE))
    assert image is not None
    spec = REG.identify(
        Frame(image=image, t=1.0, viewport=VP), ScreenGuess(screen=Screen(screen), confidence=0.6),
        LoggedRead(title, prompt), LIB,
    )  # fmt: skip
    assert (None if spec is None else spec.id) == expected
