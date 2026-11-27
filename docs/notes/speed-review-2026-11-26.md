---
date: 2026-11-26
type: report
---
# Speed review, 2026-11-26 (analysis only)

Where a career's time goes now that every speed switch is on, and what to cut next. Nothing in the code or config
was changed. Back to [Home](../../Home.md). Work list: [speed and rank roadmap](../superpowers/specs/2026-11-21-speed-and-rank-roadmap.md).
Baseline: [timing baseline 2026-11-21](timing-baseline-2026-11-21.md). Offline build: [2026-11-22 note](2026-11-22-speed-rank-offline-build.md).

## Data and how much of it there is

- **Before:** 5 finished careers on 11-21, all switches off. 118.5 min mean per career (5,559 steps). The steps come
  from the gaps in `log.jsonl`, so there is no phase split.
- **After:** run `20261124-003217-e1255ada`, all switches on, Hachimi fps 690 and animation scale 1.5. **Partial:**
  374 steps, 21.2 min, 38 turns seen (up to turn 42), Junior and Classic only. No Senior, no finale, no skill-shop
  finale. One trainee (El Condor Pasa). Treat every "after" number as an early signal from one run.
- Command: `.venv/Scripts/python -m umabot.cli timing --run runs/<id>`. Note: `python -m umabot timing` does not
  work. `umabot/__main__.py` only has capture/cut-template/run/app; the timing command is in `umabot/cli/main.py:1230`.

## What the switches already buy (seconds per turn)

| | Junior | Classic | Senior | Source |
|---|---|---|---|---|
| 11-21, off (mean of 5) | 70.1 | 88.9 | 100.8 | timing baseline |
| 11-24, on | 24.9 | 30.9 | — | timing on e1255ada |

That is about 2.8x faster per turn in Junior and Classic. Assuming Senior speeds up by the same ratio (not measured),
a career would take about 40 min plus the between-career screens. That estimate is not a result: no full career has
finished with the switches on.

By screen kind, steps per turn went down: training_preview 1.4 (was ~5.5: `packet_facilities` works) and lessons ~1.6
(was ~9).

## Phase split (11-24, mean seconds per step)

All screens: wait 1.05 (31%), classify 0.65 (19%), **guard 0.57 (17%)**, capture 0.41 (12%), decide 0.35 (10%),
input 0.25, read 0.03.

| Screen / label | Biggest phase | Note |
|---|---|---|
| `train` (35 steps, 4.16 s each) | guard 2.84 | carat OCR before the Train confirm |
| `lesson_confirm:learn_button` (24, 5.09 s) | guard 2.17, classify 1.22 | carat OCR, plus the dialog-title OCR |
| `choose_top` / `choose_2` (16, 6-7.8 s) | wait 1.9-2.7, guard 1.85 | event choice: settle wait plus carat OCR |
| `skill_scroll_up` (14, 5.76 s), `skill_plus_2` (2, 5.98 s) | decide 4.7-4.8 | skill-list reads in the policy |
| `advance_event` (57, 3.24 s) | wait 1.56 | event text, one settle cycle per tap |
| dialog confirms (race_entry, rest, skill, concert_start) | guard 1.3-1.6, classify 1.2-1.5 | the same two OCR passes |
| plain taps | guard 0.03 | template only: cheap |

Wait, capture and classify mostly run during the game's own transitions (polling at `poll_s` 0.05), so cutting them
only shortens detection lag. Guard, decide and dialog identification run **after** the screen has settled, one after
another, so every second saved there is a second off the career.

## Waste found (file:line)

1. **The full-view multiline OCR before every confirm.** `carat_dialog` OCRs the whole 660x1080 game view, with
   detection, angle classification and recognition, before every confirm
   (`umabot/navigation/carat_guard.py:50`, called from `umabot/navigation/actor.py:78`). That is about 170 confirms a
   career (11-21 logs: 80-93 edge confirms plus ~85 dialog confirms), at 1.4-2.8 s each. Its cost grows with how much
   text is on screen (the training preview is the worst).
2. **Thread spinning is only turned off for recognition.** `umabot/perception/ocr/rapid.py:124` turns intra-op
   spinning off for the recognition session only. The detection and angle-classifier sessions, which only multiline
   OCR uses (the guard, dialogs), still spin. ADR 0007 measured spinning roughly doubling p95 with the game holding
   the cores. Switching it off changes only thread scheduling, not the strings.
