"""Cut the digit glyph fonts from labelled dev frames into assets/glyphs/<font>/.

Usage: .venv/Scripts/python tools/cut_glyphs.py [--fonts NAME ...] [--sessions S ...] [--datasets DIR] [--out DIR]

Fonts:
- gain, gain_small ("plus" fonts): the orange outlined "+N" of the training screen, above the stat panel (six
  columns) and beside the Grand Concert performance rows (smaller). Samples: every settled training_preview frame
  with gain labels; the '+' is found with the gain_plus template like the reader does.
- turn_stat, turn_cap, turn_sp, turn_perf ("solid" fonts): the turn screen's stats, caps ("/1624"), skill points
  and performance points. Samples: every career_turn frame with field labels, cut at the reader's boxes.
- failure, banner_word, banner_level ("light" solid fonts: white text on a colour, cut on glyphs.light_text like the
  reader reads them): the training screen's failure "N%" in its bubble (every settled training_preview frame whose
  bubble over the labelled facility is settled), and the banner's facility name (one glyph per word) and level digit
  (every settled frame whose banner splits into "<word> Lvl <n>").
- turn_goal (solid, lavender digits), turn_mood, concert_digit, concert_word (light): the turn screen's turns left,
  mood word and concert countdown line ("16 turn(s)", "after this turn"), from every labelled career_turn frame whose
  box splits as the reader expects. concert_mark (solid, one glyph): the "?" in the concert box before the scenario
  starts, from every career_turn frame labelled concert_in None.
- turn_date (solid, one glyph per word): the date line ("Classic Year Early Jan", "Junior Year Pre-Debut"), from
  every career_turn frame with a turn label whose line splits into that turn's words (`date_words_of`).

Dev frames only: golden frames are refused (glyph_build.dev_image). `--sessions` cuts from some dev sessions only,
to measure the glyphs on a session they were not cut from.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import cv2  # noqa: E402
import numpy as np  # noqa: E402

from umabot.core.state import PERF, STATS  # noqa: E402
from umabot.perception.dataset import Dataset  # noqa: E402
from umabot.perception.match.templates import TemplateLibrary  # noqa: E402
from umabot.perception.ocr.glyph_build import (  # noqa: E402
    SOLID_MARGIN,
    Sample,
    build_font,
    build_solid_font,
    crop_at,
    dev_image,
    write_font,
)
from umabot.perception.ocr.glyphs import PREFIX, ink_parts, light_text, union_box  # noqa: E402
from umabot.perception.readers.base import Unsure  # noqa: E402
from umabot.perception.readers.training import (  # noqa: E402
    GAIN_SEARCH_Y,
    GAIN_X,
    PERF_SEARCH_X,
    PERF_Y,
    _bubble_masks,
    _percent_box,
    banner_words,
    failure_glyph_box,
)
from umabot.perception.readers.turn import (  # noqa: E402
    AFTER_THIS_TURN,
    CONCERT_MARK,
    GOAL_DIGITS,
    HALF_WORDS,
    MAKE_DEBUT_TURN,
    MONTH_WORDS,
    MOOD_WORD,
    NOT_YET,
    PRE_DEBUT,
    TURN_BOXES,
    TURNS,
    YEAR_WORDS,
    concert_words,
    date_words,
)

MAX_DIGITS = 3  # gains are 1..100
# A boosted gain (golden-c) is gold behind a chevron. Its '+' fill is gold all over: the 25th percentile of the fill's
# hue (OpenCV 0-179; pixels with S > 100 and V > 150) is 19 on all 4 dev samples; an orange '+' has an orange-red lower
# half and is at most 11 (1,441 dev samples). Such a sample is labelled "^+N" and its chevron is cut as a glyph.
BOOSTED_HUE_Q25 = 15
SOLID_INK = 90  # turn-screen digits: ink when 255 minus the darkest channel is above this (dev: one blob per char)
# Light fonts: (most chars, whole words, ink). Ink: a pixel of light_text is ink when 255 minus it is above this. The
# failure digits take half-dark pixels as ink (a digit half blended over another one then makes a blob of the wrong
# size: Unsure); the banner needs a stricter one (at 128 its slanted top edge joins the first letter). Dev: one blob
# per char in every settled failure "N%" and banner but two (a sparkle, a bounced bubble).
LIGHT_FONTS: dict[str, tuple[int, bool, int]] = {
    "failure": (3, False, 100),
    "banner_word": (1, True, 160),
    "banner_level": (1, False, 160),
    # The turn screen's mood word and concert line split one blob per letter or digit at 160 on every dev frame but
    # the 13 whose mood icon bounced into the box (dev, 143 frames).
    "turn_mood": (1, True, 160),
    "concert_digit": (1, False, 160),
    "concert_word": (1, True, 160),
}
GOAL_INK = 40  # the turns-left digits are lavender on white (255 minus the darkest channel ~105; the panel 0-13)
MARK_INK = 160  # the concert box's "?": its dark outline 160-205; the greyed box 120-160 (its gradient, bottom left)
DATE_INK = 70  # the date line's brown letters on its max_channel (readers/turn.py: dev splits every line into words)
DATE_VARIANTS = 8  # a word after another one sits at a few sub-pixel places (Year after Junior, Classic, Senior ...)
LIGHT_VARIANTS = 8  # the failure "N%" sits at many sub-pixel places (5 bubbles, centred text, the settle bounce)
TURN_FONTS: dict[str, tuple[tuple[str, ...], str, int]] = {  # font: (label fields, text prefix, most chars)
    "turn_stat": (STATS, "", 4),
    "turn_cap": (tuple(f"{s}_cap" for s in STATS), "/", 5),
    "turn_sp": (("sp",), "", 4),
    "turn_perf": (PERF, "", 3),
}


def boosted(img: np.ndarray, box: tuple[int, int, int, int]) -> bool:
    """Whether the '+' in `box` (the gain_plus hit) is a boosted gain's gold '+' (BOOSTED_HUE_Q25)."""
    x, y, w, h = box
    hsv = cv2.cvtColor(img[y : y + h, x : x + w], cv2.COLOR_BGR2HSV)
    fill = (hsv[..., 1] > 100) & (hsv[..., 2] > 150)
    return bool(fill.any()) and float(np.percentile(hsv[..., 0][fill], 25)) >= BOOSTED_HUE_Q25


