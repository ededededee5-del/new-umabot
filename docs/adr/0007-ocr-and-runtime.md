# ADR 0007: OCR engine and inference runtime

- Status: accepted (M2 Task 10, 2026-11-13; measurements below)
- Context: Prompt §6 names PaddleOCR (ONNX) plus a digit model; prompt §2 names ONNX Runtime with the OpenVINO execution
  provider. Facts (2026-11-12): RapidOCR 3.10 already runs PaddleOCR's models in ONNX Runtime; recognition-only reads take
  ~40 ms on this laptop, detection + recognition ~6–7 s for a panel. `onnxruntime-openvino` (1.24.1) replaces the
  `onnxruntime` package (1.31.1); they can't be installed side by side. Golden round 1 (r-m2-golden.md, 2026-11-13): no
  wrong number, but 5 of 114 settled golden-b training frames were refused because RapidOCR could not read an orange
  outlined "+N" gain cleanly, and the readers were slow (p95: turn read 855 ms, facility read 276 ms; targets 300 and
  200 ms). A turn read made ~25 single OCR calls, a facility read ~10–15. One recognition run costs ~26 ms per 48×320
  line on this laptop (i5-1334U, quiet), batched or not: the model time grows with the number of lines.
- Decision:
  1. **Runtime**: RapidOCR (PP-OCRv6 small recogniser) on ONNX Runtime's CPU provider. OpenVINO was measured (below)
     and is not adopted: slower on this laptop, on the CPU and on the Iris Xe GPU.
  2. **Batched OCR**: `Ocr.read_texts` / `read_texts_scored` / `read_lines_scored` read many single-line crops with
     one `RapidOCR.recognize_txt` call per padded width. RapidOCR pads every line to at least 48×320 and a batch to its
     widest line, so narrow lines share one call and a wider line (the date, the goal, the training banner) gets its
     own: every line is padded exactly as when read alone, and a batch gives the same strings and scores as single
     reads (`test_batch_matches_single`; a narrow line batched with a wide one moved its score 0.95 → 0.996). Each reader
     makes one batch.
  3. **Digit glyphs** (the digit-specialised step, justified by round 1): numbers drawn in a fixed game font are read by
     masked template matching on glyphs cut from dev frames (`ocr/glyphs.py`, `ocr/glyph_build.py`,
     `tools/cut_glyphs.py`, `assets/glyphs/<font>/`, every variant listing its source frames; golden frames are
     refused). Fonts: `gain` and `gain_small` (the training screen's "+N", a '+' then digits on a fixed pitch) and
     `turn_stat`, `turn_cap`, `turn_sp`, `turn_perf` (dark digits on the turn screen's white panels, one ink blob per
     char). A glyph is taken only when its score (OpenCV's masked TM_CCOEFF_NORMED) is ≥ 0.90, it leads the runner-up
     char by the font's margin (0.095–0.12: the smallest dev lead minus 0.03), and its mean pixel difference is
     ≤ max_diff (2× the largest on dev, at least 12: the score alone is blind to a glyph faded or tinted as a whole). A
     "+N" ends at a slot whose best score is below `absent` (highest empty-slot score on dev + 0.05); a solid blob must
     be one glyph's size (two glyphs merged in one blob are Unsure). Anything else is Unsure.
     Light fonts (white text on a colour; added 2026-11-13 for the facility read's latency): `failure` (the "N%" in the
     blue or orange failure bubble), `banner_word` (the training banner's facility name, one glyph per word) and
     `banner_level` (its level digit). They are cut and read on `light_text`: 255 minus each pixel's darkest channel,
     scaled so the median (the background) is 255, so the bubble's or banner's colour drops out and one set of glyphs
     serves every colour. Same rules as above (accept 0.90, margin, max_diff, one blob per char), plus a residual
     check: the most ink in an accepted glyph's box off its mask must stay under `residual` (the most on dev + 20).
     Without it, a digit blended at 50 % over another one still read as the original in 18 of 1,229 grid cases on the
     failure font (residual ≥ 128 there, ≤ 80 on every true dev glyph). The banner must split into "<word> Lvl <n>".
     Boosted gains (golden round 2): a gain can be drawn in gold behind a chevron ("︽+37"). The `gain` font carries
     the chevron as a glyph (char `^`, placed relative to the '+') and gold variants of the '+' and the digits dev has
     shown in gold. The chevron is present when it passes accept and max_diff, absent below `prefix_absent` (the most
     it scored before any of the 1,049 plain dev gains, 0.317, + 0.05), Unsure in between. It is part of the number:
     the column-centre check measures from the chevron, so a lost chevron or a lost last digit leaves the number off
     centre (Unsure), as before. The cutter tells a boosted sample by its gold '+' (25th-percentile fill hue 19 on the
     4 gold dev samples, ≤ 11 on 1,441 orange ones) and labels it "^+N"; its group must split into chevron, '+' and
     digits. Before this, the orange glyphs read the gold digits at 0.90-0.91 (pixel difference 18-21 against a
     max_diff of 23): on the edge of accept, and off centre by the chevron's width.
     Golden round 3 (2026-11-13, fixed on dev). `concert_mark`: the "?" the concert box shows before the Grand Concert
     starts (turns 1-4), one dark glyph on the greyed box (raw frame, ink 160, residual check; cut from the 6 dev
     frames labelled concert_in None). A one-char font has no runner-up: the margin can't help, so the checks that
     refuse a countdown cross-fading in are the blob count and size, max_diff and the residual (a countdown blended at
     >= 15 % or the box faded half way: Unsure, tests; at 5-10 % the "?" still reads). `turn_date`: the date line, one
     whole-word glyph per word ("Classic", "Year", "Late", "Sep"; "Pre-Debut"), read on `glyphs.max_channel` of the
     line: brown letters with a white rim on a translucent pill, so each pixel's brightest channel keeps the letters
     dark (~130) and sends the pill and whatever sky shows through it to white; on the raw frame a summer-camp sky
     made the same word score 0.75 against its own cut. Its samples are grouped by the whole line, not just the word's
     pixel box: the words before set a word's sub-pixel place ("Oct" after "Classic Year Late" and after "Junior Year
     Early" share a box but not a rendering; one median of both scored 0.81). `turn_date` is a `fit` font: only the
     words whose ink fits a blob's size (within 2 px) are scored on it and compete for the margin. Without that,
     "Jun" scored 0.968 on the first three letters of "Junior" and the margin came out at 0.002; with it, 0.12 (the
     smallest true lead on dev 0.162), and a word is scored against a few variants instead of all 34 (timing
     below). Its residual check (82: dev 62 + 20) and max_diff (13.9) refuse a word cross-fading into another at 50 %
     or more (tests); a word drawn at 50 % over a word still fully drawn can leave the original readable (10 of 432
     pastes), which is not how the date changes. `gain_small` and `turn_mood` were re-cut from every dev session
     (golden-d added): the performance "+6" it refused reads, NORMAL is a mood glyph; thresholds unchanged.
  4. **Who decides a number**:
     - Training gains: glyphs. A *confident* glyph read (every glyph ≥ 0.95, every digit ≥ 0.15 ahead of its
       runner-up) is taken as it is; the others are cross-checked by one OCR line holding them side by side. Clean OCR
       that agrees → the value; clean OCR that disagrees → Unsure; OCR not clean (score < 0.9 or not one "+N" per gain)
       → the glyph value (OCR stumbling on these digits is the round-1 failure; on dev, a 70 px OCR box read "+7" as a
       clean "+77"); glyphs unsure → Unsure whatever OCR says. A stat gain off its column's centre (a lost digit, a
       lost chevron) is Unsure.
       *Ruling (golden round 2, for latency):* until then every glyph-read gain went to the OCR line. On all dev data
       (337 settled frames, 1,445 glyph-read gains) a clean OCR line agreed 1,435 times, was not clean twice and never
       disagreed: the second vote never changed a value. The confident bar sits where the glyphs' own failure modes
       are: a digit half blended with another one scores 0.85-0.88 as the original (refused at 0.90 anyway), and 1,444
       of the 1,445 dev reads score ≥ 0.95; a faint second digit shows as a short lead instead (an 8 blended at 25 %
       over a 6: the 6 still scores 0.98 but leads by 0.128), and the closest true dev pairs (3/8, 5/6 in some
       placements, 26 reads) lead by 0.134-0.15, so they keep OCR's vote. 316 of the 337 dev frames need no OCR line.
       OCR also only ever saw the "+N" span the glyphs found, so it could not catch a digit they missed beyond it; the
       centre check does that. Cost if wrong: a confident misread becomes one training choice made on a wrong gain;
       nothing on dev or in the swap/blend grids (which stay exhaustive) reads a wrong value at all.
     - Turn numbers (stats, caps, skill points, performance points): glyphs; OCR reads only the ones the glyphs refuse
       (a char not cut yet; a glyph cut by its box). OCR is the fallback here, not a second vote: reading all 16
       boxes costs ~400 ms, and OCR had no wrong and no unsure read on these boxes on the 96 dev frames.
     - Failure %, the banner: glyphs, OCR only for what they refuse (as for turn numbers): a char dev has not shown
       yet, a sparkle over the bubble, a bubble caught bouncing.
     - Turns left, mood, concert countdown (golden round 2, for latency): glyphs, OCR only for what they refuse, as for
       turn numbers. `turn_goal` (lavender digits on white, with the residual check: without it a '1' blended at 50 %
       over the '4' still read 4), `turn_mood` (one light glyph per word, the bouncing icon left out: a mood dev has
       not shown, NORMAL, BAD or AWFUL, goes to OCR), `concert_digit` and `concert_word` (the line must group as
       "<digits> turn(s)" with the word matching, or be the one "after this turn" glyph). Dev: 143 / 143 / 142 of 143
       exact, 0 wrong (one mood refused: a stray blob at the box edge). OCR on these boxes had no wrong read on dev
       either, which is why it stays the fallback rather than a vote.
     - Date (golden round 3, for latency): glyphs, OCR only for what they refuse, as for the turns left. The words
       must make a date ("<year> Year <Early|Late> <month>" or "Junior Year Pre-Debut") or the line goes to OCR. Dev:
       216 / 216 labelled turn frames exact, 0 wrong; the 5 dev-d turn frames that say "Finale Underway" (URA finale)
       refuse and go to OCR (which reads them since the golden round 4 fixes, below).
     - Goal text: OCR, strict parse, score ≥ 0.9. A turn read is now one recognition run (the goal) unless a glyph
       refuses.
     - URA Finale turns (golden round 4 fixes, dev-d's five Finale frames): the date line "Finale Underway" and the
       concert box FINISHED are not glyphs; the glyphs refuse them and OCR reads both (0.98 and 1.0 on dev-d), matched
       loosely to those fixed texts (difflib ≥ 0.8). Two extra lines in the turn read's one OCR batch on Finale turns
       only (not cut as glyphs: three turns a career). FINISHED counts only with the Finale date (anywhere else it is
       Unsure). The turn then comes from the goal race, as Make Debut's does: the goal line's last word after "Finale"
       (OCR reads "Place Tst in ORA Finale Quallfier" at 0.96) matched loosely to Qualifier / Semifinal / Finals, on
       turns 74 / 76 / 78 (master.mdb `single_mode_route_race`; ruling in the M2 ledger), minus the turns left.
     - The concert box's "?" (golden round 3): `concert_mark`; then no countdown, no performance (None, None) and the
       turn from the Make Debut goal (readers/turn.py, ruling in the M2 ledger).
- Measurements (this laptop, 2026-11-13):
  - OpenVINO, in throwaway virtualenvs under `%TEMP%` (never the project venv), the same PP-OCRv6 recogniser on 210 real
    RapidOCR inputs (the 21 turn boxes of 10 dev frames), interleaved rounds on a quiet machine. Every backend gave the
    same argmax as the project's CPU provider on 210/210 lines. On Windows the OpenVINO EP needs the `openvino` package
    (2025.4.1) and `add_openvino_libs_to_path()`; without them it silently falls back to the CPU provider (the first
    measurement did, and was discarded).

    | Backend | ms per line, p50 (3 rounds) | 21-line turn frame, ms |
    |---|---|---|
    | onnxruntime 1.31.1, CPU provider (project) | 27.3 / 26.4 / 27.6 | 678 / 604 / 660 |
    | onnxruntime-openvino 1.24.1, OpenVINO EP, CPU | 30.1 / 30.9 / 31.1 | 691 / 696 / 708 |
    | onnxruntime-openvino 1.24.1, OpenVINO EP, GPU (Iris Xe) | 69.0 / 60.2 / 55.4 | 1674 / 1319 / 1171 |
    | openvino 2026.4 runtime (RapidOCR's `openvino` engine), CPU | 32.0 / 32.2 / 34.1 | 760 / 742 / 785 |
    | openvino 2026.4 runtime, GPU (Iris Xe) | 55.6 / 55.6 / 54.4 | 1113 / 1108 / 1088 |

    RapidOCR 3.10's onnxruntime engine never picks the OpenVINO EP itself (its provider list is CPU, CUDA, DirectML,
    CANN, CoreML), so adopting it would also mean wiring our own session. The GPU compiles each new line width (first
    warm-up 46 s). Threads: ONNX Runtime's default (all cores) beat 1, 2, 4, 6 and 8 intra-op threads (quiet
    machine). With the game running, spinning off beats spinning on (third pass below), so the recogniser runs with
    `session.intra_op.allow_spinning = 0` (`rapid._no_spinning`); 2 and 4 threads were slower there too (a
    round-robin comparison in one process, so only indicative).
  - Batched vs single OCR (`tools/bench_ocr.py --frames 20 --repeat 2`, the 21 turn boxes of 20 dev frames): one
    `read_scored` per box p50 792 / p95 852 ms per frame, one batch p50 765 / p95 810 ms, same strings; one 48×320 line
    31 ms. Batching saves the per-call overhead only: the readers got fast by reading fewer boxes with OCR (glyphs).
  - Glyphs on dev (in-sample, the frames they were cut from): every labelled gain (663 stat, 231 performance) and turn
    number (480 per font, 96 skill points) read exactly; true scores ≥ 0.95, smallest lead 0.125–0.278 by font. Held
    out (cut from dev-a only, read on golden-b): stat gains 359/359 exact; performance gains 109 exact, 24 unsure, 0
    wrong; turn numbers 0 wrong (stat 225 exact / 10 unsure, cap 201 / 34, skill points 47 / 0, performance 196 / 39;
    unsure turn numbers fall back to OCR). Swapping one digit of a gain for another (any variant, ±1 px, 50–100 %
    opaque) never read as the original value (exhaustive grid, slow test); a 50 % blend scored 0.85–0.88 as the
    original with a 0.12–0.16 lead, which is why accept stays at 0.90.
  - `umabot bench-perception --split dev` (904 frames), before (ec11964) and after (this change), back to back:

    | | Before | After | Target |
    |---|---|---|---|
    | Turn reader, every field (96 frames) | 89 exact, 7 unsure, 0 wrong | 96 exact, 0 unsure, 0 wrong | ≥ 99 % |
    | Training gains, each g_* field (212 settled) | 198 exact, 14 unsure, 0 wrong | 206 exact, 6 unsure, 0 wrong | ≥ 99 % |
    | Gains refused for a gain read | 8 frames | 0 | |
    | Training failure % | 1 refusal ('0%：' at 0.80) | the same frame | ≥ 99 % |
    | Mid-animation frames read | 0 of 27 | 0 of 27 | 0 |
    | Turn read, p50 / p95 | 822 / 910 ms | 194 / 270 ms | p95 ≤ 300 |
    | Facility read, p50 / p95 | 217 / 293 ms | 146 / 251 ms | p95 ≤ 200 |

    The turn reader's 7 refusals before were the summer-camp infirmary (fixed by e087de6, not here); the 6 training
    refusals left are 4 card-hint disagreements, 1 empty banner (72ad1e) and the failure read above: none is a gain.
    Bonds (16 wrong, the MAX plate) are another change's. Latency varies run to run on this laptop: three passes of
    the facility reader over the same 239 frames gave p95 253 ms over all runs but 174 ms over each frame's fastest
    run (slowest frame 216 ms), so the facility p95 above is mostly scheduling jitter, and is still a miss as measured.
  - Second latency pass (2026-11-13, 06:12-07:50): the banner and the failure % by glyphs (above), and the screen
    classifier's full-view dialog anchors (carat_icon, close_button, cancel_button: ~35 ms each, ~100 ms of the
    126 ms classify p50) searched coarse-to-fine by `TemplateLibrary.find_fast` (match/templates.py): block-averaged
    template over the block-averaged game view (factor 3 for carat_icon, 4 for the buttons), every coarse position
    scoring ≥ `accept` checked at full resolution, the best fine score against the usual threshold. `accept` sits
    below the coarse score of every position scoring ≥ 0.55 at full resolution (carat_icon: ≥ 0.45) on all dev frames
    and fixtures, and ≥ 0.3 below every true match's. Same matches as `find` (found/not found, box within 1 px,
    score within 0.01) on all 904 dev frames and 80 fixtures, on pastes at every phase at both ends of the game view,
    half outside it, dimmed and faded (test_templates.py). `find` and `find_all` stay exact: the carat guard runs
    the exact search before every click; only the classifier uses `find_fast`. carat_icon has 2 true matches in all
    that data (both fixtures of one dialog), so its evidence is mostly synthetic; a miss there makes the classifier
    say popup/dialog and the guard's exact search refuses the next click. Not adopted: an exact float64 DFT shared by
    the three anchors (4x slower than matchTemplate), merging candidate boxes and OpenCV thread counts (no gain).
    The machine was busy through all of it (the game running for the golden-c recording, CPU ~60 %), so absolute
    times are 1.3-1.8x the quiet ones above; interleaved runs on the same frames give the change itself:

    | | Before | After | Target |
    |---|---|---|---|
    | `bench-perception --split dev`, 2 runs: classify p50 / p95 | 187 / 285, 175 / 290 ms | 59 / 81, 60 / 83 ms | p95 ≤ 50 |
    | same: facility read p50 / p95 | 186 / 423, 176 / 452 ms | 137 / 276, 138 / 270 ms | p95 ≤ 200 |
    | same: turn read p50 / p95 (code unchanged) | 299 / 512, 248 / 502 ms | 323 / 409, 319 / 422 ms | p95 ≤ 300 |
    | interleaved, classify (226 dev frames) | 165 / 246, 237 / 287 ms | 41 / 67, 63 / 84 ms | |
    | interleaved, facility read (238 frames) | 207 / 315 ms | 133 / 242 ms | |
    | interleaved, turn read (96 frames) | 323 / 402 ms | 324 / 419 ms, same reads | |
    | Screens (702 non-transition dev frames) | 702 / 702 | 702 / 702 | |
    | Training, every field (211 settled) | 210 exact, 1 unsure (894639 failure) | 211 exact | |
    | Recognition runs per facility read | 3 | 1 (the gains line), +1 per refused glyph read | |

    Glyphs on dev: banner 211/211, failure 209/211 (a sparkle over "2%", a bubble caught 3 px low: both read by the
    OCR fallback), 0 wrong; held out (cut from dev-a, read on golden-b): banner 40 exact / 73 unsure, failure 85 / 28,
    0 wrong (the refusals are level and failure digits dev-a never showed).
  - Third pass (golden round 2 fixes, 2026-11-13 08:15-10:31; dev is now dev-a + golden-b + golden-c + dev-d, 1,746
    frames). The round-2 misses: boosted gains and "+30" (glyphs above), four-digit stats (the turn fonts re-cut:
    golden-c's 4-digit placements, the cap '8'; the performance boxes widened for 3-digit points). Latency, profiled
    with the game running: on a facility read, `bank_scores` took 31 ms a call (25 of 36 s profiled) for products of
    ~2 MFLOP, 0.7 ms alone: OpenBLAS's thread team stalls whenever one thread is descheduled, which the game and ONNX
    Runtime's spinning threads ensure (11 calls: 100-1,337 ms with the default threads, 5-50 ms with one). Fixes: one
    BLAS thread for the process (umabot/__init__.py), the OCR cross-check only for unconfident gains (ruling above),
    turns left / mood / concert countdown by glyphs, and ONNX Runtime spinning off. Spinning on its own, the turn
    screen's five OCR boxes in one batch, one session setting per process, alternating, game running: spinning
    p50/p95 255/693 and 271/547 ms, not spinning 193/259 and 227/277 ms, same strings.
    `bench-perception --split dev`, before (d70d310's code and glyphs, run from an extracted copy with OpenBLAS's
    default threads) and after, interleaved before/after twice with the game open on its turn screen (CPU ~85 % during
    a run; the first pair also overlapped another agent's full test run):

    | | Before (d70d310), 2 runs | After (175cec9), 2 runs | Target |
    |---|---|---|---|
    | Turn reader, every field (143 labelled frames) | 143 exact | 143 exact | ≥ 99 % |
    | Training, every field (337 settled) | 330 exact, 7 unsure, 0 wrong | 337 exact, 0 wrong | ≥ 99 % |
    | Mid-animation training frames read | 0 of 34 | 0 of 34 | 0 |
    | Turn read p50 / p95 | 480 / 1047, 303 / 601 ms | 154 / 262, 164 / 305 ms | p95 ≤ 300 |
    | Facility read p50 / p95 | 171 / 457, 114 / 289 ms | 59 / 110, 59 / 109 ms | p95 ≤ 200 |
    | Recognition runs, turn read | 3 (+1 if a number is refused) | 2 (date, goal) | |
    | Recognition runs, facility read | 1 (the gains line) | 0 on 316 of 337 dev frames | |

    Then ONNX Runtime spinning off (243efa8), measured on its own first (175cec9 with spinning patched back on,
    against 243efa8, alternating, game only): turn read 126 / 267, 118 / 154 ms spinning, 107 / 142, 109 / 149 ms
    not; facility read 43 / 81, 40 / 77 ms against 33 / 67, 34 / 67 ms. Finally before against the final code, again
    interleaved twice, with only the game running (10:17-10:31):

    | | Before (d70d310), 2 runs | After (243efa8), 2 runs | Target |
    |---|---|---|---|
    | Turn read p50 / p95 | 210 / 522, 228 / 480 ms | 113 / 145, 116 / 164 ms | p95 ≤ 300 |
    | Facility read p50 / p95 | 89 / 209, 92 / 230 ms | 35 / 72, 35 / 67 ms | p95 ≤ 200 |
    | Turn, training fields | as above | 143 / 143, 337 / 337 exact; 0 misses | |

    Absolute times move with the load (compare the two tables' before columns); the pairs give the change.
  - Fourth pass (golden round 3 fixes, 2026-11-13 11:00-13:40; dev is now dev-a + golden-b + golden-c + dev-d +
    golden-d, 2,251 frames; golden-e and golden-f not opened). Round 3 measured the turn read at p95 330 ms on golden-d
    with the game running: two recognition runs a read (the date, the goal). Now the date is read by glyphs
    (`turn_date`, above) and a NORMAL mood too (`turn_mood` re-cut), so a turn read is one recognition run (the goal)
    unless a glyph refuses. The date line by glyphs: 1.75 ms median, 4.0 ms p95 on the turn fixtures; the same font
    scoring every variant on every word (`fit` off) 4.2 / 15.0 ms, alternating in one process. Measured with the game
    running and other agents' test runs on the machine (load varied a lot run to run):

    | | Before (d2135ec) | After (this branch) | Target |
    |---|---|---|---|
    | Paired in one process, A B B A per frame: turn read p50 / p95 (216 labelled frames) | 206.5 / 280.4 ms (date and NORMAL by OCR) | 162.3 / 215.6 ms | p95 ≤ 300 |
    | Turn-reader bench, interleaved twice: p50 / p95 | 212.3 / 328.9, 189.6 / 282.9 ms | 205.1 / 285.2, 135.4 / 196.9 ms | |
    | Full dev bench, interleaved twice (13:10-13:34): turn p50 / p95 | 210.3 / 306.7, 157.7 / 303.1 ms | 128.7 / 192.4, 106.6 / 203.5 ms | p95 ≤ 300 |
    | same: classify p50 / p95 | 58.6 / 91.9, 48.5 / 94.2 ms | 50.2 / 67.7, 45.6 / 86.4 ms | p95 ≤ 50 |
    | same: facility read p50 / p95 | 77.4 / 155.6, 59.5 / 127.1 ms | 60.9 / 107.2, 55.7 / 119.8 ms | p95 ≤ 200 |
    | Turn reader, every field (216 labelled frames) | 210 exact, 6 unsure | 216 exact, 0 wrong | ≥ 99 % |
    | Recognition runs, turn read | 2 (date, goal), 3 with a NORMAL mood | 1 (the goal) | |

    The classifier gained five templates (round-3 screens) and its numbers moved with the load, not with them; its p95
    is still over 50 ms on dev under this load (42 ms on golden-d in round 3).
- Consequences: No new dependency. The glyph fonts refuse what they have not seen (a char or a sub-pixel placement not in
  dev yet), so a new career can raise refusals until `tools/cut_glyphs.py` is re-run on its dev frames; for turn numbers
  the refusal costs an OCR read, for gains an Unsure. The fonts must be re-cut if the game's UI or the reference frame
  changes. Remaining latency (after the third pass): a facility read needs no recognition run unless a gain is not
  confident (21 of the 337 settled dev frames) or the banner or failure glyphs refuse; glyphs, bond bars and hint
  templates are the rest. A turn read is one recognition run (the goal) plus glyphs, the date by glyphs since the
  fourth pass (the date and the goal took ~90 ms together on a quiet machine; not re-measured quiet). A next step
  would be skipping the goal's OCR when its line has not changed since the last read (same pixels, same text). A date
  word or mood not cut yet ("Finale Underway" on URA finale turns, BAD, AWFUL) goes to OCR until a dev session shows
  it.
  Classify is ~20 ms of coarse-to-fine anchors plus ~25 small template searches at 0.3-1 ms each (plus ~3 ms for
  choices_title). The process runs one BLAS thread (umabot/__init__.py) and a non-spinning recogniser (rapid.py).
  Re-cut the fonts after each golden round (the failure font has not been re-cut since golden-b: its digits 5, 7, 9
  still go to OCR; turn_mood has GOOD, GREAT and NORMAL; gain_small, turn_mood, concert_mark and turn_date were cut
  with golden-d in dev, the rest were not re-cut in the fourth pass).