3. **The angle classifier runs on every multiline read** (`rapid.py:175`, `use_cls=True`), even though game UI text is
   never upside down. Dropping it could change a read in theory, so it needs proof on the fixture set.
4. **Two OCR passes on each confirm dialog.** The navigator identifies the dialog by its title (counted as classify,
   1.2-2.0 s on dialog steps; `_identify`, `navigator.py:966`). Then `Actor.confirm` OCRs the fresh frame again for
   "carat". One pass could serve both when the fresh frame is identical to the identified one, with a fallback to a
   fresh OCR when it isn't.
5. **Extra captures before each input.** `_unchanged` (`navigator.py:942`) captures one more frame, and
   `_fresh_frame` (`actor.py:47`) captures another. Both are safety checks and stay (roadmap S2). They cost about
   0.02-0.2 s each and are listed only for completeness.
6. **Skill list decide, 4.7 s per scroll-up** (timing rows `skill_scroll_up`, `skill_plus_2`). In the baseline the
   skill list was 14.4% of a career (1,216 steps, 17 min per career). I did not read the skill flow code, so the
   cause is still open (likely full-list OCR on every scroll).
7. **Event text taps.** There were 57 `advance_event` steps in 21 min. Each is a full settle cycle: wait 1.56 s plus
   capture and classify. This is roadmap S5.

## Reliability: the cost that dwarfs per-step speed

The 11-24 loop: 21 min of play, then the game window vanished at 00:53:31 right after an event choice. Three restarts
followed, each "closed again while booting", with 120 s and 240 s backoffs, for 7.8 min. That spent the restart
budget. The loop then waited a fixed 20 min. The next `umabot run` died at start with exit 0xC0000142 (DLL init
failed; `run-02.out` is empty). Result: 0 careers, and about 29 min lost after 21 min of progress, plus the career.

In the baseline, recovery cost about 3.4 min over 5 careers (about 0.7 min per career). The 11-23 attempt stopped on
the career-start checkbox. The 11-26 dailies run spent 16.8 min on title/boot recovery: the title screen showed as
"unidentified on unknown" over and over, and the bot refused "boot back" every ~10 s.

The crash cause is not known. Hachimi fps 690 and animation scale 1.5, both new since 11-21, are a hypothesis, not a
finding.

## Ranked

| # | Item | Est. min saved per career | How estimated | Risk to reads / decisions / safety | Roadmap | Proof needed |
|---|---|---|---|---|---|---|
| 1 | Find the 11-24 game crash and the boot loop (try Hachimi fps/scale back to default, one at a time) | One crash cost ~29 min plus the career. Per career: unknown until the crash rate is known | 11-24 loop log | None to reads. Safety unchanged | S16, E | Two full careers without a crash on each setting |
| 2 | Carat-guard OCR: no-spin det/cls sessions; reuse a verdict only for a pixel-identical game view | Ceiling 5-6 (170 x ~2 s). The real share is unmeasured | 11-21 confirm counts x 11-24 guard means | Guard stays on every confirm. No-spin gives the same strings. Reuse only on byte-identical frames | new (S13-like) | Fixture A/B: identical text and verdict on every guard fixture. Timing table |
| 3 | Skill list decide (4.7 s per scroll-up) | 2-5 (baseline skill list 17 min per career; 11-24 skill steps 2.3 min in 38 turns, before the finale visit) | timing rows | Must give identical buy lists | S12 | Skill fixtures and replay: same purchases |
| 4 | One OCR pass for dialog title plus carat check | ~1-1.5 (~85 dialog confirms x ~1 s) | 11-24 classify on dialog steps | Fallback keeps the fresh-frame rule | S2/S13 | Replay: same dialog ids and verdicts |
| 5 | Drop the angle classifier on multiline reads | Unmeasured (benchmark not run) | — | Could change a read: proof first | S15 | 0 string diffs on all multiline fixtures |
| 6 | Quick taps on event text | ≤3 (57 x 3.2 s in 21 min, scaled to 66+ turns ≈ 5.4 min; maybe half of it) | timing rows | Never across a dialog | S5 | Replay |
| 7 | Recognise the title and boot screens | Between careers / dailies only (baseline title 42 s mean; 11-26: 16.8 min) | logs | None | S9 | Fixture of the unidentified title frames |

## Not done

The offline OCR benchmark (det/cls no-spin, no angle classifier) was stopped before it ran. Its script is in
`%TEMP%\speedreview\bench_guard.py`. Items 2 and 5 need it, or a live timing run, before any saving is claimed.