def gain_samples(ds: Dataset, lib: TemplateLibrary, sessions: set[str] | None) -> dict[str, list[Sample]]:
    out: dict[str, list[Sample]] = {"gain": [], "gain_small": []}
    for rec in ds.frames(split="dev", screen="training_preview"):
        if sessions is not None and rec.session not in sessions:
            continue
        if not rec.fields.get("settled") or "g_speed" not in rec.fields:
            continue
        img = dev_image(ds, rec.id)
        sy, sh = GAIN_SEARCH_Y
        for k, x in GAIN_X.items():
            v = rec.fields.get(f"g_{k}")
            hit = lib.find(img, "gain_plus", search=(x - 4, sy, 68, sh))
            if not v or hit is None:
                continue
            crop = crop_at(img, hit.box[:2])
            if crop is not None:
                text = f"{PREFIX if boosted(img, hit.box) else ''}+{v}"
                out["gain"].append(Sample(rec.id, crop, text, f"{k}@{hit.box[0]},{hit.box[1]}:{text}"))
        perf = dict(p.split("+") for p in str(rec.fields.get("perf") or "").split(",") if p)
        px, pw = PERF_SEARCH_X
        for p, y in PERF_Y.items():
            hit = lib.find(img, "gain_plus", search=(px, y - 8, pw, 44))
            if p not in perf or hit is None:
                continue
            crop = crop_at(img, hit.box[:2])
            if crop is not None:
                text = f"{PREFIX if boosted(img, hit.box) else ''}+{perf[p]}"
                out["gain_small"].append(Sample(rec.id, crop, text, f"{p}@{hit.box[0]},{hit.box[1]}:{text}"))
    return out


def turn_samples(ds: Dataset, sessions: set[str] | None) -> dict[str, list[Sample]]:
    out: dict[str, list[Sample]] = {name: [] for name in TURN_FONTS}
    for rec in ds.frames(split="dev", screen="career_turn"):
        if (sessions is not None and rec.session not in sessions) or "speed" not in rec.fields:
            continue
        img = dev_image(ds, rec.id)
        for name, (fields, prefix, _) in TURN_FONTS.items():
            for f in fields:
                v = rec.fields.get(f)
                if v is None:
                    continue
                x, y, w, h = TURN_BOXES[f]
                m = SOLID_MARGIN
                text = f"{prefix}{v}"
                crop = img[y - m : y + h + m, x - m : x + w + m].copy()
                out[name].append(Sample(rec.id, crop, text, f"{f}:{text}"))
    return out


