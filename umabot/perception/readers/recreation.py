"""Recreation's partner picker: which rows are friend cards' outings, which of them are spent, where the trainee's is.

With a friend (or group) support card in the deck, Recreation opens this list before its confirm: one row per such
card ("Event Progress" and its chevrons; "Event Complete!" in pink once the card's outings are all taken, the row then
greyed and deaf to taps), then the trainee's own row ("Trainee Umamusume": plain recreation), then Cancel.
Measured on the owner's frames (golden-e 13f4abc196b8, golden-f 9681b18c5ff2: three rows) and AkiraVD/uma-autoplay's
(MIT, tests/fixtures/recreation: two rows): rows are 122 px apart, the first friend row's "Event Progress" label at
y 389 and the trainee's tag at y 490 when second, 612 when third. Rows off those slots (a scrolled or unknown layout)
are Unsure: a tap point is only trusted where a recorded frame shows a row.

Ported from the owner's old UmaBot (uma_ref/own/umabot @ 68f5fb9) uma_bot/game/reader.py `_recreation_popup` (lines
1090-1097; the first row at RECREATION_FIRST = (552, 370), line 60), with AkiraVD/uma-autoplay's spent-chain check
(core/execute.py career_lobby, MIT, Copyright 2026 AkiraVD): templates instead of the old colour and OCR test.
"""

from __future__ import annotations

from dataclasses import dataclass

from umabot.device.port import Frame
from umabot.perception.match.templates import TemplateLibrary
from umabot.perception.readers.base import Unsure

TRAINEE_TAG = "recreation_trainee_tag"
EVENT_PROGRESS = "recreation_event_progress"
EVENT_COMPLETE = "recreation_event_complete"
ROW_PITCH = 122  # px between rows
PROGRESS_Y0 = 389  # "Event Progress" label's top on row 1
TRAINEE_Y0 = PROGRESS_Y0 + 101 - ROW_PITCH  # the trainee tag's top if it were on row 1 (490 on row 2)
SLOT_TOL = 6  # px a match may sit off its row's slot
MAX_ROWS = 3  # rows the list shows above Cancel without scrolling
# Where a row is tapped (reference px): the old UmaBot's first row (552, 370), AkiraVD's "30 px above the label's
# centre" on the same row; the next rows one pitch lower. Clear of the row's widgets.
ROW_TAPS: tuple[tuple[int, int], ...] = tuple((552, 370 + ROW_PITCH * i) for i in range(MAX_ROWS))


@dataclass(frozen=True)
class PartnerRow:
    row: int  # 1-based, from the top
    spent: bool  # "Event Complete!": the card's outings are all taken, the row takes no taps


@dataclass(frozen=True)
class RecreationPickerRead:
    partners: tuple[PartnerRow, ...]  # top to bottom
    trainee: int  # the trainee's row (plain recreation), always the last


def _slot(top: int, y0: int, what: str) -> int:
    k, off = divmod(top - y0 + ROW_PITCH // 2, ROW_PITCH)
    off -= ROW_PITCH // 2
    if abs(off) > SLOT_TOL or not 0 <= k < MAX_ROWS:
        raise Unsure("recreation_picker", f"{what} at y {top}: not on a recorded row slot")
    return k + 1


def read_recreation_picker(frame: Frame, lib: TemplateLibrary) -> RecreationPickerRead:
    img = frame.image
    tags = lib.find_all(img, TRAINEE_TAG)
    if len(tags) != 1:
        raise Unsure("recreation_picker", f"{len(tags)} trainee rows")
    trainee = _slot(tags[0].box[1], TRAINEE_Y0, "the trainee's row")
    friend_rows = sorted(_slot(m.box[1], PROGRESS_Y0, "a friend row") for m in lib.find_all(img, EVENT_PROGRESS))
    spent_rows = {_slot(m.box[1], PROGRESS_Y0, "an Event Complete! pill") for m in lib.find_all(img, EVENT_COMPLETE)}
    if friend_rows != list(range(1, trainee)):
        raise Unsure("recreation_picker", f"friend rows {friend_rows} above the trainee's row {trainee}")
    if not spent_rows <= set(friend_rows):
        raise Unsure("recreation_picker", f"Event Complete! on rows {sorted(spent_rows)}, friend rows {friend_rows}")
    return RecreationPickerRead(tuple(PartnerRow(r, r in spent_rows) for r in friend_rows), trainee)