def turn_text_samples(ds: Dataset, sessions: set[str] | None) -> dict[str, list[Sample]]:
    """Samples of the turn screen's turns left, mood word and concert line (the boxes the reader reads)."""
    out: dict[str, list[Sample]] = {
        "turn_goal": [],
        "turn_mood": [],
        "concert_digit": [],
        "concert_word": [],
        "concert_mark": [],
    }
    m = SOLID_MARGIN
    for rec in ds.frames(split="dev", screen="career_turn"):
        if (sessions is not None and rec.session not in sessions) or "mood" not in rec.fields:
            continue
        img = dev_image(ds, rec.id)
        goal = rec.fields.get("goal_left")
        if goal is not None:
            x, y, w, h = GOAL_DIGITS
            out["turn_goal"].append(
                Sample(rec.id, img[y - m : y + h + m, x - m : x + w + m].copy(), str(goal), f"{goal}")
            )
        x, y, w, h = MOOD_WORD
        mood = str(rec.fields["mood"])
        lt = light_text(img[y - m : y + h + m, x - m : x + w + m], "mood")
        try:
            parts = ink_parts(lt, (m, m, w, h), LIGHT_FONTS["turn_mood"][2])
        except ValueError:
            parts = []
        if parts:
            out["turn_mood"].append(Sample(rec.id, lt, mood, f"{mood}@{union_box(parts)}"))
        concert = rec.fields.get("concert_in")
        if "concert_in" in rec.fields and concert is None:  # labelled: the box shows "?" (no countdown yet)
            x, y, w, h = CONCERT_MARK
            crop = img[y - m : y + h + m, x - m : x + w + m].copy()
            out["concert_mark"].append(Sample(rec.id, crop, NOT_YET, NOT_YET))
        try:
            lt, words = concert_words(img, LIGHT_FONTS["concert_word"][2])
        except Unsure:
            continue
        shape = [len(wd) for wd in words]
        if concert == 0 and shape == [5, 4, 4]:
            line = union_box([p for wd in words for p in wd])
            out["concert_word"].append(Sample(rec.id, lt, AFTER_THIS_TURN, f"after@{line}", line))
        elif isinstance(concert, int) and concert > 0 and shape == [1] * len(str(concert)) + [7]:
            word = union_box(words[-1])
            out["concert_word"].append(Sample(rec.id, lt, TURNS, f"turns@{word}", word))
            for ch, wd in zip(str(concert), words[:-1], strict=True):
                out["concert_digit"].append(Sample(rec.id, lt, ch, f"{ch}@{wd[0]}", wd[0]))
    return out


def date_words_of(turn: int) -> list[str]:
    """The date line's words on a turn: turn 1 is Junior Year Early Jan; before the debut the line says Pre-Debut."""
    year = YEAR_WORDS[(turn - 1) // 24]
    if turn < MAKE_DEBUT_TURN:
        return [year, "Year", PRE_DEBUT]
    i = (turn - 1) % 24
    return [year, "Year", HALF_WORDS[i % 2], MONTH_WORDS[i // 2]]


def date_samples(ds: Dataset, sessions: set[str] | None) -> list[Sample]:
    """One sample per word of the date line: the line's max_channel (`date_words`), the word's box in it."""
    out = []
    for rec in ds.frames(split="dev", screen="career_turn"):
        turn = rec.fields.get("turn")
        if (sessions is not None and rec.session not in sessions) or not isinstance(turn, int):
            continue
        img = dev_image(ds, rec.id)
        try:
            dark, words = date_words(img, DATE_INK)
        except Unsure:
            continue
        want = date_words_of(turn)
        if len(words) != len(want):
            continue
        line = " ".join(want)  # the words before one set its sub-pixel place, not only its pixel box
        for text, word in zip(want, words, strict=True):
            part = union_box(word)
            out.append(Sample(rec.id, dark, text, f"{text}@{part} in {line}", part))
    return out


def _settled_training(ds: Dataset, sessions: set[str] | None) -> list:  # type: ignore[type-arg]
    return [
        r
        for r in ds.frames(split="dev", screen="training_preview")
        if r.fields.get("settled") and (sessions is None or r.session in sessions)
    ]


def failure_samples(ds: Dataset, sessions: set[str] | None) -> list[Sample]:
    out = []
    for rec in _settled_training(ds, sessions):
        if rec.fields.get("failure") is None:
            continue
        img = dev_image(ds, rec.id)
        try:
            x, y, w, h = failure_glyph_box(_percent_box(img, str(rec.fields["facility"]), _bubble_masks(img)))
            m = SOLID_MARGIN
            crop = light_text(img[y - m : y + h + m, x - m : x + w + m], "failure")
        except Unsure:
            continue
        text = f"{rec.fields['failure']}%"
        out.append(Sample(rec.id, crop, text, f"{rec.fields['facility']}@{x},{y}:{text}"))
    return out


def banner_samples(ds: Dataset, sessions: set[str] | None) -> dict[str, list[Sample]]:
    out: dict[str, list[Sample]] = {"banner_word": [], "banner_level": []}
    for rec in _settled_training(ds, sessions):
        facility, level = rec.fields.get("facility"), rec.fields.get("level")
        if facility is None or level is None:
            continue
        try:
            lt, words = banner_words(dev_image(ds, rec.id), LIGHT_FONTS["banner_word"][2])
        except Unsure:
            continue
        if [len(w) for w in words][1:] != [3, 1]:
            continue
        word, digit = union_box(words[0]), words[2][0]  # samples with the same glyph box render alike
        out["banner_word"].append(Sample(rec.id, lt, str(facility), f"{facility}:{level}@{word}", word))
        out["banner_level"].append(Sample(rec.id, lt, str(level), f"{facility}:{level}@{digit}", digit))
    return out


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--datasets", type=Path, default=ROOT / "datasets")
    ap.add_argument("--out", type=Path, default=ROOT / "assets" / "glyphs")
    ap.add_argument("--sessions", nargs="*", help="only these dev sessions (e.g. to test on a held-out one)")
    ap.add_argument("--fonts", nargs="*", help="only these fonts")
    args = ap.parse_args(argv)
    ds = Dataset(args.datasets)
    lib = TemplateLibrary(ROOT / "assets" / "templates")
    only = set(args.sessions) if args.sessions else None
    sessions = ", ".join(s for s, split in sorted(ds.sessions().items()) if split == "dev" and (not only or s in only))
    text_fonts = {"turn_goal", "turn_mood", "concert_digit", "concert_word", "concert_mark"}
    wanted = set(args.fonts or ["gain", "gain_small", *TURN_FONTS, *LIGHT_FONTS, *text_fonts, "turn_date"])
    jobs: dict[str, list[Sample]] = {}
    if wanted & {"gain", "gain_small"}:
        jobs |= gain_samples(ds, lib, only)
    if wanted & set(TURN_FONTS):
        jobs |= turn_samples(ds, only)
    if "failure" in wanted:
        jobs["failure"] = failure_samples(ds, only)
    if wanted & {"banner_word", "banner_level"}:
        jobs |= banner_samples(ds, only)
    if wanted & text_fonts:
        jobs |= turn_text_samples(ds, only)
    if "turn_date" in wanted:
        jobs["turn_date"] = date_samples(ds, only)
    for name, ss in jobs.items():
        if name not in wanted:
            continue
        if name in TURN_FONTS:
            font, report = build_solid_font(name, ss, SOLID_INK, TURN_FONTS[name][2])
        elif name == "turn_date":  # whole words on max_channel (the pill is translucent: no residual check)
            font, report = build_solid_font(
                name, ss, DATE_INK, 4, whole=True, max_variants=DATE_VARIANTS, flat=True, fit=True
            )
        elif name == "concert_mark":
            font, report = build_solid_font(name, ss, MARK_INK, 1, flat=True)  # one dark glyph on the greyed box
        elif name == "turn_goal":
            font, report = build_solid_font(name, ss, GOAL_INK, 2, flat=True)  # lavender on flat white
        elif name in LIGHT_FONTS:
            most, whole, ink = LIGHT_FONTS[name]
            font, report = build_solid_font(name, ss, ink, most, True, whole, LIGHT_VARIANTS)
        else:
            font, report = build_font(name, ss, MAX_DIGITS)
        note = (
            f"Cut by tools/cut_glyphs.py from {len(ss)} labelled samples on dev sessions {sessions}. "
            "Each glyph lists the frames its variant was cut from."
        )
        write_font(font, args.out / name, report, note)
        variants = {c: len(v) for c, v in sorted(font.glyphs.items())}
        print(f"{name}: {len(ss)} samples, variants {variants}")
        print(f"  accept {dict(sorted(font.accept.items()))}, margin {font.margin}, max_diff {font.max_diff}")
        print(f"  true min {report['true_min']}, lead min {report['lead_min']}, empty max {report['empty_max']}")
        print(f"  missing {report['missing']}, skipped groups {report['skipped']}")
        if "chevron_absent_max" in report:
            print(f"  chevron: prefix_absent {font.prefix_absent} (most where none: {report['chevron_absent_max']})")
        for m in report["misreads"]:  # type: ignore[attr-defined]
            print(f"  misread {m}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
